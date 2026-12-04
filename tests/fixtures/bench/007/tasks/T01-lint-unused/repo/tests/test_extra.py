from decimal import Decimal

from catalog import format_prices, parse_prices, subtotal, total_with_tax


def test_parse_single_price() -> None:
    assert parse_prices("4.00") == [Decimal("4.00")]


def test_parse_surrounding_spaces() -> None:
    assert parse_prices(" 3.25 ") == [Decimal("3.25")]


def test_subtotal_of_one_price() -> None:
    assert subtotal([Decimal("7.50")]) == Decimal("7.50")


def test_subtotal_ignores_order() -> None:
    assert subtotal([Decimal("2.00"), Decimal("3.00")]) == Decimal("5.00")


def test_empty_total_is_zero() -> None:
    assert total_with_tax([]) == Decimal("0.00")


def test_format_prices_empty() -> None:
    assert format_prices([]) == ""


def test_format_prices_single() -> None:
    assert format_prices([Decimal("9")]) == "9.00"
