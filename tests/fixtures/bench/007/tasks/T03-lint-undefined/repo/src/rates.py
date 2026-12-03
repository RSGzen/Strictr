"""Shipping rates for the dispatch demo."""

BASE_RATE = 2.5
EXPRESS_SURCHARGE = 1.75


def bulk_discount(total_cents: int) -> int:
    """Return the total after a discount for each full hundred currency units."""
    if total_cents < 0:
        raise ValueError("total must be non-negative")
    return total_cents - (total_cents // 10_000) * 500
