from datetime import datetime, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine, select

import worker
from app import crud
from app.models import Opportunity


@pytest.fixture()
def engine(monkeypatch):
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(eng)
    monkeypatch.setattr(worker, "engine", eng)
    return eng


def add_event(session, pid, away, home, t):
    ev = crud.upsert_event(session, {
        "provider": "odds_api", "provider_event_id": pid, "sport_key": "americanfootball_ncaaf",
        "commence_time": t, "home_team": home, "away_team": away,
    })
    market = crud.upsert_market(session, ev.id, "h2h", None)
    fd = crud.upsert_book(session, "fanduel", "FanDuel")
    dk = crud.upsert_book(session, "draftkings", "DraftKings")
    now = worker.utcnow_naive()
    for key, label, book, odds in (("home", home, fd, 2.2), ("away", away, dk, 2.2)):
        out = crud.upsert_outcome(session, market.id, key, label)
        crud.upsert_latest_odds(session, out.id, book.id, odds, now)
    return market


def test_conditional_events_get_no_opportunity_and_real_ones_do(engine, monkeypatch):
    monkeypatch.setattr(worker.settings, "SKIP_CONDITIONAL_EVENTS", True)
    semi = worker.utcnow_naive() + timedelta(days=20)
    real_t = worker.utcnow_naive() + timedelta(days=3)
    with Session(engine) as s:
        real_id = add_event(s, "real", "Miami", "Utah", real_t).id
        c1_id = add_event(s, "c1", "Iowa", "Miami", semi).id
        add_event(s, "c2", "Iowa", "Utah", semi)
        # pre-existing stale opportunity on a conditional market must be removed
        crud.upsert_opportunity(s, c1_id, 1.0, 0.99, [])

    worker.compute_arbs_once()

    with Session(engine) as s:
        market_ids = {o.market_id for o in s.exec(select(Opportunity)).all()}
    assert market_ids == {real_id}


def test_flag_off_keeps_conditional_events(engine, monkeypatch):
    monkeypatch.setattr(worker.settings, "SKIP_CONDITIONAL_EVENTS", False)
    semi = worker.utcnow_naive() + timedelta(days=20)
    with Session(engine) as s:
        add_event(s, "c1", "Iowa", "Miami", semi)
        add_event(s, "c2", "Iowa", "Utah", semi)

    worker.compute_arbs_once()

    with Session(engine) as s:
        assert len(s.exec(select(Opportunity)).all()) == 2
