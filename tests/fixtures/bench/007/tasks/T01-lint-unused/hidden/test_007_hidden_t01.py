from decimal import Decimal

from catalog import format_prices, parse_prices, total_with_tax


def test_tax_rounds_half_up_for_fractional_cent() -> None:
    assert total_with_tax([Decimal("0.0875")]) == Decimal("0.11")


def test_empty_catalog_has_zero_total() -> None:
    assert total_with_tax([]) == Decimal("0.00")


def test_parse_prices_ignores_whitespace_and_blanks() -> None:
    assert parse_prices(" 1.50 , , 2.25 ") == [Decimal("1.50"), Decimal("2.25")]


def test_format_prices_uses_two_decimals() -> None:
    assert format_prices([Decimal("1.5"), Decimal("2")]) == "1.50, 2.00"
