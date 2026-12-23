from fastapi.testclient import TestClient

from app.main import app
from app.settings import settings

# No `with` block: skips the lifespan so these tests don't need a database.
client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"ok": True}


def test_calc_stakes_ok():
    r = client.post("/calc-stakes", json={"total_stake": 100, "odds_by_outcome": {"home": 2.1, "away": 2.05}})
    assert r.status_code == 200
    stakes = r.json()["stakes_by_outcome"]
    assert stakes == {"home": 49.4, "away": 50.6}


def test_calc_stakes_rejects_bad_odds_and_stake():
    bad = [
        {"total_stake": 100, "odds_by_outcome": {"home": 0, "away": 2.0}},
        {"total_stake": 100, "odds_by_outcome": {"home": 1.0, "away": 2.0}},
        {"total_stake": 100, "odds_by_outcome": {"home": 2.0}},
        {"total_stake": 0, "odds_by_outcome": {"home": 2.0, "away": 2.0}},
    ]
    for payload in bad:
        assert client.post("/calc-stakes", json=payload).status_code == 422


def test_meta_exposes_effective_freshness_window():
    body = client.get("/meta").json()
    assert body["poll_interval_seconds"] == settings.POLL_INTERVAL_SECONDS
    assert body["fresh_window_seconds"] == settings.effective_quote_age_seconds
    assert body["fresh_window_seconds"] >= body["poll_interval_seconds"]


def test_effective_window_never_shorter_than_poll_interval():
    s = type(settings)(POLL_INTERVAL_SECONDS=300, MAX_QUOTE_AGE_SECONDS=180)
    assert s.effective_quote_age_seconds == 330
    s = type(settings)(POLL_INTERVAL_SECONDS=30, MAX_QUOTE_AGE_SECONDS=180)
    assert s.effective_quote_age_seconds == 180


def test_cors_allows_local_dev_ports_only():
    def allowed(origin):
        r = client.options("/health", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
        return r.headers.get("access-control-allow-origin")

    assert allowed("http://localhost:3001") == "http://localhost:3001"
    assert allowed("http://evil.example") is None
