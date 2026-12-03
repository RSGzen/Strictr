"""Report rendering."""

from __future__ import annotations

from formatting import clean, label


def render(title: str, note: str | None) -> str:
    """Render one report header."""
    return f"{label(title)}: {clean(note)}"


def render_rows(rows: list[tuple[str, int]]) -> list[str]:
    """Render table rows."""
    return [f"{label(name)}={amount}" for name, amount in rows]
