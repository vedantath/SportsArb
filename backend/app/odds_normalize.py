from __future__ import annotations

def american_to_decimal(american: float) -> float:
    # +150 => 2.5 ; -200 => 1.5
    if american == 0:
        raise ValueError("American odds cannot be 0")
    if american > 0:
        return 1.0 + (american / 100.0)
    return 1.0 + (100.0 / abs(american))

def ensure_decimal(price) -> float:
    """Accepts provider price formats and returns decimal odds.

    - If it's already decimal (e.g., 1.91), return as float.
    - If it's american (e.g., -110, +150), convert.
    """
    p = float(price)
    # Heuristic: american odds are typically >= 100 or <= -100; decimals usually between 1.01..100
    if p >= 100 or p <= -100:
        return american_to_decimal(p)
    return p
