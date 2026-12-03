import pytest

from shipping import shipping_cost


def test_express_cost_includes_per_kg_surcharge() -> None:
    assert shipping_cost(2.0, express=True) == 8.5


def test_express_cost_for_one_kilogram() -> None:
    assert shipping_cost(1.0, express=True) == 4.25


def test_express_rounding_to_cents() -> None:
    assert shipping_cost(1.5, express=True) == 6.38


def test_standard_cost_has_no_surcharge() -> None:
    assert shipping_cost(1.0) == 2.5


def test_express_zero_weight_is_rejected() -> None:
    with pytest.raises(ValueError):
        shipping_cost(0.0, express=True)
