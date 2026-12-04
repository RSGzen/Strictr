from report import render, render_rows


def test_none_note_is_explicit() -> None:
    assert render(" total ", None) == "Total: (none)"


def test_row_amounts_are_not_shifted() -> None:
    assert render_rows([("gross", -2), (" net ", 0)]) == ["Gross=-2", "Net=0"]


def test_empty_rows() -> None:
    assert render_rows([]) == []


def test_blank_note_is_empty() -> None:
    assert render(" total ", "   ") == "Total: "
