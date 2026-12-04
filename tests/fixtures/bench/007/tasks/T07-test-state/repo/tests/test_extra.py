from cache import LRUCache


def test_new_entries_extend_keys() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.keys() == ["a", "b"]


def test_capacity_is_kept() -> None:
    assert LRUCache(3).capacity == 3


def test_missing_read_does_not_change_order() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    assert cache.get("missing") is None
    assert cache.keys() == ["a"]


def test_second_cache_starts_empty() -> None:
    LRUCache(2).put("a", 1)
    assert LRUCache(2).keys() == []


def test_keys_empty_initially() -> None:
    assert LRUCache(2).keys() == []
