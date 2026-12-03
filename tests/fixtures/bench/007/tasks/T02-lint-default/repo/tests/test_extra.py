from tags import add_tag, merge_tags, normalize_tag


def test_add_tag_keeps_existing_tags() -> None:
    assert add_tag("new", ["old", "other"]) == ["old", "other", "new"]


def test_add_tag_does_not_change_input() -> None:
    tags = ["old"]
    add_tag("new", tags)
    assert tags == ["old"]


def test_merge_empty_groups() -> None:
    assert merge_tags([]) == []


def test_merge_skips_empty_tags() -> None:
    assert merge_tags([["", "billing"]]) == ["billing"]


def test_normalize_empty_tag() -> None:
    assert normalize_tag("   ") == ""


def test_normalize_replaces_each_space() -> None:
    assert normalize_tag("Needs   Review") == "needs---review"


def test_add_tag_empty_existing_list() -> None:
    assert add_tag("first", []) == ["first"]


def test_merge_preserves_discovery_order() -> None:
    assert merge_tags([["z"], ["a"], ["z"]]) == ["z", "a"]


def test_normalize_keeps_hyphens() -> None:
    assert normalize_tag("needs-review") == "needs-review"
