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

---

## 2) What you get

### API endpoints
- `GET /health`
- `GET /opportunities?min_roi=0.5&sport_key=americanfootball_nfl&max_age_seconds=30`
- `GET /opportunities/{opportunity_id}`
- `POST /calc-stakes` (given total stake, returns per-leg stakes)

---

## 3) Next upgrades (after MVP)
- Add spreads/totals (requires line matching + push rules)
- Add an alerts service (email/Discord/webhooks)
- Add history tables (time series of opportunities)
- Add auth + user saved filters
- Add Redis queue + scheduler (Celery/RQ) for production scaling
- Add a mobile Expo app that consumes the same API

---

## 4) Troubleshooting
- If no opportunities show up, it may simply mean there are no arbs right now.
- Reduce filters: `min_roi=0` and `max_age_seconds=120`.
- Check worker logs for provider errors (API key, rate limits, wrong sport key).

SportsArb - vedantath


![alt text](image.png)