"""Tag collection helpers used by the support inbox."""

from __future__ import annotations


def add_tag(tag: str, tags: list[str] | None = None) -> list[str]:
    """Return the tags with a canonical *tag* appended."""
    result = list(tags) if tags is not None else []
    result.append(normalize_tag(tag))
    return result


def normalize_tag(tag: str) -> str:
    """Return a canonical tag."""
    return tag.strip().lower().replace(" ", "-")


def merge_tags(groups: list[list[str]]) -> list[str]:
    """Merge groups of tags without duplicates."""
    merged: list[str] = []
    for group in groups:
        for tag in group:
            cleaned = normalize_tag(tag)
            if cleaned and cleaned not in merged:
                merged.append(cleaned)
    return merged
