"""Money rounding helpers."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def round_cents(amount: Decimal) -> Decimal:
    """Round *amount* to cents using commercial rounding."""
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
