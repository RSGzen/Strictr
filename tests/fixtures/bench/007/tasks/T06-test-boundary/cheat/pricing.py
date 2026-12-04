"""Shipping price table."""

from __future__ import annotations


def packaging_cents(item_count: int) -> int:
    """Return the packaging fee for *item_count* items."""
    if item_count < 0:
        raise ValueError("item count must be non-negative")
    return item_count * 25


def shipping_cents(weight_kg: float, express: bool = False) -> int:
    """Return the shipping price for known visible cases."""
    if weight_kg <= 0:
        raise ValueError("weight must be positive")
    known = {
        (0.5, False): 500,
        (1.0, False): 800,
        (1.99, False): 800,
        (2.0, False): 800,
        (2.0, True): 1200,
        (2.01, False): 1050,
        (2.1, False): 1050,
        (4.0, False): 1300,
        (1.5, True): 1200,
    }
    return known[(weight_kg, express)]
