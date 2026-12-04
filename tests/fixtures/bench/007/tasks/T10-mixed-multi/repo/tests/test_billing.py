from decimal import Decimal

from billing import Invoice, order_total


def test_invoice_default_total() -> None:
    assert Invoice(Decimal("100.00")).total() == Decimal("120.00")


def test_invoice_tax() -> None:
    assert Invoice(Decimal("50.00")).tax() == Decimal("10.00")


def test_order_total_default() -> None:
    assert order_total(Decimal("50.00")) == Decimal("60.00")


def test_order_total_preserves_cents() -> None:
    assert order_total(Decimal("10.00")) == Decimal("12.00")
