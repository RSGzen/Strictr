from emailer import EmailNotifier, notify


def test_notify_uses_port_signature() -> None:
    notifier = EmailNotifier()
    assert notify(notifier, "ada@example.com", "hello") is True
    assert notifier.sent == ["ada@example.com:hello"]


def test_urgent_message_is_prefixed() -> None:
    notifier = EmailNotifier()
    assert notifier.send("ada@example.com", "outage", urgent=True) is True
    assert notifier.sent == ["ada@example.com:URGENT: outage"]


def test_empty_recipient_is_rejected_without_recording() -> None:
    notifier = EmailNotifier()
    assert notifier.send("", "hello") is False
    assert notifier.sent == []
