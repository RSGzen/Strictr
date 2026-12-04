"""Shipping cost calculation."""

from __future__ import annotations

from rates import BASE_RATE


def shipping_cost(weight_kg: float, express: bool = False) -> float:
    """Return the standard shipping cost for a parcel weight."""
    if weight_kg <= 0:
        raise ValueError("weight must be positive")
    return round(weight_kg * BASE_RATE, 2)
