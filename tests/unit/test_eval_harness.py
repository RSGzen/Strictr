from __future__ import annotations

import importlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
# pytest prepend-mode adds tests/, not the repository root, so expose scripts/.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
evaluate = importlib.import_module("scripts.evaluate")

pytestmark = pytest.mark.spec("005")

TIER_IDS = ("tier0", "tier1-ruff", "tier1-types", "tier2-pytest")

JUNIT_XML = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" tests="4" failures="1" errors="1" skipped="1">
    <testcase classname="tests.test_math" name="test_addition"
              file="tests/test_math.py" line="3" time="0.01">
      <failure message="assert 4 == 5">assert 4 == 5</failure>
    </testcase>
    <testcase classname="tests.test_math.TestMath" name="test_division"
              file="tests/test_math.py" line="7" time="0.01">
      <error message="division by zero">ZeroDivisionError</error>
    </testcase>
    <testcase classname="tests.test_math" name="test_passing"
              file="tests/test_math.py" line="11" time="0.01" />
    <testcase classname="tests.test_math" name="test_skipped"
              file="tests/test_math.py" line="15" time="0.01">
      <skipped message="not today" />
    </testcase>
  </testsuite>
</testsuites>
"""


def diagnostic(**fields: Any) -> dict[str, Any]:
    """Build one v1 diagnostic with stable defaults."""
    values: dict[str, Any] = {
        "tier": "tier1-ruff",
        "source": "ruff",
        "path": "src/app.py",
        "line": 3,
        "column": 1,
        "code": "F401",
        "severity": "error",
        "message": "unused import",
        "test": None,
    }
    values.update(fields)
    return values


def tier(
    status: str = "pass",
    diagnostics: Sequence[dict[str, Any]] = (),
    skipped_reason: str | None = None,
) -> dict[str, Any]:
    return {
        "status": status,
        "diagnostics": list(diagnostics),
        "skipped_reason": skipped_reason,
    }


def make_tiers(**overrides: dict[str, Any]) -> dict[str, dict[str, Any]]:
    tiers: dict[str, dict[str, Any]] = {tier_id: tier() for tier_id in TIER_IDS}
    tiers.update(overrides)
    return tiers


def tiers_with_failure(
    failing: str, diagnostics: Sequence[dict[str, Any]] = ()
) -> dict[str, dict[str, Any]]:
    tiers: dict[str, dict[str, Any]] = {}
    for tier_id in TIER_IDS:
        if tier_id == failing:
            tiers[tier_id] = tier("fail", diagnostics)
        elif failing in tiers:
            tiers[tier_id] = tier("skipped", skipped_reason="earlier_tier_failed")
        else:
            tiers[tier_id] = tier()
    return tiers


def make_strictr(
    status: str = "fail",
    exit_code: int = 1,
    tiers: dict[str, dict[str, Any]] | None = None,
) -> evaluate.StrictrResult:
    return evaluate.StrictrResult(
        status=status,
        exit_code=exit_code,
        files_checked=1,
        tiers=make_tiers() if tiers is None else tiers,
        duration_ms=10,
    )


def make_baseline(
    failing_tier: str | None = None,
    static_keys: tuple[evaluate.StaticKey, ...] = (),
    failing_tests: Sequence[str] = (),
) -> evaluate.BaselineResult:
    return evaluate.BaselineResult(
        failing_tier=failing_tier,
        commands=(),
        static_keys=static_keys,
        failing_tests=frozenset(failing_tests),
        duration_ms=5,
    )


def make_entry(
    name: str = "ruff-error",
    expected: str = "tier1-ruff",
    compare: str = "ruff",
) -> evaluate.CorpusEntry:
    return evaluate.CorpusEntry(
        name=name,
        path=Path("tests/fixtures/projects") / name,
        expected=expected,
        compare=compare,
    )


def make_fixture(tmp_path: Path, name: str = "clean") -> Path:
    path = tmp_path / "fixtures" / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def manifest_entry(
    path: Path,
    name: str = "clean",
    expected: str = "pass",
    compare: str = "none",
) -> dict[str, str]:
    return {
        "name": name,
        "path": str(path),
        "expected": expected,
        "compare": compare,
    }


def write_manifest(tmp_path: Path, entries: list[dict[str, str]]) -> Path:
    manifest = tmp_path / "corpus.json"
    manifest.write_text(json.dumps(entries), encoding="utf-8")
    return manifest


def make_envelope() -> dict[str, Any]:
    return {
        "schema_version": "1",
        "status": "fail",
        "scope": {"root": ".", "files_checked": 2},
        "tiers": [
            {"id": "tier0", "status": "pass", "diagnostics": [], "skipped_reason": None},
            {
                "id": "tier1-ruff",
                "status": "fail",
                "diagnostics": [diagnostic()],
                "skipped_reason": None,
            },
            {
                "id": "tier1-types",
                "status": "skipped",
                "diagnostics": [],
                "skipped_reason": "earlier_tier_failed",
            },
            {
                "id": "tier2-pytest",
                "status": "skipped",
                "diagnostics": [],
                "skipped_reason": "earlier_tier_failed",
            },
        ],
    }


def make_result(ok: bool = True) -> dict[str, Any]:
    return {
        "schema_version": "1",
        "spec": "005",
        "commit": "abc1234",
        "generated_at": "2026-12-01T00:00:00+00:00",
        "command": "python scripts/evaluate.py --runs 20",
        "environment": {
            "python": "3.12.14",
            "platform": "win32",
            "machine": "AMD64",
            "cpu_count": 16,
            "tools": {
                "strictr": "0.0.0",
                "ruff": "0.15.17",
                "mypy": "2.4.1",
                "pytest": "9.2.0",
            },
        },
        "runs": 20,
        "corpus": [
            {
                "name": "ruff-error",
                "files_checked": 1,
                "expected": "tier1-ruff",
                "strictr_status": "fail",
                "strictr_exit": 1,
                "baseline_failing_tier": "tier1-ruff",
                "mismatches": [],
                "parity": {
                    "missing": ["src/app.py:3:1 F401 error"],
                    "extra": [],
                    "severity": [],
                },
                "latency_ms": {
                    "strictr": {"min": 60, "p50": 70, "p95": 90, "max": 95},
                    "baseline": {"min": 40, "p50": 45, "p95": 60, "max": 65},
                },
            }
        ],
        "summary": {
            "fixtures": 1,
            "false_passes": 0,
            "false_positives": 0,
            "mismatches": 0 if ok else 1,
            "parity_differences": 0 if ok else 1,
            "ok": ok,
        },
        "limitations": ["Fixture corpus only."],
    }


def patch_main(
    monkeypatch: pytest.MonkeyPatch,
    result: dict[str, Any],
    corpus: tuple[evaluate.CorpusEntry, ...],
) -> list[Path]:
    written: list[Path] = []

    def fake_load(path: Path) -> tuple[evaluate.CorpusEntry, ...]:
        return corpus

    def fake_evaluate(entries: tuple[evaluate.CorpusEntry, ...], runs: int) -> dict[str, Any]:
        return result

    def fake_write(result_mapping: dict[str, Any], out_dir: Path) -> None:
        written.append(out_dir)

    monkeypatch.setattr(evaluate, "load_corpus", fake_load)
    monkeypatch.setattr(evaluate, "preflight", lambda: {"strictr": "0.0.0"})
    monkeypatch.setattr(evaluate, "evaluate", fake_evaluate)
    monkeypatch.setattr(evaluate, "write_outputs", fake_write)
    return written


@pytest.mark.ac("AC-1")
def test_load_corpus_returns_validated_entries(tmp_path: Path) -> None:
    cases = (
        ("clean", "pass", "none"),
        ("eval-small", "pass", "none"),
        ("syntax-error", "tier0", "none"),
        ("ruff-error", "tier1-ruff", "ruff"),
        ("type-error", "tier1-types", "mypy"),
        ("test-failure", "tier2-pytest", "pytest"),
    )
    fixtures = {name: make_fixture(tmp_path, name) for name, _, _ in cases}
    manifest = write_manifest(
        tmp_path,
        [
            manifest_entry(fixtures[name], name, expected, compare)
            for name, expected, compare in cases
        ],
    )

    entries = evaluate.load_corpus(manifest)

    assert [(entry.name, entry.path, entry.expected, entry.compare) for entry in entries] == [
        (name, fixtures[name], expected, compare) for name, expected, compare in cases
    ]


@pytest.mark.ac("AC-1")
@pytest.mark.parametrize(
    "updates",
    [
        {"name": ""},
        {"expected": "tier9"},
        {"expected": "tier2-pytest", "compare": "ruff"},
        {"compare": "bandit"},
        {"compare": "ruff"},
    ],
    ids=[
        "empty-name",
        "unknown-expected",
        "wrong-expected-compare-pair",
        "unknown-compare",
        "compare-on-pass",
    ],
)
def test_load_corpus_rejects_bad_entries(tmp_path: Path, updates: dict[str, str]) -> None:
    entry = manifest_entry(make_fixture(tmp_path))
    entry.update(updates)
    manifest = write_manifest(tmp_path, [entry])

    with pytest.raises(evaluate.EvaluationError):
        evaluate.load_corpus(manifest)


@pytest.mark.ac("AC-1")
@pytest.mark.parametrize("kind", ["missing", "file"])
def test_load_corpus_rejects_bad_paths(tmp_path: Path, kind: str) -> None:
    if kind == "missing":
        path = tmp_path / "missing"
    else:
        path = tmp_path / "file.py"
        path.write_text("", encoding="utf-8")
    manifest = write_manifest(tmp_path, [manifest_entry(path)])

    with pytest.raises(evaluate.EvaluationError):
        evaluate.load_corpus(manifest)


@pytest.mark.ac("AC-1")
@pytest.mark.parametrize("field", ["name", "path", "expected", "compare"])
def test_load_corpus_rejects_missing_fields(tmp_path: Path, field: str) -> None:
    entry = manifest_entry(make_fixture(tmp_path))
    del entry[field]
    manifest = write_manifest(tmp_path, [entry])

    with pytest.raises(evaluate.EvaluationError):
        evaluate.load_corpus(manifest)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_duplicate_names(tmp_path: Path) -> None:
    first = manifest_entry(make_fixture(tmp_path, "first"), name="same")
    second = manifest_entry(make_fixture(tmp_path, "second"), name="same")
    manifest = write_manifest(tmp_path, [first, second])

    with pytest.raises(evaluate.EvaluationError):
        evaluate.load_corpus(manifest)


@pytest.mark.ac("AC-1")
@pytest.mark.parametrize("raw", ["{not json", "{}"])
def test_load_corpus_rejects_invalid_manifests(tmp_path: Path, raw: str) -> None:
    manifest = tmp_path / "corpus.json"
    manifest.write_text(raw, encoding="utf-8")

    with pytest.raises(evaluate.EvaluationError):
        evaluate.load_corpus(manifest)


@pytest.mark.ac("AC-1")
def test_parse_strictr_output_returns_envelope_fields() -> None:
    result = evaluate.parse_strictr_output(json.dumps(make_envelope()), 1)

    assert result.status == "fail"
    assert result.exit_code == 1
    assert result.files_checked == 2
    assert set(result.tiers) == set(TIER_IDS)
    assert result.tiers["tier1-ruff"]["status"] == "fail"
    assert result.tiers["tier1-ruff"]["diagnostics"] == [diagnostic()]
    assert result.tiers["tier1-types"]["skipped_reason"] == "earlier_tier_failed"


@pytest.mark.ac("AC-1")
def test_parse_strictr_output_rejects_invalid_json() -> None:
    with pytest.raises(evaluate.EvaluationError):
        evaluate.parse_strictr_output("{not json", 2)


@pytest.mark.ac("AC-1")
@pytest.mark.parametrize("field", ["status", "scope", "tiers"])
def test_parse_strictr_output_requires_fields(field: str) -> None:
    document = make_envelope()
    del document[field]

    with pytest.raises(evaluate.EvaluationError):
        evaluate.parse_strictr_output(json.dumps(document), 1)


@pytest.mark.ac("AC-1")
def test_parse_strictr_output_requires_files_checked() -> None:
    document = make_envelope()
    del document["scope"]["files_checked"]

    with pytest.raises(evaluate.EvaluationError):
        evaluate.parse_strictr_output(json.dumps(document), 1)


@pytest.mark.ac("AC-2")
def test_normalize_ruff_returns_relative_keys(tmp_path: Path) -> None:
    root = tmp_path / "copy"
    stdout = json.dumps(
        [
            {
                "filename": str(root / "src" / "app.py"),
                "location": {"row": 3, "column": 1},
                "code": "F401",
                "message": "unused import",
            },
            {
                "filename": str(root / "src" / "pkg" / "mod.py"),
                "location": {"row": 10, "column": 5},
                "code": "E501",
                "message": "line too long",
            },
        ]
    )

    assert set(evaluate.normalize_ruff(stdout, root)) == {
        ("src/app.py", 3, 1, "F401", "error"),
        ("src/pkg/mod.py", 10, 5, "E501", "error"),
    }


@pytest.mark.ac("AC-2")
def test_normalize_ruff_defaults_missing_code(tmp_path: Path) -> None:
    root = tmp_path / "copy"
    stdout = json.dumps(
        [
            {
                "filename": str(root / "app.py"),
                "location": {"row": 1, "column": 2},
                "message": "broken",
            }
        ]
    )

    assert set(evaluate.normalize_ruff(stdout, root)) == {("app.py", 1, 2, "ruff-error", "error")}


@pytest.mark.ac("AC-2")
def test_normalize_ruff_handles_empty_output(tmp_path: Path) -> None:
    assert evaluate.normalize_ruff("[]", tmp_path) == ()


@pytest.mark.ac("AC-2")
def test_normalize_mypy_returns_relative_keys(tmp_path: Path) -> None:
    root = tmp_path / "copy"
    stdout = "\n".join(
        [
            json.dumps(
                {
                    "file": "src/app.py",
                    "line": 4,
                    "column": 2,
                    "code": "assignment",
                    "severity": "error",
                    "message": "bad assignment",
                }
            ),
            json.dumps(
                {
                    "file": str(root / "src" / "abs.py"),
                    "line": 7,
                    "column": 3,
                    "code": "return-value",
                    "severity": "error",
                    "message": "bad return",
                }
            ),
        ]
    )

    assert set(evaluate.normalize_mypy(stdout, root)) == {
        ("src/app.py", 4, 2, "assignment", "error"),
        ("src/abs.py", 7, 3, "return-value", "error"),
    }


@pytest.mark.ac("AC-2")
def test_normalize_mypy_defaults_missing_code(tmp_path: Path) -> None:
    root = tmp_path / "copy"
    stdout = json.dumps(
        {
            "file": "src/app.py",
            "line": 1,
            "column": 1,
            "code": None,
            "severity": "error",
            "message": "cannot find implementation",
        }
    )

    assert set(evaluate.normalize_mypy(stdout, root)) == {
        ("src/app.py", 1, 1, "mypy-error", "error")
    }


@pytest.mark.ac("AC-2")
def test_diff_keys_accepts_matching_keys() -> None:
    key = ("src/app.py", 3, 1, "F401", "error")

    assert evaluate.diff_keys([key], [key]) == {"missing": [], "extra": [], "severity": []}


@pytest.mark.ac("AC-2")
def test_diff_keys_reports_missing_and_extra() -> None:
    expected = [("src/app.py", 3, 1, "F401", "error")]
    actual = [("src/app.py", 3, 1, "E501", "error")]

    assert evaluate.diff_keys(expected, actual) == {
        "missing": ["src/app.py:3:1 F401 error"],
        "extra": ["src/app.py:3:1 E501 error"],
        "severity": [],
    }


@pytest.mark.ac("AC-2")
def test_diff_keys_reports_severity_only() -> None:
    expected = [("src/app.py", 3, 1, "F401", "error")]
    actual = [("src/app.py", 3, 1, "F401", "warning")]

    diff = evaluate.diff_keys(expected, actual)

    assert diff["missing"] == []
    assert diff["extra"] == []
    assert len(diff["severity"]) == 1
    assert diff["severity"][0].startswith("src/app.py:3:1 F401")


@pytest.mark.ac("AC-3")
def test_normalize_pytest_junit_extracts_failing_test_ids(tmp_path: Path) -> None:
    xml_path = tmp_path / "junit.xml"
    xml_path.write_text(JUNIT_XML, encoding="utf-8")

    assert evaluate.normalize_pytest_junit(xml_path, tmp_path) == frozenset(
        {
            "tests/test_math.py::test_addition",
            "tests/test_math.py::TestMath::test_division",
        }
    )


@pytest.mark.ac("AC-3")
def test_normalize_pytest_junit_rejects_failing_test_without_file(tmp_path: Path) -> None:
    xml_path = tmp_path / "junit.xml"
    xml_path.write_text(
        '<testsuite><testcase classname="tests.test_math" name="test_addition">'
        "<failure>boom</failure></testcase></testsuite>",
        encoding="utf-8",
    )

    with pytest.raises(evaluate.EvaluationError):
        evaluate.normalize_pytest_junit(xml_path, tmp_path)


@pytest.mark.ac("AC-3")
def test_classify_detects_missing_pytest_test() -> None:
    addition = "tests/test_math.py::test_addition"
    missing = "tests/test_math.py::test_subtraction"
    entry = make_entry(name="test-failure", expected="tier2-pytest", compare="pytest")
    diag = diagnostic(tier="tier2-pytest", source="pytest", code="test-failure", test=addition)
    strictr = make_strictr(tiers=tiers_with_failure("tier2-pytest", [diag]))
    baseline = make_baseline(failing_tier="tier2-pytest", failing_tests=[addition, missing])

    mismatches = evaluate.classify(entry, strictr, baseline)

    assert any(missing in mismatch for mismatch in mismatches)


@pytest.mark.ac("AC-3")
def test_classify_detects_extra_pytest_test() -> None:
    addition = "tests/test_math.py::test_addition"
    extra = "tests/test_math.py::test_extra"
    entry = make_entry(name="test-failure", expected="tier2-pytest", compare="pytest")
    diagnostics = [
        diagnostic(tier="tier2-pytest", source="pytest", code="test-failure", test=addition),
        diagnostic(tier="tier2-pytest", source="pytest", code="test-failure", test=extra),
    ]
    strictr = make_strictr(tiers=tiers_with_failure("tier2-pytest", diagnostics))
    baseline = make_baseline(failing_tier="tier2-pytest", failing_tests=[addition])

    mismatches = evaluate.classify(entry, strictr, baseline)

    assert any(extra in mismatch for mismatch in mismatches)


@pytest.mark.ac("AC-4")
def test_classify_accepts_matching_pass() -> None:
    entry = make_entry(name="clean", expected="pass", compare="none")
    strictr = make_strictr(status="pass", exit_code=0)

    assert evaluate.classify(entry, strictr, make_baseline()) == ()


@pytest.mark.ac("AC-4")
def test_classify_accepts_matching_failure() -> None:
    entry = make_entry()
    strictr = make_strictr(tiers=tiers_with_failure("tier1-ruff", [diagnostic()]))
    baseline = make_baseline(
        failing_tier="tier1-ruff",
        static_keys=(("src/app.py", 3, 1, "F401", "error"),),
    )

    assert evaluate.classify(entry, strictr, baseline) == ()


@pytest.mark.ac("AC-4")
def test_classify_detects_false_pass() -> None:
    entry = make_entry()
    strictr = make_strictr(status="pass", exit_code=0, tiers=make_tiers())
    baseline = make_baseline(failing_tier="tier1-ruff")

    mismatches = evaluate.classify(entry, strictr, baseline)

    assert any("false pass" in mismatch.lower() for mismatch in mismatches)


@pytest.mark.ac("AC-4")
def test_classify_detects_false_positive() -> None:
    entry = make_entry(name="clean", expected="pass", compare="none")
    tiers = tiers_with_failure(
        "tier0", [diagnostic(tier="tier0", source="syntax", code="syntax-error")]
    )
    strictr = make_strictr(status="fail", exit_code=1, tiers=tiers)

    mismatches = evaluate.classify(entry, strictr, make_baseline())

    assert any("false positive" in mismatch.lower() for mismatch in mismatches)


@pytest.mark.ac("AC-4")
def test_classify_rejects_partial_on_pass_fixture() -> None:
    entry = make_entry(name="clean", expected="pass", compare="none")
    strictr = make_strictr(status="partial", exit_code=2, tiers=make_tiers())

    mismatches = evaluate.classify(entry, strictr, make_baseline())

    assert any("partial" in mismatch.lower() for mismatch in mismatches)


@pytest.mark.ac("AC-4")
def test_classify_detects_wrong_failing_tier() -> None:
    entry = make_entry()
    strictr = make_strictr(tiers=tiers_with_failure("tier1-types"))
    baseline = make_baseline(failing_tier="tier1-ruff")

    mismatches = evaluate.classify(entry, strictr, baseline)
    joined = " ".join(mismatches).lower()

    assert "tier1-ruff" in joined


@pytest.mark.ac("AC-4")
def test_classify_detects_status_exit_mismatch() -> None:
    entry = make_entry(name="clean", expected="pass", compare="none")
    strictr = make_strictr(status="pass", exit_code=2, tiers=make_tiers())

    mismatches = evaluate.classify(entry, strictr, make_baseline())

    assert any("exit" in mismatch.lower() for mismatch in mismatches)


@pytest.mark.ac("AC-4")
def test_classify_requires_later_tiers_skipped() -> None:
    entry = make_entry(name="type-error", expected="tier1-types", compare="mypy")
    tiers = make_tiers(
        **{
            "tier1-types": tier("fail", [diagnostic(tier="tier1-types", source="mypy")]),
            "tier2-pytest": tier("pass"),
        }
    )
    strictr = make_strictr(tiers=tiers)
    baseline = make_baseline(failing_tier="tier1-types")

    mismatches = evaluate.classify(entry, strictr, baseline)

    assert any("earlier_tier_failed" in mismatch.lower() for mismatch in mismatches)


@pytest.mark.ac("AC-5")
def test_summarize_latencies_matches_nearest_rank() -> None:
    assert evaluate.summarize_latencies([10, 20, 30, 40, 50]) == {
        "min": 10,
        "p50": 30,
        "p95": 50,
        "max": 50,
    }


@pytest.mark.ac("AC-5")
def test_summarize_latencies_sorts_values() -> None:
    assert evaluate.summarize_latencies([50, 10, 40, 20, 30]) == {
        "min": 10,
        "p50": 30,
        "p95": 50,
        "max": 50,
    }


@pytest.mark.ac("AC-6")
def test_render_report_has_required_sections_and_relative_paths(tmp_path: Path) -> None:
    report = evaluate.render_report(make_result())

    for section in ("Parity", "False pass", "Latency", "Limitations", "Interpretation"):
        assert section in report
    assert str(tmp_path) not in report
    assert "src/app.py:3:1 F401 error" in report


@pytest.mark.ac("AC-6")
def test_main_returns_zero_for_ok_result(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    written = patch_main(monkeypatch, make_result(ok=True), (make_entry(),))

    assert evaluate.main(["--out", str(tmp_path), "--runs", "1"]) == 0
    assert len(written) == 1


@pytest.mark.ac("AC-6")
def test_main_returns_one_when_summary_not_ok(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    written = patch_main(monkeypatch, make_result(ok=False), (make_entry(),))

    assert evaluate.main(["--out", str(tmp_path), "--runs", "1"]) == 1
    assert len(written) == 1


@pytest.mark.ac("AC-6")
def test_main_returns_two_on_evaluation_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    written = patch_main(monkeypatch, make_result(), (make_entry(),))

    def fail_load(path: Path) -> tuple[evaluate.CorpusEntry, ...]:
        raise evaluate.EvaluationError("invalid corpus: unknown expected tier")

    monkeypatch.setattr(evaluate, "load_corpus", fail_load)

    assert evaluate.main(["--out", str(tmp_path), "--runs", "1"]) == 2
    assert "invalid corpus" in capsys.readouterr().err
    assert written == []
