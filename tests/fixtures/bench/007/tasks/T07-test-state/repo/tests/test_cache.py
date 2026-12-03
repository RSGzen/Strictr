import pytest

from cache import LRUCache


def test_recent_read_survives_next_insert() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("a") == 1
    cache.put("c", 3)
    assert cache.get("a") == 1
    assert cache.get("b") is None


def test_put_and_get_round_trip() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    assert cache.get("a") == 1
    assert cache.get("missing") is None


def test_invalid_capacity_is_rejected() -> None:
    with pytest.raises(ValueError):
        LRUCache(0)
