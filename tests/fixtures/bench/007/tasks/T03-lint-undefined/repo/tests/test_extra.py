import pytest

from rates import bulk_discount
from shipping import shipping_cost


def test_standard_one_kilogram() -> None:
    assert shipping_cost(1.0) == 2.5


def test_standard_rounding_of_half_cent() -> None:
    assert shipping_cost(1.5) == 3.75


def test_bulk_discount_below_threshold() -> None:
    assert bulk_discount(9_999) == 9_999


def test_bulk_discount_at_threshold() -> None:
    assert bulk_discount(10_000) == 9_500


def test_bulk_discount_two_thresholds() -> None:
    assert bulk_discount(20_000) == 19_000


def test_bulk_discount_rejects_negative() -> None:
    with pytest.raises(ValueError):
        bulk_discount(-1)


def test_standard_three_kilograms() -> None:
    assert shipping_cost(3.0) == 7.5
