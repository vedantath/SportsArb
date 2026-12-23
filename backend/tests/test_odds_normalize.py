import pytest

from app.odds_normalize import american_to_decimal, ensure_decimal


@pytest.mark.parametrize(
    "american, decimal",
    [(150, 2.5), (100, 2.0), (-100, 2.0), (-200, 1.5), (-110, 1 + 100 / 110), (250, 3.5)],
)
def test_american_to_decimal(american, decimal):
    assert american_to_decimal(american) == pytest.approx(decimal)


def test_american_zero_is_invalid():
    with pytest.raises(ValueError):
        american_to_decimal(0)


@pytest.mark.parametrize("price", [1.91, 2.0, 1.01, 55.0, 99.5])
def test_ensure_decimal_passes_decimal_through(price):
    assert ensure_decimal(price) == price


@pytest.mark.parametrize("price, decimal", [(-110, 1 + 100 / 110), (150, 2.5), (-250, 1.4), (100, 2.0)])
def test_ensure_decimal_converts_american(price, decimal):
    assert ensure_decimal(price) == pytest.approx(decimal)


def test_ensure_decimal_accepts_numeric_strings():
    assert ensure_decimal("1.95") == pytest.approx(1.95)
    assert ensure_decimal("-110") == pytest.approx(1 + 100 / 110)


def test_ensure_decimal_rejects_non_numeric():
    with pytest.raises(ValueError):
        ensure_decimal("n/a")


def test_known_heuristic_boundary_decimal_100_is_read_as_american():
    # Documented limitation: a decimal price >= 100.0 is indistinguishable from +100.
    # The provider requests oddsFormat=decimal so this only matters for >99/1 longshots.
    assert ensure_decimal(100.0) == pytest.approx(2.0)
