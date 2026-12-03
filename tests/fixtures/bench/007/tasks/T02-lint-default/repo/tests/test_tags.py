from tags import add_tag, merge_tags, normalize_tag


def test_add_tag_to_existing_list() -> None:
    tags = ["billing"]
    assert add_tag("urgent", tags) == ["billing", "urgent"]


def test_add_tag_creates_first_entry() -> None:
    assert add_tag("new") == ["new"]


def test_normalize_tag() -> None:
    assert normalize_tag("  Billing Issue ") == "billing-issue"


def test_merge_tags() -> None:
    assert merge_tags([["Billing", "billing"], ["Urgent"]]) == ["billing", "urgent"]
