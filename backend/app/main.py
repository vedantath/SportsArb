from __future__ import annotations
from contextlib import asynccontextmanager
import threading
from datetime import datetime, timezone
from typing import Literal
import uuid

from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select

from .db import engine, init_db
from .settings import settings
from .crud import list_opportunities, get_opportunity_detail, get_feed_state
from .schemas import OpportunityOut, OpportunityDetailOut, OpportunityLegOut, CalcStakesIn, CalcStakesOut
from .arb_math import calc_stakes
from .sources import LIVE_PROVIDER
from .ratelimit import SlidingWindowLimiter
from .demo_feed import demo_opportunities
from .models import OpportunityLeg, Book, Outcome, Market, Event, Opportunity


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    stop = threading.Event()
    poller: threading.Thread | None = None
    if settings.RUN_WORKER_IN_API:
        if settings.ODDS_API_KEY:
            import worker  # top-level module next to app/; imported lazily so tests and the API alone don't need it

            poller = threading.Thread(target=worker.run_loop, args=(worker.OddsProvider(), stop), name="poller", daemon=True)
            poller.start()
            print("[api] live poller started in-process")
        else:
            print("[api] RUN_WORKER_IN_API is set but ODDS_API_KEY is empty: live feed disabled (Demo still works)")
    yield
    stop.set()
    if poller:
        poller.join(timeout=5)


app = FastAPI(title="Arbitrage MVP API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    # Next falls back to 3001+ if 3000 is busy; disabled in production via ALLOW_LOCALHOST_ORIGINS=false
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+" if settings.ALLOW_LOCALHOST_ORIGINS else None,
    allow_credentials=False,  # the API has no cookies or auth, so credentialed CORS buys nothing
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

limiter = SlidingWindowLimiter(settings.RATE_LIMIT_PER_MINUTE)


def _client_ip(request: Request) -> str:
    if settings.TRUST_PROXY_HEADERS:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()  # the proxy appends the real client first
    return request.client.host if request.client else "unknown"


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method != "OPTIONS" and request.url.path != "/health":  # CORS preflights and health checks are free
        allowed, retry_after = limiter.check(_client_ip(request))
        if not allowed:
            return JSONResponse(
                {"detail": "Too many requests"},
                status_code=429,
                headers={"Retry-After": str(int(retry_after) + 1)},
            )
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    return response


def get_session():
    with Session(engine) as session:
        yield session


def _build_opportunity_out(
    opp: Opportunity,
    market: Market | None,
    event: Event | None,
    legs: list[OpportunityLegOut] | None = None,
) -> OpportunityOut:
    return OpportunityOut(
        id=opp.id,
        market_id=opp.market_id,
        roi_percent=opp.roi_percent,
        sum_inverse=opp.sum_inverse,
        updated_at=opp.updated_at,
        sport_key=event.sport_key if event else "",
        commence_time=event.commence_time if event else None,
        home_team=event.home_team if event else "",
        away_team=event.away_team if event else "",
        market_key=market.market_key if market else "",
        source="live",
        legs=legs or [],
    )


def _legs_by_opportunity(session: Session, opp_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[OpportunityLegOut]]:
    """Fetch enriched legs (outcome + book info) for many opportunities in one query."""
    result: dict[uuid.UUID, list[OpportunityLegOut]] = {oid: [] for oid in opp_ids}
    if not opp_ids:
        return result
    rows = session.exec(
        select(OpportunityLeg, Outcome, Book)
        .join(Outcome, Outcome.id == OpportunityLeg.outcome_id)
        .join(Book, Book.id == OpportunityLeg.book_id)
        .where(OpportunityLeg.opportunity_id.in_(opp_ids))
    ).all()
    for leg, outcome, book in rows:
        result[leg.opportunity_id].append(
            OpportunityLegOut(
                outcome_id=leg.outcome_id,
                outcome_key=outcome.outcome_key,
                outcome_label=outcome.label,
                book_id=leg.book_id,
                book_key=book.key,
                book_title=book.title,
                odds_decimal=leg.odds_decimal,
            )
        )
    return result


@app.get("/health")
def health():
    return {"ok": True}


def _live_status() -> dict:
    """Health of the live feed. A status lookup failing must never take /meta (and so the UI) down."""
    try:
        with Session(engine) as session:
            st = get_feed_state(session, "live")
    except Exception:
        st = None
    return {
        "paused": bool(st and st.paused),  # polling stopped to protect the API quota
        "last_updated": st.last_success_at.isoformat() if st and st.last_success_at else None,
    }


@app.get("/meta")
def meta():
    """Timing config and feed health the UI needs, without hardcoding any of it."""
    return {
        "poll_interval_seconds": settings.POLL_INTERVAL_SECONDS,
        "fresh_window_seconds": settings.effective_quote_age_seconds,
        "live": _live_status(),
    }


@app.get("/opportunities", response_model=list[OpportunityOut])
def opportunities(
    min_roi: float = Query(0.0, description="Minimum ROI percent"),
    sport_key: str | None = Query(None),
    max_age_seconds: int | None = Query(None),
    source: Literal["live", "demo"] = Query("live", description="live = real odds; demo = simulated fixtures"),
):
    if source == "demo":
        # Stateless and generated from the clock: needs no database, worker or setting.
        # Always fresh by construction, so max_age_seconds has nothing to filter.
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        return demo_opportunities(now, min_roi=min_roi, sport_key=sport_key)

    with Session(engine) as session:
        rows = list_opportunities(
            session,
            min_roi=min_roi,
            sport_key=sport_key,
            max_age_seconds=max_age_seconds,
            provider=LIVE_PROVIDER,
        )
        legs = _legs_by_opportunity(session, [opp.id for (opp, _, _) in rows])
        return [_build_opportunity_out(opp, market, event, legs.get(opp.id)) for (opp, market, event) in rows]


@app.get("/opportunities/{opp_id}", response_model=OpportunityDetailOut)
def opportunity_detail(opp_id: uuid.UUID, session: Session = Depends(get_session)):
    res = get_opportunity_detail(session, opp_id)
    if not res:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    opp, market, event, _ = res
    legs = _legs_by_opportunity(session, [opp.id])[opp.id]
    return OpportunityDetailOut(opportunity=_build_opportunity_out(opp, market, event), legs=legs)


@app.post("/calc-stakes", response_model=CalcStakesOut)
def calc_stakes_endpoint(payload: CalcStakesIn):
    stakes = calc_stakes(payload.total_stake, payload.odds_by_outcome)
    return CalcStakesOut(stakes_by_outcome={k: round(v, 2) for k, v in stakes.items()})
