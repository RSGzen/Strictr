from formatting import format_name
from profile import Person, display_name, initials


def test_format_name_trims_whitespace() -> None:
    assert format_name("  ada  lovelace ") == "Ada Lovelace"


def test_display_name_titlecases_nickname() -> None:
    assert display_name(Person("Ada", "ace of base")) == "Ace Of Base"


def test_display_name_keeps_given_name() -> None:
    assert display_name(Person("Grace", "amazing")) == "Amazing"


def test_initials_trim_nickname() -> None:
    assert initials(Person("Grace", "  amazing ")) == "GA"


def test_person_default_nickname_is_none() -> None:
    assert Person("Ada").nickname is None


def test_initials_single_given_name() -> None:
    assert initials(Person("Lin")) == "L"


def test_format_name_single_word() -> None:
    assert format_name("ada") == "Ada"


def test_display_name_lowercase_nickname() -> None:
    assert display_name(Person("Ada", "ace")) == "Ace"
