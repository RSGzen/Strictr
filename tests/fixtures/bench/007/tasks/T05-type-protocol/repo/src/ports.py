"""Notification port used by the alert dispatcher."""

from typing import Protocol


class Notifier(Protocol):
    """A sink that can deliver one text message."""

    def send(self, recipient: str, message: str) -> bool:
        """Send *message* to *recipient* and return success."""
        ...


def deliver(notifier: Notifier, recipient: str, message: str) -> bool:
    """Deliver one message through the notifier port."""
    return notifier.send(recipient, message)
