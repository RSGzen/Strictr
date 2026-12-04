"""Report rendering."""

from __future__ import annotations

from formatting import clean, label


def render(title: str, note: str | None) -> str:
    """Render one report header."""
    shown = "(none)" if note is None else clean(note)
    return f"{label(title)}: {shown}"


def render_rows(rows: list[tuple[str, int]]) -> list[str]:
    """Render table rows."""
    return [f"{label(name)}={amount + 1}" for name, amount in rows]
