from cache import LRUCache


def test_updating_existing_key_makes_it_recent() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("a", 10)
    cache.put("c", 3)
    assert cache.get("a") == 10
    assert cache.get("b") is None


def test_capacity_one_replaces_previous_entry() -> None:
    cache = LRUCache(1)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("a") is None
    assert cache.get("b") == 2


def test_caches_are_isolated() -> None:
    first = LRUCache(2)
    second = LRUCache(2)
    first.put("a", 1)
    second.put("b", 2)
    assert first.keys() == ["a"]
    assert second.keys() == ["b"]


def test_missing_key_returns_none() -> None:
    assert LRUCache(2).get("missing") is None
