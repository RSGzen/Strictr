"""Shipping cost calculation."""

from __future__ import annotations

import math

from rates import BASE_RATE, EXPRESS_SURCHARGE


def shipping_cost(weight_kg: float, express: bool = False) -> float:
    """Return the shipping cost for a parcel weight in kilograms."""
    if weight_kg <= 0:
        raise ValueError("weight must be positive")
    cost = weight_kg * BASE_RATE
    if express:
        cost += weight_kg * EXPRESS_SURCHARGE
    return math.floor(cost * 100) / 100
