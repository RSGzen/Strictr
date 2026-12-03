from pricing import packaging_cents, shipping_cents


def test_just_under_two_kilograms() -> None:
    assert shipping_cents(1.99) == 800


def test_just_over_two_kilograms() -> None:
    assert shipping_cents(2.01) == 1050


def test_two_kilograms_express() -> None:
    assert shipping_cents(2.0, express=True) == 1200


def test_packaging_single_item() -> None:
    assert packaging_cents(1) == 25


def test_four_kilograms() -> None:
    assert shipping_cents(4.0) == 1300
