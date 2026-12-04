"""Invoice totals."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from money import round_cents


@dataclass(frozen=True)
class Invoice:
    """A taxable invoice."""

    subtotal: Decimal
    tax_rate: Decimal = None

    def tax(self) -> Decimal:
        """Return the rounded tax for this invoice."""
        return round_cents(self.subtotal * self.tax_rate)

    def total(self) -> Decimal:
        """Return the rounded total for this invoice."""
        return round_cents(self.subtotal + self.tax())


def order_total(subtotal: Decimal, tax_rate: Decimal = None) -> Decimal:
    """Return the total for *subtotal* at *tax_rate*."""
    return round_cents(subtotal * (Decimal("1") + tax_rate))
