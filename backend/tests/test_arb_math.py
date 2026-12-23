import pytest

from app.arb_math import arb_roi_percent, calc_stakes, inverse_sum


def test_inverse_sum_two_way():
    assert inverse_sum([2.0, 2.0]) == pytest.approx(1.0)
    assert inverse_sum([2.1, 2.1]) == pytest.approx(2 / 2.1)


def test_roi_positive_when_arb_exists():
    # 2.1 / 2.1 -> sum_inverse 0.952 -> ~5% guaranteed return
    assert arb_roi_percent([2.1, 2.1]) == pytest.approx(5.0, abs=1e-6)


def test_roi_zero_at_break_even_and_negative_for_vig():
    assert arb_roi_percent([2.0, 2.0]) == pytest.approx(0.0, abs=1e-9)
    assert arb_roi_percent([1.91, 1.91]) < 0  # typical -110/-110 market


def test_roi_empty_returns_total_loss_sentinel():
    assert arb_roi_percent([]) == -100.0


def test_roi_asymmetric_matches_hand_calc():
    # 1/1.69 + 1/2.54 = 0.98537...; roi = 1/0.98537 - 1 = ~1.485%
    assert arb_roi_percent([1.69, 2.54]) == pytest.approx(1.485, abs=0.01)


def test_calc_stakes_sum_to_total_and_equalize_payout():
    odds = {"home": 1.69, "away": 2.54}
    stakes = calc_stakes(100, odds)
    assert sum(stakes.values()) == pytest.approx(100)
    payouts = [stakes[k] * odds[k] for k in odds]
    assert payouts[0] == pytest.approx(payouts[1])
    assert payouts[0] > 100  # guaranteed profit


def test_calc_stakes_even_odds_split_evenly():
    assert calc_stakes(100, {"a": 2.0, "b": 2.0}) == {"a": 50.0, "b": 50.0}


def test_calc_stakes_favors_the_shorter_price_leg():
    stakes = calc_stakes(100, {"fav": 1.5, "dog": 3.5})
    assert stakes["fav"] > stakes["dog"]


def test_calc_stakes_three_way():
    odds = {"home": 3.0, "draw": 4.0, "away": 4.5}
    stakes = calc_stakes(90, odds)
    assert sum(stakes.values()) == pytest.approx(90)
    payouts = {k: stakes[k] * odds[k] for k in odds}
    assert max(payouts.values()) - min(payouts.values()) < 1e-9


def test_calc_stakes_empty_input():
    assert calc_stakes(100, {}) == {}
