from emailer import EmailNotifier


def test_send_records_message() -> None:
    notifier = EmailNotifier()
    assert notifier.send("ada@example.com", "hello", urgent=False) is True
    assert notifier.sent == ["ada@example.com:hello"]


def test_empty_recipient_is_rejected() -> None:
    notifier = EmailNotifier()
    assert notifier.send("", "hello", urgent=False) is False
    assert notifier.sent == []


def test_new_notifier_starts_empty() -> None:
    assert EmailNotifier().sent == []
