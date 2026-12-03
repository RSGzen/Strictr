# Support tags leak between calls

Adding a tag without an explicit list returns tags from earlier calls, so the
support inbox shows stale labels. Ruff also flags the mutable default in
`src/tags.py`. The existing tests cover one call at a time.
