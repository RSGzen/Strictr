from report import render, render_rows


def test_render_title_with_spaces() -> None:
    assert render("  monthly total ", "ready") == "Monthly Total: ready"


def test_render_rows_multiple() -> None:
    assert render_rows([("net", 5), ("gross", 9)]) == ["Net=5", "Gross=9"]


def test_render_rows_negative_amount() -> None:
    assert render_rows([("adjustment", -3)]) == ["Adjustment=-3"]


def test_render_empty_note_string() -> None:
    assert render("total", "") == "Total: "


def test_render_lowercase_title() -> None:
    assert render("total", "ok") == "Total: ok"


def test_render_rows_positive_and_zero() -> None:
    assert render_rows([("gain", 2), ("zero", 0)]) == ["Gain=2", "Zero=0"]


def test_render_rows_single_digit() -> None:
    assert render_rows([("a", 4)]) == ["A=4"]


def test_render_title_single_word() -> None:
    assert render("summary", "done") == "Summary: done"


def test_render_rows_spaced_names() -> None:
    assert render_rows([(" net total ", 7)]) == ["Net Total=7"]
