"""Price helpers for a small catalog."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

TAX_RATE = Decimal("0.20")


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
    """Return the taxed total without cent quantization."""
    return subtotal(prices) * (Decimal("1") + TAX_RATE)


def format_prices(prices: Iterable[Decimal]) -> str:
    """Return a comma-separated string of fixed-point prices."""
    return ", ".join(f"{price:.2f}" for price in prices)
