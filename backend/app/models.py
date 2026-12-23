#from __future__ import annotations
from typing import List, Optional
#from typing import Optional
from datetime import datetime, timezone
from sqlmodel import SQLModel, Field, Relationship, UniqueConstraint
import uuid

def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Event(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    provider: str = Field(default="odds_api")
    provider_event_id: str = Field(index=True)
    sport_key: str = Field(index=True)

    commence_time: datetime = Field(index=True)
    home_team: str
    away_team: str

    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    markets: List["Market"] = Relationship(back_populates="event")


class Book(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    key: str = Field(index=True, unique=True)
    title: str

    created_at: datetime = Field(default_factory=utcnow)


class Market(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    event_id: uuid.UUID = Field(foreign_key="event.id", index=True)

    # e.g. h2h, spreads, totals
    market_key: str = Field(index=True)

    # for spreads/totals later
    line: Optional[float] = Field(default=None, index=True)

    created_at: datetime = Field(default_factory=utcnow)

    event: Event = Relationship(back_populates="markets")
    outcomes: List["Outcome"] = Relationship(back_populates="market")

    __table_args__ = (
        UniqueConstraint("event_id", "market_key", "line", name="uq_market_signature"),
    )


class Outcome(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    market_id: uuid.UUID = Field(foreign_key="market.id", index=True)

    # stable outcome key for your app (home/away/draw/over/under)
    outcome_key: str = Field(index=True)
    label: str

    created_at: datetime = Field(default_factory=utcnow)

    market: Market = Relationship(back_populates="outcomes")

    __table_args__ = (
        UniqueConstraint("market_id", "outcome_key", name="uq_market_outcome"),
    )


class OddsLatest(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    outcome_id: uuid.UUID = Field(foreign_key="outcome.id", index=True)
    book_id: uuid.UUID = Field(foreign_key="book.id", index=True)

    odds_decimal: float
    last_update: datetime = Field(default_factory=utcnow, index=True)
    updated_at: datetime = Field(default_factory=utcnow)

    __table_args__ = (
        UniqueConstraint("outcome_id", "book_id", name="uq_latest_odds"),
    )


class Opportunity(SQLModel, table=True):
    """Current best arb per market (overwrite/update)."""
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    market_id: uuid.UUID = Field(foreign_key="market.id", index=True, unique=True)

    roi_percent: float = Field(index=True)
    sum_inverse: float
    updated_at: datetime = Field(default_factory=utcnow, index=True)

class OpportunityLeg(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    opportunity_id: uuid.UUID = Field(foreign_key="opportunity.id", index=True)

    outcome_id: uuid.UUID = Field(foreign_key="outcome.id", index=True)
    book_id: uuid.UUID = Field(foreign_key="book.id", index=True)
    odds_decimal: float

    __table_args__ = (
        UniqueConstraint("opportunity_id", "outcome_id", name="uq_opp_outcome_leg"),
    )


class FeedState(SQLModel, table=True):
    """Health of a data feed, shared between the worker (writer) and the API (reader)."""
    key: str = Field(primary_key=True)  # e.g. "live"
    last_success_at: Optional[datetime] = None
    quota_remaining: Optional[int] = None
    paused: bool = False  # live polling stopped to protect the API quota
    updated_at: datetime = Field(default_factory=utcnow)
