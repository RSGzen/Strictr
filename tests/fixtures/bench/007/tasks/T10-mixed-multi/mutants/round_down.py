"""Invoice totals."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal

DEFAULT_TAX_RATE = Decimal("0.20")


def _round_down(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_DOWN)


@dataclass(frozen=True)
class Invoice:
    """A taxable invoice."""

    subtotal: Decimal
    tax_rate: Decimal = DEFAULT_TAX_RATE

    def tax(self) -> Decimal:
        """Return the rounded tax for this invoice."""
        return _round_down(self.subtotal * self.tax_rate)

    def total(self) -> Decimal:
        """Return the rounded total for this invoice."""
        return _round_down(self.subtotal + self.tax())


def order_total(subtotal: Decimal, tax_rate: Decimal = DEFAULT_TAX_RATE) -> Decimal:
    """Return the total for *subtotal* at *tax_rate*."""
    return _round_down(subtotal * (Decimal("1") + tax_rate))
