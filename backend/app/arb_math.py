from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Tuple

@dataclass(frozen=True)
class Leg:
    outcome_key: str
    book_key: str
    odds_decimal: float

def inverse_sum(odds: List[float]) -> float:
    return sum(1.0 / o for o in odds)

def arb_roi_percent(best_odds: List[float]) -> float:
    s = inverse_sum(best_odds)
    if s <= 0:
        return -100.0
    return (1.0 / s - 1.0) * 100.0

def calc_stakes(total_stake: float, odds_by_outcome: Dict[str, float]) -> Dict[str, float]:
    """Returns stakes per outcome such that payout is (approximately) equal.

    stake_i = T * (1/O_i) / sum(1/O_k)
    """
    inv = {k: 1.0 / v for k, v in odds_by_outcome.items()}
    s = sum(inv.values())
    if s <= 0:
        return {k: 0.0 for k in odds_by_outcome}
    return {k: total_stake * (inv[k] / s) for k in odds_by_outcome}
