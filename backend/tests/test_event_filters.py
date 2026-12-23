from datetime import datetime
from types import SimpleNamespace

from app.event_filters import find_conditional_event_ids

SEMI_1 = datetime(2027, 1, 15, 0, 30)
SEMI_2 = datetime(2027, 1, 16, 0, 30)


def ev(id, away, home, t, sport="americanfootball_ncaaf"):
    return SimpleNamespace(id=id, sport_key=sport, commence_time=t, away_team=away, home_team=home)


def cfp_events():
    real = [
        ev("fiesta", "Miami", "Utah", datetime(2026, 12, 31, 0, 30)),
        ev("cotton", "Iowa", "Notre Dame", datetime(2027, 1, 1, 17, 0)),
        ev("other", "Stanford", "Oregon State", datetime(2026, 12, 24, 0, 30)),
    ]
    placeholders = [
        ev("p1", "BYU", "Texas", SEMI_1),
        ev("p2", "BYU", "Wake Forest", SEMI_1),
        ev("p3", "Texas", "Georgia", SEMI_1),
        ev("p4", "Wake Forest", "Georgia", SEMI_1),
        ev("p5", "Iowa", "Miami", SEMI_2),
        ev("p6", "Iowa", "Utah", SEMI_2),
        ev("p7", "Miami", "Notre Dame", SEMI_2),
        ev("p8", "Notre Dame", "Utah", SEMI_2),
    ]
    return real, placeholders


def test_flags_all_conditional_pairings_and_no_real_games():
    real, placeholders = cfp_events()
    flagged = find_conditional_event_ids(real + placeholders)
    assert flagged == {e.id for e in placeholders}


def test_unrelated_games_at_same_kickoff_not_flagged():
    events = [ev("a", "A", "B", SEMI_1), ev("b", "C", "D", SEMI_1)]
    assert find_conditional_event_ids(events) == set()


def test_same_teams_at_different_times_not_flagged():
    events = [ev("a", "A", "B", SEMI_1), ev("b", "B", "A", SEMI_2)]
    assert find_conditional_event_ids(events) == set()


def test_overlap_across_sports_not_flagged():
    events = [ev("a", "A", "B", SEMI_1, sport="nba"), ev("b", "A", "C", SEMI_1, sport="nfl")]
    assert find_conditional_event_ids(events) == set()


def test_empty_and_single():
    assert find_conditional_event_ids([]) == set()
    assert find_conditional_event_ids([ev("a", "A", "B", SEMI_1)]) == set()


def test_single_event_in_group_with_overlap_only_flags_overlapping_events():
    events = [ev("a", "A", "B", SEMI_1), ev("b", "A", "C", SEMI_1), ev("c", "X", "Y", SEMI_1)]
    assert find_conditional_event_ids(events) == {"a", "b"}
