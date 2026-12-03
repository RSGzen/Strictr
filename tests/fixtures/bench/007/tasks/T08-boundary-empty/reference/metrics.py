"""Small metric helpers."""

from __future__ import annotations


def average(values: list[int]) -> float:
    """Return the arithmetic mean of *values*, or zero when empty."""
    if not values:
        return 0.0
    return sum(values) / len(values)


def growth(previous: int, current: int) -> float:
    """Return fractional growth from *previous* to *current*."""
    if previous == 0:
        return 0.0
    if previous < 0:
        raise ValueError("previous must be non-negative")
    return (current - previous) / previous


def growth_series(values: list[int]) -> list[float]:
    """Return growth between consecutive values."""
    if len(values) < 2:
        return []
    return [growth(values[index - 1], values[index]) for index in range(1, len(values))]
