# Sports Arbitrage MVP (FastAPI + Postgres)

This is a starter MVP backend that:
- Ingests bookmaker odds from an odds provider (example connector: The Odds API-style JSON)
- Normalizes + stores **latest odds** per (event, market, outcome, book)
- Computes **arbitrage opportunities** (MVP: moneyline / `h2h`)
- Exposes a FastAPI API for web/mobile clients

> ✅ MVP focus: pregame NBA/NFL/NCAAF, moneyline (`h2h`) only.
> ⚠️ Use licensed/authorized odds data sources. Respect provider + sportsbook terms.

---

## 1) Quick start (local)

### Prereqs
- Docker Desktop
- Python 3.11+

### 1. Start Postgres
```bash
docker compose up -d
```

### 2. Create a venv + install deps
```bash
cd backend
python -m venv .venv
# mac/linux
source .venv/bin/activate
# windows
# .venv\Scripts\activate

pip install -r requirements.txt
```

### 3. Configure environment
Copy `.env.example` to `.env` and fill:
- `ODDS_API_KEY`
- `SPORT_KEYS` (defaults include NBA/NFL/NCAAF)
- `MARKETS` (defaults to h2h)
- `REGIONS` (provider-specific; keep default unless needed)
- `DEMO_MODE` (default `false`): the worker also publishes **simulated** fixtures (fictional teams, prices that drift so arbs open and close). They go through the same arb detection as real odds, are tagged `source=demo`, and the UI labels them clearly. Works with no `ODDS_API_KEY`, so a hosted demo is never empty. `DEMO_TICK_SECONDS` controls how often prices move.
- `SKIP_CONDITIONAL_EVENTS` (default `true`): ignore hypothetical playoff pairings, i.e. events whose teams appear in several events at the same kickoff

```bash
cp .env.example .env
```

### 4. Run the API
```bash
uvicorn app.main:app --reload --port 8000
```

Open docs:
- http://localhost:8000/docs

### 5. Run the worker (ingest + arb engine)
In another terminal:
```bash
cd backend
python worker.py
```

### 6. Run the tests
```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest   # no database needed
cd frontend && npm test
```

---

## 2) Architecture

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

---

## 3) What you get

### API endpoints
- `GET /health`
- `GET /opportunities?min_roi=0.5&sport_key=americanfootball_nfl&max_age_seconds=30`
- `GET /opportunities/{opportunity_id}`
- `POST /calc-stakes` (given total stake, returns per-leg stakes)

---

## 4) Next upgrades (after MVP)
- Add spreads/totals (requires line matching + push rules)
- Add an alerts service (email/Discord/webhooks)
- Add history tables (time series of opportunities)
- Add auth + user saved filters
- Add Redis queue + scheduler (Celery/RQ) for production scaling
- Add a mobile Expo app that consumes the same API

---

## 5) Troubleshooting
- If no opportunities show up, it may simply mean there are no arbs right now.
- Reduce filters: `min_roi=0` and `max_age_seconds=120`.
- Check worker logs for provider errors (API key, rate limits, wrong sport key).

SportsArb - vedantath


![alt text](image.png)
