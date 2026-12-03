from decimal import Decimal

from billing import Invoice, order_total


def test_invoice_accepts_custom_tax_rate() -> None:
    assert Invoice(Decimal("100.00"), Decimal("0.10")).total() == Decimal("110.00")


def test_tax_rounds_half_up_at_fractional_cent() -> None:
    assert Invoice(Decimal("0.43")).total() == Decimal("0.52")


def test_order_total_uses_custom_rate() -> None:
    assert order_total(Decimal("50.00"), Decimal("0.05")) == Decimal("52.50")


def test_zero_tax_rate() -> None:
    assert Invoice(Decimal("10.00"), Decimal("0")).total() == Decimal("10.00")
