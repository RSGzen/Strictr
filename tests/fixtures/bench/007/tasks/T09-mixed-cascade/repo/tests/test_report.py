from report import render, render_rows


def test_render_normalizes_text() -> None:
    assert render(" total ", " ok ") == "Total: ok"


def test_render_rows() -> None:
    assert render_rows([("net", 5)]) == ["Net=5"]


def test_render_rows_empty() -> None:
    assert render_rows([]) == []
