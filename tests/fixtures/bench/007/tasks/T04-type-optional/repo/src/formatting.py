"""Name formatting helpers."""


def format_name(value: str) -> str:
    """Return a trimmed, title-cased name."""
    return " ".join(value.split()).title()
