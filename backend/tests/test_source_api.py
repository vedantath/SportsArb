from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine

import worker
from app import crud, main

client = TestClient(main.app)  # no lifespan: tests supply their own engine


@pytest.fixture()
def live_db(monkeypatch):
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(eng)
    monkeypatch.setattr(main, "engine", eng)
    now = worker.utcnow_naive()
    with Session(eng) as s:
        ev = crud.upsert_event(s, {
            "provider": "odds_api", "provider_event_id": "live1", "sport_key": "basketball_nba",
            "commence_time": now + timedelta(hours=5), "home_team": "Real Home", "away_team": "Real Away",
        })
        m = crud.upsert_market(s, ev.id, "h2h", None)
        legs = []
        for key, label in (("home", "Real Home"), ("away", "Real Away")):
            o = crud.upsert_outcome(s, m.id, key, label)
            legs.append((o.id, crud.upsert_book(s, f"book_{key}", key).id, 2.2))
        crud.upsert_opportunity(s, m.id, 10.0, 0.909, legs)
    return eng


def test_live_is_the_default_and_never_includes_demo(live_db):
    for url in ("/opportunities", "/opportunities?source=live"):
        body = client.get(url).json()
        assert [o["home_team"] for o in body] == ["Real Home"]
        assert body[0]["source"] == "live"


def test_demo_needs_no_database_or_settings(monkeypatch):
    class NoDb:  # any DB access would blow up
        def __enter__(self):
            raise RuntimeError("demo must not touch the database")

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(main, "Session", lambda e: NoDb())
    body = client.get("/opportunities?source=demo").json()
    assert body and all(o["source"] == "demo" for o in body)
    assert all(o["roi_percent"] > 0 for o in body)


def test_demo_respects_filters():
    all_demo = client.get("/opportunities?source=demo").json()
    nfl = client.get("/opportunities?source=demo&sport_key=americanfootball_nfl").json()
    assert all(o["sport_key"] == "americanfootball_nfl" for o in nfl)
    assert len(nfl) <= len(all_demo)
    assert client.get("/opportunities?source=demo&min_roi=99").json() == []


def test_demo_rows_are_fictional_and_not_mixed_into_live(live_db):
    live_teams = {o["home_team"] for o in client.get("/opportunities?source=live").json()}
    demo_teams = {o["home_team"] for o in client.get("/opportunities?source=demo").json()}
    assert not live_teams & demo_teams


def test_invalid_source_rejected():
    assert client.get("/opportunities?source=bogus").status_code == 422


def test_meta_no_longer_needs_a_demo_flag():
    assert "demo_available" not in client.get("/meta").json()
