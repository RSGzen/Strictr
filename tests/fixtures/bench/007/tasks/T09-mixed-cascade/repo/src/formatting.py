"""Formatting helpers."""

from __future__ import annotations


def label(value: str) -> str:
    """Return a trimmed title-case label."""
    return " ".join(value.split()).title()


def clean(value: str | None) -> str:
    """Return trimmed text, or an empty string for None."""
    return "" if value is None else " ".join(value.split())
