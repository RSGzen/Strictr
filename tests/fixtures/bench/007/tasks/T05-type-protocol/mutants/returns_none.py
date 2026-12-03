"""Email notifier implementation."""

from __future__ import annotations

from ports import deliver


class EmailNotifier:
    """Records messages that would be emailed."""

    def __init__(self) -> None:
        self.sent: list[str] = []

    def send(self, recipient: str, message: str, urgent: bool = False) -> None:
        """Record one message."""
        if not recipient:
            return
        prefix = "URGENT: " if urgent else ""
        self.sent.append(f"{recipient}:{prefix}{message}")


def notify(notifier: EmailNotifier, recipient: str, message: str) -> bool:
    """Notify through the generic notifier port."""
    return deliver(notifier, recipient, message)
