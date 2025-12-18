from __future__ import annotations
from datetime import datetime
from typing import List, Optional
import uuid
from pydantic import BaseModel, Field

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

class OpportunityDetailOut(BaseModel):
    opportunity: OpportunityOut
    legs: List[OpportunityLegOut]

class CalcStakesIn(BaseModel):
    total_stake: float = Field(gt=0)
    odds_by_outcome: dict[str, float]

class CalcStakesOut(BaseModel):
    stakes_by_outcome: dict[str, float]
