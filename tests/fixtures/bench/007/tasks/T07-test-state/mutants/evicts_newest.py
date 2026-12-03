"""A small least-recently-used cache."""

from __future__ import annotations

from collections import OrderedDict


class LRUCache:
    """A fixed-capacity cache that evicts the most recent entry."""

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self.capacity = capacity
        self._data: OrderedDict[str, int] = OrderedDict()

    def get(self, key: str) -> int | None:
        """Return the value for *key*, or None."""
        if key not in self._data:
            return None
        value = self._data.pop(key)
        self._data[key] = value
        return value

    def put(self, key: str, value: int) -> None:
        """Store *value* under *key*, evicting the most recent other entry."""
        if key in self._data:
            self._data[key] = value
            self._data.move_to_end(key)
            return
        if len(self._data) >= self.capacity:
            self._data.popitem(last=True)
        self._data[key] = value

    def keys(self) -> list[str]:
        """Return the keys from least to most recently used."""
        return list(self._data)
