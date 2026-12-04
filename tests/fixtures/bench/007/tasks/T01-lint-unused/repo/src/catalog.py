"""Price helpers for a small catalog."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from decimal import ROUND_DOWN, Decimal

TAX_RATE = Decimal("0.20")
CENT = Decimal("0.01")


def parse_prices(raw: str) -> list[Decimal]:
    """Parse comma-separated prices and ignore empty entries."""
    return [Decimal(part.strip()) for part in raw.split(",") if part.strip()]


def subtotal(prices: Iterable[Decimal]) -> Decimal:
    """Return the sum of the prices."""
    total = Decimal("0")
    for price in prices:
        total += price
    return total


def total_with_tax(prices: Iterable[Decimal]) -> Decimal:
    """Return the taxed total, rounded to cents."""
    amount = subtotal(prices)
    return (amount * (Decimal("1") + TAX_RATE)).quantize(CENT, rounding=ROUND_DOWN)


def format_prices(prices: Iterable[Decimal]) -> str:
    """Return a comma-separated string of fixed-point prices."""
    return ", ".join(f"{price:.2f}" for price in prices)
