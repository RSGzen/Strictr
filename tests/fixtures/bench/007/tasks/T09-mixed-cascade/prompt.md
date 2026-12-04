# Report rendering has three layered failures

The report module does not pass verification. Ruff reports an unused import.
After that is fixed, mypy reports that an optional note is passed to a function
that requires a string. After that, a visible test shows row amounts shifted by
one. A missing note should render as `(none)`.
