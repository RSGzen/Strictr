from tags import add_tag


def test_default_tag_list_is_not_shared_between_calls() -> None:
    assert add_tag("first") == ["first"]
    assert add_tag("second") == ["second"]


def test_existing_tag_list_is_not_mutated() -> None:
    tags = ["billing"]
    result = add_tag("urgent", tags)
    assert tags == ["billing"]
    assert result == ["billing", "urgent"]


def test_duplicate_tags_are_kept() -> None:
    assert add_tag("same", ["same"]) == ["same", "same"]


def test_tag_case_is_preserved() -> None:
    assert add_tag("Urgent") == ["Urgent"]
