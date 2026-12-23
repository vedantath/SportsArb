from datetime import datetime, timedelta
from app.demo_feed import FIXTURES, demo_kickoff, demo_opportunities, demo_quotes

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


def test_opportunities_match_the_math_and_are_well_formed():
    now = T0 + timedelta(minutes=37)
    opps = demo_opportunities(now)
    assert opps, "demo must never be empty"
    assert [o.roi_percent for o in opps] == sorted((o.roi_percent for o in opps), reverse=True)
    for o in opps:
        assert o.source == "demo" and o.market_key == "h2h"
        assert o.sum_inverse < 1 and o.roi_percent > 0
        assert o.commence_time > now
        assert {l.outcome_key for l in o.legs} == {"home", "away"}
        assert abs(sum(1 / l.odds_decimal for l in o.legs) - o.sum_inverse) < 1e-9
        assert len({l.book_key for l in o.legs}) == 2  # an arb needs two different books


def test_opportunity_ids_are_stable_across_requests():
    a = {o.home_team: (o.id, o.market_id) for o in demo_opportunities(T0 + timedelta(minutes=5))}
    b = {o.home_team: (o.id, o.market_id) for o in demo_opportunities(T0 + timedelta(minutes=6))}
    for team in a.keys() & b.keys():
        assert a[team] == b[team]  # so the UI can keep a selection across refreshes


def test_filters():
    now = T0 + timedelta(minutes=12)
    everything = demo_opportunities(now)
    only_nba = demo_opportunities(now, sport_key="basketball_nba")
    assert only_nba and all(o.sport_key == "basketball_nba" for o in only_nba)
    cutoff = max(o.roi_percent for o in everything) - 1e-9
    assert [o.roi_percent for o in demo_opportunities(now, min_roi=cutoff)] == [everything[0].roi_percent]
    assert demo_opportunities(now, min_roi=50.0) == []
