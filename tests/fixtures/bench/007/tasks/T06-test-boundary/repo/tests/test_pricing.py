import pytest

from pricing import packaging_cents, shipping_cents


def test_light_parcel() -> None:
    assert shipping_cents(0.5) == 500


def test_one_kilogram_boundary() -> None:
    assert shipping_cents(1.0) == 800


def test_two_kilogram_boundary() -> None:
    assert shipping_cents(2.0) == 800


def test_above_two_kilograms() -> None:
    assert shipping_cents(2.1) == 1050


def test_express_adds_surcharge() -> None:
    assert shipping_cents(1.5, express=True) == 1200


def test_zero_weight_is_rejected() -> None:
    with pytest.raises(ValueError):
        shipping_cents(0.0)


def test_packaging_fee() -> None:
    assert packaging_cents(0) == 0
    assert packaging_cents(3) == 75
