# SportsArb: Sports Arbitrage Scanner

[![CI](https://github.com/vedantath/SportsArb/actions/workflows/ci.yml/badge.svg)](https://github.com/vedantath/SportsArb/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.13-blue)
![Next.js](https://img.shields.io/badge/next.js-16-black)

A full-stack app that polls sportsbook odds, finds **arbitrage opportunities** (combinations of bets across
books that guarantee a profit whatever the result), and shows them in a live dashboard with a stake
calculator. FastAPI + Postgres on the back end, Next.js + TypeScript on the front end.

<!-- Add after deploying: **[Live demo](https://YOUR-APP.vercel.app/?source=demo)** -->

![Demo feed with simulated arbs](docs/screenshots/demo-feed.jpg)

| Opportunity cards | Stake calculator |
|---|---|
| ![Opportunity cards](docs/screenshots/demo-cards.jpg) | ![Stake calculator](docs/screenshots/stake-calculator.jpg) |

> Real arbs are rare and short-lived, so the UI has a **Live | Demo** toggle. **Live** is real odds from
> The Odds API. **Demo** is a clearly labeled simulation (fictional teams) so there is always something to see.

## Features
- **Live odds ingestion** for NBA, NFL and NCAAF moneylines from The Odds API, normalized into Postgres.
- **Arb detection** across books on the best available price per outcome, with freshness and clock-skew checks.
- **Dashboard** with sport and minimum-ROI filters, per-card freshness, and a **stake calculator** that splits
  a bankroll so every outcome pays the same.
- **Demo mode**: a stateless simulator whose arbs open and close on a schedule and are never empty.
- **Quota-aware**: protects the provider's request quota and tells the user when the live feed is paused.
- **Production-minded**: per-IP rate limiting, configurable CORS, Docker image, CI, 120+ automated tests.

## How arbitrage detection works
For a two-way market with decimal odds `O_i` at the best book for each outcome:

```
s   = Σ 1 / O_i             arbitrage exists when s < 1
ROI = (1 / s − 1) × 100
stake_i = bankroll × (1 / O_i) / s        (equal payout whichever outcome wins)
```

Example: Book A has the home team at 2.10, Book B has the away team at 2.10.
`s = 1/2.10 + 1/2.10 = 0.952`, so ROI ≈ 5.0%. Staking $50 on each returns $105 either way for $100 in.

## Engineering decisions
These are the problems that made it a real system rather than a formula:

- **Phantom arbs from conditional playoff matchups.** The provider lists every *possible* playoff pairing at the
  same kickoff time (for example, all four semifinal combinations before the quarterfinals are played), with real
  odds attached. Some of those produced "arbs" on games that don't exist. I found it by pulling the raw event list
  and noticing the same teams in several events at one timestamp. The filter drops any event whose team appears in
  2+ events at the same kickoff and sport (`app/event_filters.py`, tested against the real data that exposed it).
- **Freshness that can't lie.** Quotes only refresh once per poll, so the freshness window must outlast the poll
  interval or every quote looks stale between polls. The effective window is `max(MAX_QUOTE_AGE, poll + 30s)`,
  the API publishes it via `/meta`, and the UI recomputes freshness from the clock at render time instead of
  trusting fetch time.
- **Stale-leg protection.** An arb needs both prices to be real at the same moment. Opportunities are rejected
  when the two best legs were last seen further apart than `MAX_QUOTE_SKEW_SECONDS`, and invalid prices
  (≤ 1.0) are dropped at normalization.
- **Quota guard.** The free tier is 500 requests a month. Before each poll the worker reads the remaining quota
  from the provider's free `/sports` endpoint, pauses below a floor, resumes after the reset, and records the
  state in the database so the UI can say "Live feed paused" instead of silently going stale.
- **Stateless demo that is never empty.** Simulated prices are a pure function of (fixture, time). Three
  fixtures share a period with phases 120° apart; the lowest of three evenly spaced sine waves is always ≤ -0.5,
  so at least one arb is open at every instant. A test checks it at 10-second resolution. Opportunity ids are
  deterministic (UUIDv5), so a selected card survives refreshes.
- **Consistent reads.** Opportunity and leg updates happen in one transaction (`flush`, then a single commit), so
  API readers never see a half-written arb.
- **Time zones.** The backend stores naive UTC; the client parses zone-less timestamps as UTC (browsers otherwise
  read them as local time, which silently shifts every countdown).
- **Operational hygiene.** Provider errors embed the request URL, which contains the API key, so worker logs scrub
  it. Rate limits key on the real client IP only when explicitly told a trusted proxy is in front.

## Architecture

```mermaid
flowchart LR
  Browser["Browser<br/>Next.js 16 (Vercel)"] -->|"GET /opportunities, /meta<br/>source = live or demo"| API
  subgraph Render["API service (Render, Docker)"]
    API["FastAPI<br/>CORS + rate limit"]
    Poller["Poller thread<br/>quota guard + arb engine"]
    Demo["Demo generator<br/>stateless, from the clock"]
  end
  Odds["The Odds API"] -->|odds JSON| Poller
  Poller -->|"normalize + upsert<br/>opportunities"| DB[("Postgres (Neon)")]
  API -->|live reads| DB
  API --> Demo
```

The poller can also run as a separate process (`python worker.py`) when you have somewhere to host a worker.
Core tables: `event`, `market`, `outcome`, `book`, `oddslatest`, `opportunity`, `opportunityleg`, plus `feedstate`
(live-feed health and quota).

### Current Architecture (Backend MVP)

```mermaid
flowchart TB
  %% =========================
  %% CURRENT MVP ARCHITECTURE
  %% =========================

  User["Developer / Tester<br/>(PowerShell, Browser)"]
  OddsAPI["(The Odds API<br/>External Odds Provider)"]

  subgraph Backend["Backend (FastAPI + Worker)"]
    Worker["worker.py<br/>1) ingest_once()<br/>2) compute_arbs_once()"]
    API["FastAPI<br/>/health<br/>/opportunities<br/>/opportunities/{id}"]
    ArbMath["arb_math.py<br/>sum_inverse, roi%"]
    CRUD["crud.py<br/>upsert_* helpers"]
  end

  subgraph DB["Postgres (Docker)"]
    EventT["event<br/>(sport_key, teams, commence_time)"]
    MarketT["market<br/>(h2h per event)"]
    OutcomeT["outcome<br/>(home/away)"]
    BookT["book<br/>(bookmakers)"]
    OddsT["oddslatest<br/>(outcome_id, book_id, odds_decimal,<br/>last_update, updated_at)"]
    OppT["opportunity<br/>(market_id, roi%, sum_inverse, updated_at)"]
    OppLegT["opportunityleg<br/>(opportunity_id, outcome_id,<br/>book_id, odds_decimal)"]
  end

  %% User interactions
  User -->|HTTP requests| API
  API -->|JSON response| User

  %% Ingestion
  Worker -->|"Poll odds (every N seconds)"| OddsAPI
  OddsAPI -->|Odds JSON| Worker
  Worker -->|Normalize + upsert| CRUD
  CRUD -->|INSERT/UPDATE| EventT
  CRUD -->|INSERT/UPDATE| MarketT
  CRUD -->|INSERT/UPDATE| OutcomeT
  CRUD -->|INSERT/UPDATE| BookT
  CRUD -->|INSERT/UPDATE| OddsT

  %% Arb computation
  Worker -->|Read markets/outcomes/odds| MarketT
  Worker -->|Read event metadata| EventT
  Worker -->|Read latest odds| OddsT

  Worker -->|Compute arb candidates| ArbMath
  ArbMath -->|"s = Σ(1/odds)<br/>ROI% = (1/s - 1)*100"| Worker

  %% Persistence + cleanup
  Worker -->|Write current opportunities| CRUD
  CRUD -->|INSERT/UPDATE| OppT
  CRUD -->|INSERT/UPDATE| OppLegT

  Worker -->|"Cleanup invalid/stale opps<br/>(delete legs then opp)"| CRUD
  CRUD -->|DELETE| OppLegT
  CRUD -->|DELETE| OppT

  %% API reads from DB
  API -->|Query opportunities| OppT
  API -->|Query legs + join metadata| OppLegT
  API -->|"Join: event/market/outcome/book (for richer responses)"| DB
```

**Key interactions (current MVP)**

- **Worker → Odds Provider**: polls odds periodically.
- **Worker → Postgres**: stores normalized odds + metadata.
- **Worker → ArbMath**: computes arb condition and ROI.
- **Worker → Postgres**: writes current opportunities and deletes stale ones.
- **FastAPI → Postgres**: serves opportunities as JSON.
- **User → FastAPI**: queries `/opportunities` to see live arbs.

---

### Future Architecture (Web + Mobile + Real-Time)

```mermaid
flowchart TB
  %% =========================
  %% FUTURE ARCHITECTURE
  %% =========================

  OddsAPI[(The Odds API<br/>External Odds Provider)]

  subgraph Clients["Clients"]
    Web["Web UI<br/>Next.js + Tailwind<br/>Opportunities Table<br/>Detail View + Stake Calc"]
    Mobile["Mobile App (Optional)<br/>Expo React Native<br/>Same screens as Web"]
  end

  subgraph Backend["Backend"]
    API["FastAPI API<br/>REST endpoints<br/>+ (optional) SSE/WebSocket"]
    Worker["worker.py<br/>Ingest + Arb Engine"]
  end

  subgraph Infra["Infra / Data Layer"]
    DB[(Postgres)]
    Cache["(Optional) Redis<br/>cache + rate limiting<br/>pub/sub for realtime"]
  end

  subgraph Optional["Optional Services"]
    Auth["Auth (optional)<br/>JWT / OAuth<br/>User prefs + alerts"]
    Notify["Notifications (optional)<br/>Email/Discord/Push<br/>'Arb > X%'<br/>watchlists"]
    Observability["Observability (optional)<br/>Logs + Metrics<br/>Error tracking"]
  end

  %% Odds ingestion
  Worker -->|Poll odds| OddsAPI
  OddsAPI -->|Odds JSON| Worker
  Worker -->|Store normalized odds| DB

  %% Arb computation + persistence
  Worker -->|Compute + upsert opps| DB
  Worker -->|Cleanup stale opps| DB

  %% API reads
  API -->|Read opportunities + joins| DB
  API <-->|Optional cache + pub/sub| Cache

  %% Clients consume
  Web -->|HTTP REST /opportunities| API
  Mobile -->|HTTP REST /opportunities| API

  %% Optional realtime updates
  API -->|Optional: SSE/WebSocket push updates| Web
  API -->|Optional: SSE/WebSocket push updates| Mobile

  %% Optional auth + prefs
  Web -->|Login optional| Auth
  Mobile -->|Login optional| Auth
  API -->|Verify tokens + load prefs| Auth

  %% Optional notifications
  API -->|Trigger alerts arb threshold hit| Notify
  Notify -->|Messages| Web
  Notify -->|Messages| Mobile

  %% Observability
  Backend --> Observability
  Worker --> Observability
```

**What changes in the "future" version**

- **Next.js Web UI** becomes the primary consumer of `/opportunities`.
- **Mobile app (Expo)** reuses the same API.
- **Optionally add:**
  - **Redis** for caching / rate limiting / pub-sub for real-time feeds
  - **SSE/WebSocket** to push new opportunities without polling
  - **Auth + user preferences** (ROI thresholds, sport filters, saved books)
  - **Notifications** when an arb meets criteria

## Next upgrades (after MVP)
- Add spreads/totals (requires line matching + push rules)
- Add an alerts service (email/Discord/webhooks)
- Add history tables (time series of opportunities)
- Add auth + user saved filters
- Add Redis queue + scheduler (Celery/RQ) for production scaling
- Add a mobile Expo app that consumes the same API

---

## Tech stack
**Backend:** Python 3.13, FastAPI, SQLModel/SQLAlchemy, Postgres (psycopg 3), httpx, pytest.
**Frontend:** Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Vitest.
**Ops:** Docker, GitHub Actions CI, Render + Neon + Vercel (see [`DEPLOY.md`](DEPLOY.md)).

## Run it locally
Prereqs: Docker Desktop, Python 3.13, Node 22.

```bash
# 1. Postgres
docker compose up -d

# 2. API
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env                                # then set ODDS_API_KEY
uvicorn app.main:app --reload --port 8000              # docs at http://localhost:8000/docs

# 3. Poller (new terminal, same venv)
python worker.py

# 4. Frontend (new terminal)
cd frontend && npm install
echo "NEXT_PUBLIC_API_BASE=http://localhost:8000" > .env.local
npm run dev                                            # http://localhost:3000
```

No API key? Open `http://localhost:3000/?source=demo`. The demo needs no key, worker or database.
All settings are documented in [`.env.example`](.env.example).

## Tests
```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest   # ~95 tests, no database needed
cd frontend && npm test                                                 # ~31 tests
```
CI runs both suites plus the type-check, lint and production build on every push.

## API
| Endpoint | Purpose |
|---|---|
| `GET /opportunities?source=live\|demo&min_roi=&sport_key=` | Current arbs, best ROI first |
| `GET /opportunities/{id}` | One live opportunity with its legs |
| `POST /calc-stakes` | Split a bankroll across outcomes |
| `GET /meta` | Freshness window and live-feed health (paused, last updated) |
| `GET /health` | Liveness (exempt from rate limiting) |

## Limitations and roadmap
- Moneyline (`h2h`) only; spreads and totals need line matching and push rules.
- Two-way markets; three-way markets (draws) are not modeled.
- Live data is limited by the free API tier, so the hosted live feed refreshes a few times a day.
- Ideas: alerts (email/Discord), opportunity history, user-saved filters, push updates over SSE.

## Disclaimer
A portfolio project. Odds are informational, can be delayed or wrong, and nothing here is betting advice.
Use licensed odds data and respect the terms of the provider and the sportsbooks.
