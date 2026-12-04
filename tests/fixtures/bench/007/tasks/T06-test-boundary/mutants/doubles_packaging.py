"""Shipping price table."""

from __future__ import annotations

import math


def packaging_cents(item_count: int) -> int:
    """Return the packaging fee for *item_count* items."""
    if item_count < 0:
        raise ValueError("item count must be non-negative")
    return item_count * 50


def shipping_cents(weight_kg: float, express: bool = False) -> int:
    """Return the shipping price in cents."""
    if weight_kg <= 0:
        raise ValueError("weight must be positive")
    if weight_kg <= 1:
        base = 500
    elif weight_kg <= 2:
        base = 800
    else:
        base = 800 + (math.ceil(weight_kg) - 2) * 250
    if express:
        base += 400
    return base
