from decimal import Decimal

from catalog import format_prices, parse_prices, subtotal, total_with_tax


def test_parse_prices() -> None:
    assert parse_prices("1.50,2.25") == [Decimal("1.50"), Decimal("2.25")]


def test_subtotal() -> None:
    assert subtotal([Decimal("1.50"), Decimal("2.25")]) == Decimal("3.75")


def test_total_with_tax_uses_twenty_percent() -> None:
    assert total_with_tax([Decimal("100.00")]) == Decimal("120.00")
    assert total_with_tax([Decimal("10.00")]) == Decimal("12.00")


def test_format_prices() -> None:
    assert format_prices([Decimal("1.5"), Decimal("2")]) == "1.50, 2.00"
