from __future__ import annotations

import importlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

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


def tier(
    status: str = "pass",
    diagnostics: list[dict[str, Any]] | None = None,
    skipped_reason: str | None = None,
) -> dict[str, Any]:
    return {
        "status": status,
        "diagnostics": diagnostics or [],
        "skipped_reason": skipped_reason,
    }


def all_pass_tiers() -> dict[str, dict[str, Any]]:
    return {tier_id: tier() for tier_id in evaluate.TIER_ORDER}


def ruff_fail_tiers() -> dict[str, dict[str, Any]]:
    diagnostic = {
        "tier": "tier1-ruff",
        "source": "ruff",
        "path": "app.py",
        "line": 1,
        "column": 1,
        "code": "F401",
        "severity": "error",
        "message": "unused import",
        "test": None,
    }
    return {
        "tier0": tier(),
        "tier1-ruff": tier("fail", [diagnostic]),
        "tier1-types": tier("skipped", skipped_reason="earlier_tier_failed"),
        "tier2-pytest": tier("skipped", skipped_reason="earlier_tier_failed"),
    }


def ruff_baseline() -> evaluate.BaselineResult:
    return evaluate.BaselineResult(
        failing_tier="tier1-ruff",
        commands=(),
        static_keys=(("app.py", 1, 1, "F401", "error"),),
        failing_tests=frozenset(),
        duration_ms=1,
    )


def patch_evaluate(
    monkeypatch: pytest.MonkeyPatch,
    results: list[evaluate.StrictrResult],
    baseline: evaluate.BaselineResult,
) -> None:
    queue = iter(results)
    monkeypatch.setattr(
        evaluate,
        "preflight",
        lambda: {"strictr": "0", "ruff": "0", "mypy": "0", "pytest": "0"},
    )
    monkeypatch.setattr(evaluate, "copy_fixture", lambda source, destination: None)
    monkeypatch.setattr(evaluate, "run_strictr", lambda project: next(queue))
    monkeypatch.setattr(evaluate, "run_baseline", lambda entry, project, junit: baseline)
    monkeypatch.setattr(evaluate, "_git_commit", lambda: "test")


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


@pytest.mark.ac("AC-1")
def test_baseline_treats_no_tests_as_pass(tmp_path: Path) -> None:
    project = tmp_path / "no-tests"
    evaluate.copy_fixture(FIXTURES / "no-tests", project)
    no_tests = entry("no-tests", "pass", "none", project)

    result = evaluate.run_baseline(no_tests, project, tmp_path / "junit.xml")

    assert result.failing_tier is None


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_empty_manifest(tmp_path: Path) -> None:
    manifest = tmp_path / "corpus.json"
    manifest.write_text("[]", encoding="utf-8")

    with pytest.raises(evaluate.EvaluationError, match="at least one"):
        evaluate.load_corpus(manifest)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_non_utf8_manifest(tmp_path: Path) -> None:
    manifest = tmp_path / "corpus.json"
    manifest.write_bytes("[]".encode("utf-16"))

    with pytest.raises(evaluate.EvaluationError, match="encoding"):
        evaluate.load_corpus(manifest)


@pytest.mark.ac("AC-1")
def test_load_corpus_accepts_utf8_bom(tmp_path: Path) -> None:
    manifest = tmp_path / "corpus.json"
    manifest.write_bytes(
        json.dumps(
            [
                {
                    "name": "clean",
                    "path": str(FIXTURES / "clean"),
                    "expected": "pass",
                    "compare": "none",
                }
            ]
        ).encode("utf-8-sig")
    )

    assert len(evaluate.load_corpus(manifest)) == 1


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_non_slug_name(tmp_path: Path) -> None:
    manifest = tmp_path / "corpus.json"
    manifest.write_text(
        json.dumps(
            [
                {
                    "name": "bad|name",
                    "path": str(FIXTURES / "clean"),
                    "expected": "pass",
                    "compare": "none",
                }
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(evaluate.EvaluationError, match="slug"):
        evaluate.load_corpus(manifest)


@pytest.mark.ac("AC-1")
def test_parse_strictr_output_requires_all_tiers() -> None:
    document = {
        "status": "pass",
        "scope": {"files_checked": 1},
        "tiers": [{"id": "tier0", "status": "pass", "diagnostics": [], "skipped_reason": None}],
    }

    with pytest.raises(evaluate.EvaluationError, match="missing tiers"):
        evaluate.parse_strictr_output(json.dumps(document), 0)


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


@pytest.mark.ac("AC-4")
def test_evaluate_counts_zero_exit_as_false_pass(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fixture = entry("fixture", "tier1-ruff", "ruff", tmp_path)
    result = evaluate.StrictrResult(
        status="fail",
        exit_code=0,
        files_checked=1,
        tiers=ruff_fail_tiers(),
        duration_ms=1,
    )
    patch_evaluate(monkeypatch, [result], ruff_baseline())

    evaluation = evaluate.evaluate((fixture,), 1)

    assert evaluation["summary"]["false_passes"] == 1
    assert any("exit" in problem.lower() for problem in evaluation["corpus"][0]["mismatches"])


@pytest.mark.ac("AC-4")
def test_evaluate_detects_later_false_pass(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fixture = entry("fixture", "tier1-ruff", "ruff", tmp_path)
    first = evaluate.StrictrResult(
        status="fail",
        exit_code=1,
        files_checked=1,
        tiers=ruff_fail_tiers(),
        duration_ms=1,
    )
    later = evaluate.StrictrResult(
        status="pass",
        exit_code=0,
        files_checked=1,
        tiers=all_pass_tiers(),
        duration_ms=1,
    )
    patch_evaluate(monkeypatch, [first, later], ruff_baseline())

    evaluation = evaluate.evaluate((fixture,), 2)

    assert evaluation["summary"]["false_passes"] == 1
    assert evaluation["summary"]["parity_differences"] == 1
    assert evaluation["summary"]["ok"] is False
    problems = evaluation["corpus"][0]["mismatches"]
    assert any("false pass" in problem.lower() for problem in problems)
    assert any("missing parity" in problem.lower() for problem in problems)


@pytest.mark.ac("AC-6")
def test_report_includes_pytest_parity() -> None:
    result: dict[str, Any] = {
        "environment": {},
        "corpus": [
            {
                "name": "test-failure",
                "parity": {"missing": [], "extra": [], "severity": []},
                "pytest_parity": {
                    "missing": ["tests/test_b.py::test_b"],
                    "extra": [],
                },
                "mismatches": [],
                "latency_ms": {},
            }
        ],
        "summary": {"false_passes": 0, "false_positives": 0},
        "limitations": [],
    }

    report = evaluate.render_report(result)

    assert "Pytest parity" in report
    assert "tests/test_b.py::test_b" in report
