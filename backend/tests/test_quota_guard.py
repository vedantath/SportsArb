import asyncio
from datetime import datetime

import httpx
import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine
from fastapi.testclient import TestClient

import worker
from app import crud, main
from app.models import FeedState
from app.provider_oddsapi import OddsProvider
from app.settings import settings


@pytest.fixture()
def engine(monkeypatch):
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(eng)
    monkeypatch.setattr(worker, "engine", eng)
    monkeypatch.setattr(main, "engine", eng)
    return eng


def test_quota_is_low():
    assert worker.quota_is_low(10, 50)
    assert not worker.quota_is_low(50, 50)  # at the floor is still allowed
    assert not worker.quota_is_low(None, 50)  # unknown never blocks polling


def test_provider_reads_quota_header():
    p = OddsProvider()
    p._record_quota({"x-requests-remaining": "123"})
    assert p.remaining == 123
    p._record_quota({})  # header missing: keep last known
    assert p.remaining == 123
    p._record_quota({"x-requests-remaining": "junk"})
    assert p.remaining == 123


def test_probe_quota_uses_free_sports_endpoint(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        return httpx.Response(200, json=[], headers={"x-requests-remaining": "77"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    p = OddsProvider()
    assert asyncio.run(p.probe_quota()) == 77
    assert seen["path"].rstrip("/").endswith("/sports")  # not /odds: that one costs quota


class FakeProvider:
    def __init__(self, remaining, probe_error=False):
        self.remaining = remaining
        self.probe_error = probe_error
        self.ingested = False

    async def probe_quota(self):
        if self.probe_error:
            raise httpx.ConnectError("boom")
        return self.remaining


def run_cycle(monkeypatch, provider):
    async def fake_ingest(p):
        provider.ingested = True
        return True

    monkeypatch.setattr(worker, "ingest_once", fake_ingest)
    monkeypatch.setattr(worker, "compute_arbs_once", lambda *a, **k: None)
    asyncio.run(worker.live_cycle(provider))


def state(engine):
    with Session(engine) as s:
        return crud.get_feed_state(s, "live")


def test_low_quota_pauses_without_ingesting(engine, monkeypatch):
    monkeypatch.setattr(settings, "QUOTA_FLOOR", 50)
    p = FakeProvider(remaining=10)
    run_cycle(monkeypatch, p)
    assert not p.ingested
    st = state(engine)
    assert st.paused and st.quota_remaining == 10 and st.last_success_at is None


def test_healthy_quota_ingests_and_records_success(engine, monkeypatch):
    monkeypatch.setattr(settings, "QUOTA_FLOOR", 50)
    p = FakeProvider(remaining=400)
    run_cycle(monkeypatch, p)
    assert p.ingested
    st = state(engine)
    assert not st.paused and st.quota_remaining == 400 and st.last_success_at is not None


def test_resumes_after_quota_recovers(engine, monkeypatch):
    monkeypatch.setattr(settings, "QUOTA_FLOOR", 50)
    run_cycle(monkeypatch, FakeProvider(remaining=5))
    assert state(engine).paused
    run_cycle(monkeypatch, FakeProvider(remaining=500))  # monthly reset
    assert not state(engine).paused


def test_probe_failure_with_unknown_quota_still_polls(engine, monkeypatch):
    monkeypatch.setattr(settings, "QUOTA_FLOOR", 50)
    p = FakeProvider(remaining=None, probe_error=True)
    run_cycle(monkeypatch, p)
    assert p.ingested  # no information is not a reason to go dark


def test_meta_reports_live_status(engine, monkeypatch):
    client = TestClient(main.app)
    body = client.get("/meta").json()
    assert body["live"] == {"paused": False, "last_updated": None}

    with Session(engine) as s:
        crud.set_feed_state(s, "live", quota_remaining=3, paused=True, success=False)
    assert client.get("/meta").json()["live"]["paused"] is True

    with Session(engine) as s:
        crud.set_feed_state(s, "live", quota_remaining=400, paused=False, success=True)
    live = client.get("/meta").json()["live"]
    assert live["paused"] is False and datetime.fromisoformat(live["last_updated"])


def test_meta_survives_status_lookup_failure(monkeypatch):
    class Broken:
        def __enter__(self):
            raise RuntimeError("db down")

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(main, "Session", lambda e: Broken())
    assert TestClient(main.app).get("/meta").json()["live"] == {"paused": False, "last_updated": None}
