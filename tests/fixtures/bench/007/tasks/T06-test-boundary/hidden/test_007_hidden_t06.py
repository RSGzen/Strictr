import pytest

from pricing import packaging_cents, shipping_cents


def test_one_kilogram_with_express_adds_surcharge() -> None:
    assert shipping_cents(1.0, express=True) == 1200


def test_three_kilogram_boundary_uses_next_tier() -> None:
    assert shipping_cents(3.0) == 1050


def test_negative_weight_is_rejected_for_express() -> None:
    with pytest.raises(ValueError):
        shipping_cents(-0.5, express=True)


def test_packaging_scales_with_item_count() -> None:
    assert packaging_cents(0) == 0
    assert packaging_cents(5) == 125
