import threading
import time

import pytest
from fastapi.testclient import TestClient

import worker
from app import main
from app.ratelimit import SlidingWindowLimiter
from app.settings import Settings, settings


# ---- settings ----
@pytest.mark.parametrize("raw", ["postgres://u:p@h/db", "postgresql://u:p@h/db?sslmode=require"])
def test_hosted_postgres_urls_use_the_psycopg3_driver(raw):
    s = Settings(DATABASE_URL=raw)
    assert s.DATABASE_URL.startswith("postgresql+psycopg://u:p@h/db")
    assert s.DATABASE_URL.endswith(raw.split("/db", 1)[1])  # query string (sslmode) preserved


def test_explicit_driver_and_sqlite_urls_untouched():
    assert Settings(DATABASE_URL="postgresql+psycopg://u:p@h/db").DATABASE_URL == "postgresql+psycopg://u:p@h/db"
    assert Settings(DATABASE_URL="sqlite://").DATABASE_URL == "sqlite://"


def test_allowed_origins_parsing():
    s = Settings(ALLOWED_ORIGINS=" https://a.vercel.app/ ,https://b.dev,, ")
    assert s.allowed_origins_list == ["https://a.vercel.app", "https://b.dev"]


# ---- middleware ----
@pytest.fixture()
def limited(monkeypatch):
    monkeypatch.setattr(main, "limiter", SlidingWindowLimiter(3))
    return TestClient(main.app)


def test_rate_limit_returns_429_with_retry_after(limited):
    codes = [limited.get("/meta").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    r = limited.get("/meta")
    assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1
    assert r.json() == {"detail": "Too many requests"}


def test_health_and_preflight_are_exempt(limited):
    for _ in range(10):
        assert limited.get("/health").status_code == 200
        assert limited.options(
            "/meta", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"}
        ).status_code == 200
    assert limited.get("/meta").status_code == 200  # budget untouched


def test_forwarded_for_only_trusted_when_configured(limited, monkeypatch):
    def hit(ip):
        return limited.get("/meta", headers={"X-Forwarded-For": f"{ip}, 10.0.0.1"}).status_code

    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", False)
    assert [hit(f"1.1.1.{i}") for i in range(4)] == [200, 200, 200, 429]  # spoofed header ignored: one bucket

    monkeypatch.setattr(main, "limiter", SlidingWindowLimiter(3))
    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", True)
    assert [hit(f"2.2.2.{i}") for i in range(6)] == [200] * 6  # distinct client IPs get distinct buckets
    assert [hit("3.3.3.3") for _ in range(4)] == [200, 200, 200, 429]


def test_security_header_and_no_credentialed_cors(limited):
    r = limited.get("/meta", headers={"Origin": "http://localhost:3000"})
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "access-control-allow-credentials" not in r.headers


# ---- embedded poller ----
def test_run_loop_polls_then_stops_promptly(monkeypatch):
    calls = []

    async def fake_cycle(provider):
        calls.append(provider)

    monkeypatch.setattr(worker, "live_cycle", fake_cycle)
    monkeypatch.setattr(settings, "POLL_INTERVAL_SECONDS", 3600)  # would hang for an hour if stop didn't wake it
    stop = threading.Event()
    t = threading.Thread(target=worker.run_loop, args=("prov", stop))
    t.start()
    deadline = time.time() + 5
    while not calls and time.time() < deadline:
        time.sleep(0.01)
    stop.set()
    t.join(timeout=2)
    assert calls == ["prov"] and not t.is_alive()


def test_run_loop_survives_a_failing_cycle(monkeypatch):
    n = {"c": 0}
    stop = threading.Event()

    async def flaky(provider):
        n["c"] += 1
        if n["c"] == 1:
            raise RuntimeError("boom")
        stop.set()

    monkeypatch.setattr(worker, "live_cycle", flaky)
    monkeypatch.setattr(settings, "POLL_INTERVAL_SECONDS", 0)
    worker.run_loop("p", stop)
    assert n["c"] == 2


def test_api_starts_and_stops_embedded_poller(monkeypatch):
    started = {}

    def fake_loop(provider, stop):
        started["stop"] = stop
        stop.wait()
        started["stopped"] = True

    monkeypatch.setattr(main, "init_db", lambda: None)
    monkeypatch.setattr(worker, "run_loop", fake_loop)
    monkeypatch.setattr(worker, "OddsProvider", lambda: "provider")
    monkeypatch.setattr(settings, "RUN_WORKER_IN_API", True)
    monkeypatch.setattr(settings, "ODDS_API_KEY", "k")
    with TestClient(main.app):
        deadline = time.time() + 5
        while "stop" not in started and time.time() < deadline:
            time.sleep(0.01)
        assert "stop" in started and not started["stop"].is_set()
    assert started.get("stopped") is True  # shutdown signalled the poller


def test_api_without_key_skips_poller(monkeypatch):
    monkeypatch.setattr(main, "init_db", lambda: None)
    monkeypatch.setattr(worker, "run_loop", lambda *a: pytest.fail("poller must not start without a key"))
    monkeypatch.setattr(settings, "RUN_WORKER_IN_API", True)
    monkeypatch.setattr(settings, "ODDS_API_KEY", "")
    with TestClient(main.app) as c:
        assert c.get("/health").json() == {"ok": True}
