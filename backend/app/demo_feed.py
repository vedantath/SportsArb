"""Simulated odds feed for the public demo.

Real arbitrage is rare, so a hosted demo would usually be empty. This feed
publishes *fictional* fixtures whose prices drift so that arbs open and close
on a schedule. It writes through the same crud functions as the live feed and
the worker's normal arb detection picks the arbs up, so the real freshness,
skew and arb math all run on it. Everything is tagged provider="demo" and the
UI labels it as simulated.

Prices are a pure function of (fixture, time), which keeps them testable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlmodel import Session

from . import crud
from .sources import DEMO_PROVIDER

BOOKS = {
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


def tick(session: Session, now: datetime) -> int:
    """Publish current simulated prices for every fixture. Returns fixtures updated."""
    books = {key: crud.upsert_book(session, key, title) for key, title in BOOKS.items()}
    for f in FIXTURES:
        ev = crud.upsert_event(session, {
            "provider": DEMO_PROVIDER,
            "provider_event_id": f"demo-{f.key}",
            "sport_key": f.sport_key,
            "commence_time": demo_kickoff(f, now),
            "home_team": f.home_team,
            "away_team": f.away_team,
        })
        market = crud.upsert_market(session, ev.id, "h2h", None)
        labels = {"home": f.home_team, "away": f.away_team}
        outcomes = {k: crud.upsert_outcome(session, market.id, k, labels[k]) for k in ("home", "away")}
        for book_key, prices in demo_quotes(f, now).items():
            for side, odds in prices.items():
                crud.upsert_latest_odds(session, outcomes[side].id, books[book_key].id, odds, now)
    return len(FIXTURES)
