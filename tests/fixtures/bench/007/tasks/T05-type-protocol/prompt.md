# Email notifier does not satisfy the notifier port

`EmailNotifier` requires an urgent flag, so the generic dispatcher cannot call
its `send` method. mypy rejects the implementation against `ports.Notifier`.
The notifier should satisfy the port while still supporting urgent messages.
