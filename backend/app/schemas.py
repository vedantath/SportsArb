from __future__ import annotations
from datetime import datetime
from typing import List, Optional
import uuid
from pydantic import BaseModel, Field, field_validator

class OpportunityLegOut(BaseModel):
    outcome_id: uuid.UUID
    outcome_key: str
    outcome_label: str
    book_id: uuid.UUID
    book_key: str
    book_title: str
    odds_decimal: float

class OpportunityOut(BaseModel):
    id: uuid.UUID
    market_id: uuid.UUID
    roi_percent: float
    sum_inverse: float
    updated_at: datetime
    
    # for UI convenience
    sport_key: str
    commence_time: datetime
    home_team: str
    away_team: str
    market_key: str
    source: str = "live"  # "live" (real odds) or "demo" (simulated)

    # best leg per outcome (populated by the list endpoint; detail returns legs separately)
    legs: List[OpportunityLegOut] = Field(default_factory=list)

class OpportunityDetailOut(BaseModel):
    opportunity: OpportunityOut
    legs: List[OpportunityLegOut]

class CalcStakesIn(BaseModel):
    total_stake: float = Field(gt=0)
    odds_by_outcome: dict[str, float]

    @field_validator("odds_by_outcome")
    @classmethod
    def _valid_odds(cls, v: dict[str, float]) -> dict[str, float]:
        if len(v) < 2:
            raise ValueError("at least two outcomes are required")
        bad = [k for k, o in v.items() if not (o > 1.0)]
        if bad:
            raise ValueError(f"decimal odds must be > 1.0 (invalid: {', '.join(bad)})")
        return v

class CalcStakesOut(BaseModel):
    stakes_by_outcome: dict[str, float]
