from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine, select

import worker
from app import demo_feed
from app.demo_feed import FIXTURES, demo_kickoff, demo_quotes
from app.event_filters import find_conditional_event_ids
from app.models import Event, Opportunity
from app.sources import DEMO_PROVIDER

T0 = datetime(2026, 12, 23, 0, 0)


def best_sum(f, t):
    q = demo_quotes(f, t)
    return 1 / max(v["home"] for v in q.values()) + 1 / max(v["away"] for v in q.values())


def test_all_demo_odds_are_valid_decimal_odds():
    for i in range(0, 24 * 60, 7):
        for f in FIXTURES:
            for prices in demo_quotes(f, T0 + timedelta(minutes=i)).values():
                assert all(o > 1.0 for o in prices.values())


def test_demo_is_never_empty():
    # at least one fixture is an arb at every sampled instant (10s steps over 2 days)
    for i in range(0, 2 * 24 * 360):
        t = T0 + timedelta(seconds=10 * i)
        assert any(best_sum(f, t) < 1.0 for f in FIXTURES), t


def test_arbs_open_and_close_for_every_fixture():
    for f in FIXTURES:
        sums = [best_sum(f, T0 + timedelta(minutes=m)) for m in range(0, 24 * 60, 2)]
        assert min(sums) < 1.0 < max(sums), f.key


def test_demo_roi_is_plausible():
    rois = [
        (1 / s - 1) * 100
        for f in FIXTURES
        for m in range(0, 24 * 60, 3)
        if (s := best_sum(f, T0 + timedelta(minutes=m))) < 1.0
    ]
    assert 0 < max(rois) < 5  # realistic-looking, not absurd


def test_fixtures_are_fictional_and_unambiguous():
    teams = [t for f in FIXTURES for t in (f.home_team, f.away_team)]
    assert len(teams) == len(set(teams))  # no team plays twice, so the conditional filter never fires
    keys = [f.key for f in FIXTURES]
    assert len(keys) == len(set(keys))
    real = {"Miami Hurricanes", "Los Angeles Lakers", "Kansas City Chiefs", "Notre Dame Fighting Irish"}
    assert not real & set(teams)


def test_kickoff_always_in_the_future_and_within_a_day():
    for f in FIXTURES:
        for h in range(0, 48, 3):
            now = T0 + timedelta(hours=h, minutes=17)
            k = demo_kickoff(f, now)
            assert timedelta(minutes=30) < k - now <= timedelta(hours=24, minutes=30)


@pytest.fixture()
def engine(monkeypatch):
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(eng)
    monkeypatch.setattr(worker, "engine", eng)
    return eng


def test_tick_and_compute_produce_demo_opportunities(engine):
    now = worker.utcnow_naive()
    with Session(engine) as s:
        assert demo_feed.tick(s, now) == len(FIXTURES)
        events = s.exec(select(Event)).all()
        assert len(events) == len(FIXTURES) and all(e.provider == DEMO_PROVIDER for e in events)
        assert find_conditional_event_ids(events) == set()

    worker.compute_arbs_once(DEMO_PROVIDER)

    expected = sum(1 for f in FIXTURES if best_sum(f, now) < 1.0)
    with Session(engine) as s:
        opps = s.exec(select(Opportunity)).all()
    assert expected >= 1
    assert len(opps) == expected
    assert all(o.roi_percent > 0 and o.sum_inverse < 1 for o in opps)


def test_tick_is_idempotent(engine):
    now = worker.utcnow_naive()
    with Session(engine) as s:
        demo_feed.tick(s, now)
        demo_feed.tick(s, now + timedelta(seconds=20))
        assert len(s.exec(select(Event)).all()) == len(FIXTURES)


def test_compute_provider_filter_leaves_other_feeds_alone(engine):
    now = worker.utcnow_naive()
    with Session(engine) as s:
        demo_feed.tick(s, now)
    worker.compute_arbs_once("odds_api")  # live-only pass must not touch demo markets
    with Session(engine) as s:
        assert s.exec(select(Opportunity)).all() == []
