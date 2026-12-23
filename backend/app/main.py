from __future__ import annotations
from contextlib import asynccontextmanager
from typing import Literal
import uuid

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select

from .db import engine, init_db
from .settings import settings
from .crud import list_opportunities, get_opportunity_detail
from .schemas import OpportunityOut, OpportunityDetailOut, OpportunityLegOut, CalcStakesIn, CalcStakesOut
from .arb_math import calc_stakes
from .sources import PROVIDER_FOR_SOURCE, source_for_provider
from .models import OpportunityLeg, Book, Outcome, Market, Event, Opportunity


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Arbitrage MVP API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],  # dev web
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",  # Next falls back to 3001+ if 3000 is busy
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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
        source=source_for_provider(event.provider if event else None),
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


@app.get("/meta")
def meta():
    """Timing config the UI needs to judge freshness without hardcoding it."""
    return {
        "poll_interval_seconds": settings.POLL_INTERVAL_SECONDS,
        "fresh_window_seconds": settings.effective_quote_age_seconds,
        "demo_available": settings.DEMO_MODE,
    }


@app.get("/opportunities", response_model=list[OpportunityOut])
def opportunities(
    min_roi: float = Query(0.0, description="Minimum ROI percent"),
    sport_key: str | None = Query(None),
    max_age_seconds: int | None = Query(None),
    source: Literal["live", "demo"] | None = Query(None, description="live = real odds, demo = simulated; omit for both"),
    session: Session = Depends(get_session),
):
    if source == "demo" and not settings.DEMO_MODE:
        return []  # leftover demo rows from an earlier run must not be served as if current
    rows = list_opportunities(
        session,
        min_roi=min_roi,
        sport_key=sport_key,
        max_age_seconds=max_age_seconds,
        provider=PROVIDER_FOR_SOURCE[source] if source else None,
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
