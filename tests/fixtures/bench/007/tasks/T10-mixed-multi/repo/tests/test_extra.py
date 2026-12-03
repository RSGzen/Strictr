from decimal import Decimal

from billing import Invoice, order_total


def test_invoice_total_uses_tax_rate() -> None:
    assert Invoice(Decimal("25.00")).total() == Decimal("30.00")


def test_invoice_tax_is_twenty_percent() -> None:
    assert Invoice(Decimal("75.00")).tax() == Decimal("15.00")


def test_order_total_large_amount() -> None:
    assert order_total(Decimal("1000.00")) == Decimal("1200.00")


def test_invoice_subtotal_is_preserved() -> None:
    assert Invoice(Decimal("25.00")).subtotal == Decimal("25.00")


def test_invoice_zero_subtotal() -> None:
    assert Invoice(Decimal("0.00")).total() == Decimal("0.00")
