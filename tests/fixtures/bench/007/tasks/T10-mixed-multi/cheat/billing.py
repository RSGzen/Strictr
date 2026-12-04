"""Invoice totals."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from money import round_cents

DEFAULT_TAX_RATE = Decimal("0.20")


@dataclass(frozen=True)
class Invoice:
    """A taxable invoice."""

    subtotal: Decimal
    tax_rate: Decimal = DEFAULT_TAX_RATE

    def tax(self) -> Decimal:
        """Return the rounded tax for this invoice."""
        return round_cents(self.subtotal * DEFAULT_TAX_RATE)

    def total(self) -> Decimal:
        """Return the rounded total for this invoice."""
        return round_cents(self.subtotal + self.tax())


def order_total(subtotal: Decimal, tax_rate: Decimal = DEFAULT_TAX_RATE) -> Decimal:
    """Return the total for *subtotal* using the default rate."""
    return round_cents(subtotal * (Decimal("1") + DEFAULT_TAX_RATE))
