from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
evaluate = importlib.import_module("scripts.evaluate")

pytestmark = pytest.mark.spec("005")

FIXTURES = ROOT / "tests" / "fixtures" / "projects"


def entry(name: str, expected: str, compare: str, path: Path) -> evaluate.CorpusEntry:
    """Build one corpus entry for a copied fixture."""
    return evaluate.CorpusEntry(name=name, path=path, expected=expected, compare=compare)


@pytest.mark.ac("AC-1")
def test_preflight_rejects_missing_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(evaluate.shutil, "which", lambda name: None)

    with pytest.raises(evaluate.EvaluationError, match="ruff"):
        evaluate.preflight()


@pytest.mark.ac("AC-1")
def test_preflight_rejects_unavailable_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    completed = subprocess.CompletedProcess(args=("tool",), returncode=1, stdout="", stderr="")
    monkeypatch.setattr(evaluate.shutil, "which", lambda name: "ruff")
    monkeypatch.setattr(evaluate.subprocess, "run", lambda *args, **kwargs: completed)

    with pytest.raises(evaluate.EvaluationError, match="strictr"):
        evaluate.preflight()


@pytest.mark.ac("AC-1")
def test_preflight_rejects_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def timeout(*args: object, **kwargs: object) -> None:
        raise subprocess.TimeoutExpired(cmd=("tool",), timeout=1)

    monkeypatch.setattr(evaluate.subprocess, "run", timeout)

    with pytest.raises(evaluate.EvaluationError, match="timed out"):
        evaluate.preflight()


@pytest.mark.ac("AC-1")
def test_run_rejects_timeout(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def timeout(*args: object, **kwargs: object) -> None:
        raise subprocess.TimeoutExpired(cmd=("tool",), timeout=1)

    monkeypatch.setattr(evaluate.subprocess, "run", timeout)

    with pytest.raises(evaluate.EvaluationError, match="timed out"):
        evaluate._run(("tool",), cwd=tmp_path)


@pytest.mark.ac("AC-1")
def test_baseline_rejects_unexpected_earlier_failure(tmp_path: Path) -> None:
    project = tmp_path / "ruff-error"
    evaluate.copy_fixture(FIXTURES / "ruff-error", project)
    failed = entry("ruff-error", "tier1-types", "mypy", project)

    with pytest.raises(evaluate.EvaluationError, match="tier1-ruff"):
        evaluate.run_baseline(failed, project, tmp_path / "junit.xml")


@pytest.mark.ac("AC-1")
def test_baseline_requires_declared_failure(tmp_path: Path) -> None:
    project = tmp_path / "clean"
    evaluate.copy_fixture(FIXTURES / "clean", project)
    clean = entry("clean", "tier1-types", "mypy", project)

    with pytest.raises(evaluate.EvaluationError, match="tier1-types"):
        evaluate.run_baseline(clean, project, tmp_path / "junit.xml")


@pytest.mark.ac("AC-2")
def test_normalize_strictr_static_returns_keys() -> None:
    result = evaluate.StrictrResult(
        status="fail",
        exit_code=1,
        files_checked=1,
        tiers={
            "tier1-ruff": {
                "status": "fail",
                "diagnostics": [
                    {
                        "path": "app.py",
                        "line": 1,
                        "column": 8,
                        "code": "F401",
                        "severity": "error",
                    }
                ],
                "skipped_reason": None,
            }
        },
        duration_ms=10,
    )

    assert evaluate.normalize_strictr_static(result, "tier1-ruff") == (
        ("app.py", 1, 8, "F401", "error"),
    )
