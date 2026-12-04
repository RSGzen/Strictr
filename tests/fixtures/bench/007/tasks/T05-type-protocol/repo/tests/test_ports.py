from ports import deliver


class Recorder:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def send(self, recipient: str, message: str) -> bool:
        self.messages.append((recipient, message))
        return True


def test_deliver_uses_the_port() -> None:
    recorder = Recorder()
    assert deliver(recorder, "ops@example.com", "deploy") is True
    assert recorder.messages == [("ops@example.com", "deploy")]


class Rejector:
    def send(self, recipient: str, message: str) -> bool:
        return False


def test_deliver_returns_failure() -> None:
    assert deliver(Rejector(), "ops@example.com", "deploy") is False
