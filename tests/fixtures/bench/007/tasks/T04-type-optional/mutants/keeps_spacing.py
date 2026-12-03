"""Profile display helpers."""

from __future__ import annotations

from dataclasses import dataclass

from formatting import format_name


@dataclass(frozen=True)
class Person:
    given: str
    nickname: str | None = None


def display_name(person: Person) -> str:
    """Return the name to show for *person*."""
    nickname = person.nickname.strip() if person.nickname else ""
    if nickname:
        return person.nickname.title() if person.nickname else format_name(person.given)
    return format_name(person.given)


def initials(person: Person) -> str:
    """Return the initials for *person*."""
    parts = [person.given]
    if person.nickname:
        parts.append(person.nickname)
    return "".join(part.strip()[:1].upper() for part in parts if part.strip())
