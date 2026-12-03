# Metric helpers use the wrong boundary defaults

`average` returns a non-zero default for empty input instead of zero. `growth`
returns the wrong default when the previous value is zero and does not reject a
negative baseline. Empty averages are zero; growth from zero is zero; a
negative baseline is invalid.
