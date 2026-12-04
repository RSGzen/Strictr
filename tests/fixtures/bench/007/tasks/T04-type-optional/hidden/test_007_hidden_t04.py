from profile import Person, display_name


def test_missing_nickname_falls_back_to_given_name() -> None:
    assert display_name(Person("Ada")) == "Ada"


def test_blank_nickname_falls_back_to_given_name() -> None:
    assert display_name(Person("Grace", "   ")) == "Grace"


def test_nickname_is_trimmed() -> None:
    assert display_name(Person("Ada", "  ace  ")) == "Ace"
