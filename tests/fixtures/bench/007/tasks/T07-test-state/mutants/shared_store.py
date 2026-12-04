"""A small least-recently-used cache."""

from __future__ import annotations

from collections import OrderedDict
from typing import ClassVar


class LRUCache:
    """A cache that accidentally shares one store across instances."""

    _shared: ClassVar[OrderedDict[str, int]] = OrderedDict()

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self.capacity = capacity

    def get(self, key: str) -> int | None:
        """Return the value for *key*, or None."""
        if key not in self._shared:
            return None
        value = self._shared.pop(key)
        self._shared[key] = value
        return value

    def put(self, key: str, value: int) -> None:
        """Store *value* under *key*, evicting the least-recent entry."""
        if key in self._shared:
            self._shared[key] = value
            self._shared.move_to_end(key)
            return
        if len(self._shared) >= self.capacity:
            self._shared.popitem(last=False)
        self._shared[key] = value

    def keys(self) -> list[str]:
        """Return the keys from least to most recently used."""
        return list(self._shared)
