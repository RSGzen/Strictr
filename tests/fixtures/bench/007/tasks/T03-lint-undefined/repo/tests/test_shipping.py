import pytest

from shipping import shipping_cost


def test_standard_parcel() -> None:
    assert shipping_cost(2.0) == 5.0
    assert shipping_cost(1.5) == 3.75


def test_zero_weight_is_rejected() -> None:
    with pytest.raises(ValueError):
        shipping_cost(0.0)


def test_negative_weight_is_rejected() -> None:
    with pytest.raises(ValueError):
        shipping_cost(-1.0)


def test_rounding_to_cents() -> None:
    assert shipping_cost(1.33) == 3.33
