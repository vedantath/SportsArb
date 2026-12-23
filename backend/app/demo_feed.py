"""Simulated odds for the "Demo" option in the UI.

Real arbitrage is rare, so a public demo would usually be empty. This module
describes *fictional* fixtures whose prices drift so that arbs open and close
on a schedule. It is stateless: prices are a pure function of (fixture, time),
computed on request. Nothing is stored and no worker or setting is involved,
so the Demo option works on any deployment. The arb math is the same code the
live feed uses (arb_math), and the UI labels everything as simulated.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from .arb_math import arb_roi_percent, inverse_sum
from .schemas import OpportunityLegOut, OpportunityOut

BOOK_TITLES = {
    "demo_alpha": "Demo Book Alpha",
    "demo_beta": "Demo Book Beta",
    "demo_gamma": "Demo Book Gamma",
}

# Margin of the best available prices: sum(1/odds) = 1 + margin. Negative = arb.
_MARGIN_OFFSET = 0.012
_MARGIN_AMPLITUDE = 0.035  # -> margin in [-0.023, +0.047]; arb roughly 39% of the time
# Prices at the "other" books carry at least this overround, so alpha/beta always
# hold the best home/away price while margin stays below it.
_OTHER_BOOK_OVERROUND = 1.08


@dataclass(frozen=True)
class DemoFixture:
    key: str
    sport_key: str
    away_team: str
    home_team: str
    kickoff_hour: float  # hours after 00:00 UTC; the fixture recurs daily
    p_home: float  # "fair" home win probability
    period_minutes: float  # how long one open/close cycle of the arb takes
    phase: float  # radians; staggers fixtures so arbs overlap


# The first three fixtures share a period with phases 120 degrees apart. The lowest of
# three evenly spaced sine waves is always <= -0.5, so at least one of them is in its
# arb window at every instant: the demo is never empty.
_ANCHOR_PERIOD = 10.0

# All fictional: no real teams, so nobody mistakes this for real odds.
FIXTURES: tuple[DemoFixture, ...] = (
    DemoFixture("hawks-wolves", "basketball_nba", "Sample Wolves", "Demo Hawks", 19.0, 0.58, _ANCHOR_PERIOD, 0.0),
    DemoFixture("comets-titans", "basketball_nba", "Test Titans", "Mock Comets", 21.5, 0.47, _ANCHOR_PERIOD, 2 * math.pi / 3),
    DemoFixture("rovers-kings", "americanfootball_nfl", "Placeholder Kings", "Example Rovers", 18.0, 0.64, _ANCHOR_PERIOD, 4 * math.pi / 3),
    DemoFixture("storm-miners", "americanfootball_nfl", "Fiction Miners", "Demo Storm", 22.0, 0.52, 14.0, 4.6),
    DemoFixture("owls-bears", "americanfootball_ncaaf", "Sample Bears", "Demo Owls", 17.0, 0.71, 11.0, 2.7),
    DemoFixture("sparks-giants", "americanfootball_ncaaf", "Mock Giants", "Test Sparks", 20.0, 0.43, 13.0, 5.5),
    DemoFixture("jets-pilots", "basketball_nba", "Fiction Pilots", "Sample Jets", 23.0, 0.55, 8.0, 0.9),
    DemoFixture("foxes-rams", "americanfootball_ncaaf", "Demo Rams", "Example Foxes", 16.0, 0.61, 15.0, 3.9),
)


def demo_margin(f: DemoFixture, t: datetime) -> float:
    """Margin of the best prices at time t (naive UTC). Below 0 means an arb exists."""
    minutes = (t - datetime(2000, 1, 1)).total_seconds() / 60.0
    return _MARGIN_OFFSET + _MARGIN_AMPLITUDE * math.sin(2 * math.pi * minutes / f.period_minutes + f.phase)


def demo_quotes(f: DemoFixture, t: datetime) -> dict[str, dict[str, float]]:
    """Decimal odds per book for a fixture: {book_key: {"home": x, "away": y}}."""
    m = demo_margin(f, t)
    p, q = f.p_home, 1.0 - f.p_home
    o = _OTHER_BOOK_OVERROUND
    return {
        # alpha has the best home price, beta the best away price
        "demo_alpha": {"home": round(1 / (p * (1 + m)), 2), "away": round(1 / (q * o), 2)},
        "demo_beta": {"home": round(1 / (p * o), 2), "away": round(1 / (q * (1 + m)), 2)},
        "demo_gamma": {"home": round(1 / (p * (o + 0.02)), 2), "away": round(1 / (q * (o + 0.02)), 2)},
    }


def demo_kickoff(f: DemoFixture, now: datetime) -> datetime:
    """Next kickoff at least 30 minutes away, so demo games never 'start' mid-demo."""
    day = datetime(now.year, now.month, now.day)
    kickoff = day + timedelta(hours=f.kickoff_hour)
    while kickoff <= now + timedelta(minutes=30):
        kickoff += timedelta(days=1)
    return kickoff


_NAMESPACE = uuid.UUID("5a1d9f0e-0000-4000-8000-00000000d3a0")  # stable ids across requests


def _uid(*parts: str) -> uuid.UUID:
    return uuid.uuid5(_NAMESPACE, "/".join(parts))


def demo_opportunities(
    now: datetime,
    min_roi: float = 0.0,
    sport_key: str | None = None,
) -> list[OpportunityOut]:
    """Arbs open right now across the simulated fixtures, best ROI first."""
    out: list[OpportunityOut] = []
    for f in FIXTURES:
        if sport_key and f.sport_key != sport_key:
            continue
        quotes = demo_quotes(f, now)
        best = {
            side: max(quotes, key=lambda book: quotes[book][side])  # book with the best price
            for side in ("home", "away")
        }
        odds = {side: quotes[best[side]][side] for side in best}
        s = inverse_sum(list(odds.values()))
        if s >= 1.0:
            continue
        roi = arb_roi_percent(list(odds.values()))
        if roi < min_roi:
            continue
        labels = {"home": f.home_team, "away": f.away_team}
        out.append(OpportunityOut(
            id=_uid(f.key, "opp"),
            market_id=_uid(f.key, "market"),
            roi_percent=roi,
            sum_inverse=s,
            updated_at=now,
            sport_key=f.sport_key,
            commence_time=demo_kickoff(f, now),
            home_team=f.home_team,
            away_team=f.away_team,
            market_key="h2h",
            source="demo",
            legs=[
                OpportunityLegOut(
                    outcome_id=_uid(f.key, side),
                    outcome_key=side,
                    outcome_label=labels[side],
                    book_id=_uid(best[side]),
                    book_key=best[side],
                    book_title=BOOK_TITLES[best[side]],
                    odds_decimal=odds[side],
                )
                for side in ("home", "away")
            ],
        ))
    out.sort(key=lambda o: o.roi_percent, reverse=True)
    return out
