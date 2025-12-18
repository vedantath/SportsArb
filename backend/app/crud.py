from __future__ import annotations
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Tuple
import uuid

from sqlmodel import Session, select

from .models import Event, Book, Market, Outcome, OddsLatest, Opportunity, OpportunityLeg

def upsert_event(session: Session, data: dict) -> Event:
    stmt = select(Event).where(
        Event.provider == data["provider"],
        Event.provider_event_id == data["provider_event_id"],
    )
    ev = session.exec(stmt).first()
    if ev:
        ev.sport_key = data["sport_key"]
        ev.commence_time = data["commence_time"]
        ev.home_team = data["home_team"]
        ev.away_team = data["away_team"]
        ev.updated_at = datetime.utcnow()
    else:
        ev = Event(**data)
        session.add(ev)
    session.commit()
    session.refresh(ev)
    return ev

def upsert_book(session: Session, book_key: str, title: str) -> Book:
    b = session.exec(select(Book).where(Book.key == book_key)).first()
    if b:
        return b
    b = Book(key=book_key, title=title)
    session.add(b)
    session.commit()
    session.refresh(b)
    return b

def upsert_market(session: Session, event_id: uuid.UUID, market_key: str, line: float | None) -> Market:
    stmt = select(Market).where(
        Market.event_id == event_id,
        Market.market_key == market_key,
        Market.line == line,
    )
    m = session.exec(stmt).first()
    if m:
        return m
    m = Market(event_id=event_id, market_key=market_key, line=line)
    session.add(m)
    session.commit()
    session.refresh(m)
    return m

def upsert_outcome(session: Session, market_id: uuid.UUID, outcome_key: str, label: str) -> Outcome:
    stmt = select(Outcome).where(
        Outcome.market_id == market_id,
        Outcome.outcome_key == outcome_key,
    )
    o = session.exec(stmt).first()
    if o:
        # label may change slightly; keep latest
        o.label = label
    else:
        o = Outcome(market_id=market_id, outcome_key=outcome_key, label=label)
        session.add(o)
    session.commit()
    session.refresh(o)
    return o

def upsert_latest_odds(
    session: Session,
    outcome_id: uuid.UUID,
    book_id: uuid.UUID,
    odds_decimal: float,
    last_update: datetime,
) -> OddsLatest:
    stmt = select(OddsLatest).where(
        OddsLatest.outcome_id == outcome_id,
        OddsLatest.book_id == book_id,
    )
    row = session.exec(stmt).first()
    if row:
        row.odds_decimal = odds_decimal
        row.last_update = last_update
        row.updated_at = datetime.utcnow()
    else:
        row = OddsLatest(
            outcome_id=outcome_id,
            book_id=book_id,
            odds_decimal=odds_decimal,
            last_update=last_update,
        )
        session.add(row)
    session.commit()
    session.refresh(row)
    return row

def upsert_opportunity(
    session: Session,
    market_id: uuid.UUID,
    roi_percent: float,
    sum_inverse: float,
    legs: list[tuple[uuid.UUID, uuid.UUID, float]],  # (outcome_id, book_id, odds_decimal)
) -> Opportunity:
    opp = session.exec(select(Opportunity).where(Opportunity.market_id == market_id)).first()
    if not opp:
        opp = Opportunity(market_id=market_id, roi_percent=roi_percent, sum_inverse=sum_inverse)
        session.add(opp)
        session.commit()
        session.refresh(opp)
    else:
        opp.roi_percent = roi_percent
        opp.sum_inverse = sum_inverse
        opp.updated_at = datetime.utcnow()
        session.add(opp)
        session.commit()
        session.refresh(opp)

    # replace legs (simple MVP strategy)
    existing = session.exec(select(OpportunityLeg).where(OpportunityLeg.opportunity_id == opp.id)).all()
    for e in existing:
        session.delete(e)
    session.commit()

    for (outcome_id, book_id, odds_decimal) in legs:
        session.add(OpportunityLeg(
            opportunity_id=opp.id,
            outcome_id=outcome_id,
            book_id=book_id,
            odds_decimal=odds_decimal,
        ))
    session.commit()
    return opp

def list_opportunities(session: Session, min_roi: float, sport_key: str | None, max_age_seconds: int | None):
    from .models import Market, Event
    stmt = select(Opportunity, Market, Event).join(Market, Opportunity.market_id == Market.id).join(Event, Market.event_id == Event.id)
    if min_roi is not None:
        stmt = stmt.where(Opportunity.roi_percent >= float(min_roi))
    if sport_key:
        stmt = stmt.where(Event.sport_key == sport_key)
    if max_age_seconds is not None:
        cutoff = datetime.utcnow().timestamp() - int(max_age_seconds)
        stmt = stmt.where(Opportunity.updated_at >= datetime.utcfromtimestamp(cutoff))
    stmt = stmt.order_by(Opportunity.roi_percent.desc(), Opportunity.updated_at.desc()).limit(200)
    return session.exec(stmt).all()

def get_opportunity_detail(session: Session, opp_id: uuid.UUID):
    from .models import Market, Event
    opp = session.get(Opportunity, opp_id)
    if not opp:
        return None
    market = session.get(Market, opp.market_id)
    event = session.get(Event, market.event_id) if market else None
    legs = session.exec(select(OpportunityLeg).where(OpportunityLeg.opportunity_id == opp.id)).all()
    return opp, market, event, legs
