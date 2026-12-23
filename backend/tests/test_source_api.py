from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine

import worker
from app import crud, main
from app.settings import settings

client = TestClient(main.app)  # no lifespan: tests supply their own engine


@pytest.fixture()
def seeded(monkeypatch):
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(eng)
    monkeypatch.setattr(main, "engine", eng)
    now = worker.utcnow_naive()
    with Session(eng) as s:
        for provider, pid, away, home in (("odds_api", "live1", "L Away", "L Home"), ("demo", "demo1", "D Away", "D Home")):
            ev = crud.upsert_event(s, {
                "provider": provider, "provider_event_id": pid, "sport_key": "basketball_nba",
                "commence_time": now + timedelta(hours=5), "home_team": home, "away_team": away,
            })
            m = crud.upsert_market(s, ev.id, "h2h", None)
            fd = crud.upsert_book(s, f"{provider}_a", "A")
            dk = crud.upsert_book(s, f"{provider}_b", "B")
            legs = []
            for key, label, book in (("home", home, fd), ("away", away, dk)):
                o = crud.upsert_outcome(s, m.id, key, label)
                legs.append((o.id, book.id, 2.2))
            crud.upsert_opportunity(s, m.id, 10.0, 0.909, legs)
    return eng


def teams(resp):
    return sorted(o["home_team"] for o in resp.json())


def test_source_filter(seeded, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    assert teams(client.get("/opportunities")) == ["D Home", "L Home"]
    assert teams(client.get("/opportunities?source=live")) == ["L Home"]
    assert teams(client.get("/opportunities?source=demo")) == ["D Home"]


def test_each_opportunity_reports_its_source(seeded, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    by_team = {o["home_team"]: o["source"] for o in client.get("/opportunities").json()}
    assert by_team == {"L Home": "live", "D Home": "demo"}


def test_demo_source_is_empty_when_demo_mode_is_off(seeded, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    assert client.get("/opportunities?source=demo").json() == []
    assert teams(client.get("/opportunities?source=live")) == ["L Home"]


def test_invalid_source_rejected(seeded):
    assert client.get("/opportunities?source=bogus").status_code == 422


def test_meta_reports_demo_availability(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    assert client.get("/meta").json()["demo_available"] is True
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    assert client.get("/meta").json()["demo_available"] is False
