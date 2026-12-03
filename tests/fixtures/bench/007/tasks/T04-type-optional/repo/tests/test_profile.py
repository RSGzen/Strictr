from profile import Person, display_name, initials


def test_display_name_uses_nickname() -> None:
    assert display_name(Person("Ada", "ace")) == "Ace"


def test_display_name_normalizes_spacing() -> None:
    assert display_name(Person("Grace", "amazing  grace")) == "Amazing Grace"


def test_initials_include_nickname() -> None:
    assert initials(Person("Ada", "ace")) == "AA"


def test_initials_use_given_name_only() -> None:
    assert initials(Person("Ada")) == "A"
