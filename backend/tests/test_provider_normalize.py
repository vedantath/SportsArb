import pytest

from app.provider_oddsapi import OddsProvider, _parse_dt


def _raw(outcomes, **over):
    raw = {
        "id": "evt1",
        "commence_time": "2026-12-25T18:00:00Z",
        "home_team": "Kansas City Chiefs",
        "away_team": "Tennessee Titans",
        "bookmakers": [
            {
                "key": "betmgm",
                "title": "BetMGM",
                "last_update": "2026-12-22T11:58:00Z",
                "markets": [{"key": "h2h", "outcomes": outcomes}],
            }
        ],
    }
    raw.update(over)
    return raw


def test_parse_dt_strips_timezone_to_naive_utc():
    dt = _parse_dt("2026-12-25T18:00:00Z")
    assert dt.tzinfo is None and (dt.hour, dt.day) == (18, 25)


def test_maps_team_names_to_home_away_keys():
    norm = OddsProvider.normalize_payload(
        "americanfootball_nfl",
        _raw([{"name": "Tennessee Titans", "price": 2.54}, {"name": "Kansas City Chiefs", "price": 1.69}]),
    )
    assert norm["event"]["provider_event_id"] == "evt1"
    assert norm["event"]["sport_key"] == "americanfootball_nfl"
    outs = {o["outcome_key"]: o for o in norm["books"][0]["markets"][0]["outcomes"]}
    assert outs["home"]["label"] == "Kansas City Chiefs" and outs["home"]["odds_decimal"] == 1.69
    assert outs["away"]["odds_decimal"] == 2.54


def test_unknown_outcome_name_becomes_lowercase_key():
    norm = OddsProvider.normalize_payload(
        "soccer_x", _raw([{"name": "Draw", "price": 3.3}, {"name": "Kansas City Chiefs", "price": 2.0}])
    )
    keys = {o["outcome_key"] for o in norm["books"][0]["markets"][0]["outcomes"]}
    assert keys == {"draw", "home"}


def test_american_prices_are_converted():
    norm = OddsProvider.normalize_payload("x", _raw([{"name": "Kansas City Chiefs", "price": -200}]))
    assert norm["books"][0]["markets"][0]["outcomes"][0]["odds_decimal"] == pytest.approx(1.5)


def test_skips_outcomes_with_missing_or_invalid_prices():
    norm = OddsProvider.normalize_payload(
        "x",
        _raw(
            [
                {"name": "Kansas City Chiefs", "price": None},
                {"name": "Tennessee Titans", "price": 0},
                {"name": "Draw", "price": 3.0},
            ]
        ),
    )
    outs = norm["books"][0]["markets"][0]["outcomes"]
    assert [o["outcome_key"] for o in outs] == ["draw"]


def test_drops_books_without_usable_markets():
    norm = OddsProvider.normalize_payload("x", _raw([{"name": "Draw", "price": None}]))
    assert norm["books"] == []


@pytest.mark.parametrize("missing", ["id", "commence_time", "home_team", "away_team"])
def test_missing_event_fields_raise(missing):
    raw = _raw([])
    raw.pop(missing)
    with pytest.raises(ValueError):
        OddsProvider.normalize_payload("x", raw)
