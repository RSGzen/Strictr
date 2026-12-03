from __future__ import annotations

import copy
import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
repos = importlib.import_module("scripts.evaluate_repos")

pytestmark = pytest.mark.spec("006")

REAL_MANIFEST = ROOT / "tests/fixtures/eval/repos.json"


def _seed_file(tmp_path: Path) -> None:
    seed = tmp_path / "seeds/ruff_f401.py"
    seed.parent.mkdir(parents=True, exist_ok=True)
    seed.write_text("import os\n", encoding="utf-8")


def _entry(tmp_path: Path) -> dict[str, object]:
    project = tmp_path / "project"
    (project / "src/demo").mkdir(parents=True, exist_ok=True)
    (project / "src/demo/__init__.py").write_text("VALUE = 1\n", encoding="utf-8")
    _seed_file(tmp_path)
    return {
        "name": "local",
        "kind": "local",
        "path": str(project),
        "license": "MIT",
        "python": "3.12",
        "platforms": ["linux", "win32"],
        "paths": ["src"],
        "type_checker": "mypy",
        "tools": {"ruff": "0.17.5", "mypy": "2.4.1"},
        "tools_source": "uv.lock",
        "install": "none",
        "seed": {
            "path": "src/demo/_eval_fault.py",
            "content_file": "seeds/ruff_f401.py",
            "expected_tier": "tier1-ruff",
            "compare": "ruff",
            "expected_total": 1,
        },
    }


def _write_manifest(tmp_path: Path, entries: list[dict[str, object]]) -> Path:
    path = tmp_path / "repos.json"
    payload = {
        "schema_version": "1",
        "spec": "006",
        "title": "test corpus",
        "entries": entries,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _finding(
    path: str = "app.py",
    line: int = 1,
    column: int = 1,
    code: str = "F401",
    severity: str = "error",
    message: str = "unused",
) -> repos.Finding:
    return repos.Finding(
        path=path,
        line=line,
        column=column,
        code=code,
        severity=severity,
        message=message,
    )


def _result(ok: bool) -> dict[str, object]:
    return {
        "schema_version": "1",
        "spec": "006",
        "commit": "abc1234",
        "generated_at": "2026-12-02T00:00:00+00:00",
        "command": "python scripts/evaluate_repos.py --runs 1",
        "platform": "linux",
        "environment": {
            "python": "3.12.14",
            "platform": "linux",
            "machine": "x86_64",
            "cpu_count": 16,
        },
        "runs": 1,
        "entries": [],
        "summary": {
            "entries": 0,
            "false_passes": 0,
            "false_positives": 0,
            "parity_differences": 0,
            "truncation_differences": 0,
            "ok": ok,
        },
        "limitations": ["A Windows subset (HTTPX, Starlette, Poetry, Strictr) is a follow-up."],
    }


@pytest.mark.ac("AC-2")
def test_load_real_manifest() -> None:
    entries = repos.load_repo_manifest(REAL_MANIFEST)
    assert [entry.name for entry in entries] == [
        "strictr-self",
        "strictr-truncation",
        "click",
        "flask",
        "httpx",
        "starlette",
        "poetry",
    ]
    assert entries[0].kind == "local"
    assert entries[0].seed is not None
    assert entries[0].seed.content == "import os\n"


@pytest.mark.ac("AC-2")
def test_load_local_manifest(tmp_path: Path) -> None:
    manifest = _write_manifest(tmp_path, [_entry(tmp_path)])
    entries = repos.load_repo_manifest(manifest)
    assert len(entries) == 1
    assert entries[0].name == "local"
    assert entries[0].path == (tmp_path / "project").resolve()
    assert entries[0].groups == ()
    assert entries[0].requirements is None
    assert entries[0].seed is not None
    assert entries[0].seed.content == "import os\n"


@pytest.mark.ac("AC-2")
@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(lambda entry: entry.update(extra=True), id="unknown-field"),
        pytest.param(lambda entry: entry.update(license="unknown"), id="license"),
        pytest.param(lambda entry: entry.update(paths=["/src"]), id="absolute-path"),
        pytest.param(lambda entry: entry.update(paths=["../src"]), id="parent-path"),
        pytest.param(lambda entry: entry.update(paths=["missing"]), id="missing-path"),
        pytest.param(lambda entry: entry.update(python="3.11"), id="python"),
        pytest.param(lambda entry: entry.update(platforms=["darwin"]), id="platform"),
        pytest.param(lambda entry: entry.update(install="bogus"), id="install"),
        pytest.param(lambda entry: entry["seed"].update(path="other/fault.py"), id="seed-path"),
        pytest.param(lambda entry: entry["seed"].update(expected_total=0), id="seed-total"),
        pytest.param(lambda entry: entry["seed"].update(compare="mypy"), id="seed-compare"),
        pytest.param(
            lambda entry: entry["seed"].update(content_file="seeds/missing.py"),
            id="seed-content",
        ),
    ],
)
def test_load_manifest_rejects_invalid_local_entry(tmp_path: Path, mutate: object) -> None:
    entry = _entry(tmp_path)
    assert callable(mutate)
    mutate(entry)
    manifest = _write_manifest(tmp_path, [entry])
    with pytest.raises(repos.EvaluationError):
        repos.load_repo_manifest(manifest)


@pytest.mark.ac("AC-2")
def test_load_manifest_rejects_duplicate_names(tmp_path: Path) -> None:
    entry = _entry(tmp_path)
    manifest = _write_manifest(tmp_path, [entry, copy.deepcopy(entry)])
    with pytest.raises(repos.EvaluationError):
        repos.load_repo_manifest(manifest)


@pytest.mark.ac("AC-2")
def test_load_manifest_rejects_mutable_git_ref(tmp_path: Path) -> None:
    entry = _entry(tmp_path)
    entry.pop("path")
    entry.update(kind="git", url="https://github.com/example/repo", commit="main")
    manifest = _write_manifest(tmp_path, [entry])
    with pytest.raises(repos.EvaluationError):
        repos.load_repo_manifest(manifest)


@pytest.mark.ac("AC-5")
def test_normalize_ruff(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    file = root / "app.py"
    file.write_text("import os\n", encoding="utf-8")
    stdout = json.dumps(
        [
            {
                "filename": str(file),
                "location": {"row": 3, "column": 5},
                "code": "F401",
                "message": "`os` imported but unused",
            }
        ]
    )
    findings = repos.normalize_ruff(stdout, root)
    assert findings == (
        repos.Finding(
            path="app.py",
            line=3,
            column=5,
            code="F401",
            severity="error",
            message="`os` imported but unused",
        ),
    )


@pytest.mark.ac("AC-5")
def test_normalize_ruff_replaces_root_in_message(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    file = root / "app.py"
    file.write_text("import os\n", encoding="utf-8")
    message = f"{root} contains an unused import"
    stdout = json.dumps(
        [
            {
                "filename": str(file),
                "location": {"row": 1, "column": 1},
                "code": "F401",
                "message": message,
            }
        ]
    )
    findings = repos.normalize_ruff(stdout, root)
    assert "<root>" in findings[0].message
    assert str(root) not in findings[0].message


@pytest.mark.ac("AC-5")
def test_normalize_mypy(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    file = root / "app.py"
    file.write_text("value: int = 'x'\n", encoding="utf-8")
    stdout = json.dumps(
        {
            "file": str(file),
            "line": 1,
            "column": 14,
            "message": "Incompatible types in assignment",
            "code": "assignment",
            "severity": "error",
        }
    )
    findings = repos.normalize_mypy(stdout, root)
    assert findings[0].path == "app.py"
    assert findings[0].line == 1
    assert findings[0].column == 14
    assert findings[0].code == "assignment"
    assert findings[0].severity == "error"


@pytest.mark.ac("AC-5")
def test_normalize_strictr() -> None:
    payload = {
        "tiers": [
            {
                "id": "tier1-ruff",
                "diagnostics": [
                    {
                        "path": "src/app.py",
                        "line": 2,
                        "column": 1,
                        "code": "F401",
                        "severity": "error",
                        "message": "`os` imported but unused",
                    }
                ],
            }
        ]
    }
    findings = repos.normalize_strictr(payload, "tier1-ruff")
    assert findings == (
        repos.Finding(
            path="src/app.py",
            line=2,
            column=1,
            code="F401",
            severity="error",
            message="`os` imported but unused",
        ),
    )


@pytest.mark.ac("AC-5")
def test_diff_findings_reports_missing_and_extra() -> None:
    expected = [_finding(code="F401"), _finding(code="E501", line=2)]
    actual = [_finding(code="F401"), _finding(code="B905", line=3)]
    result = repos.diff_findings(expected, actual)
    assert len(result["missing"]) == 1
    assert "E501" in result["missing"][0]
    assert len(result["extra"]) == 1
    assert "B905" in result["extra"][0]


@pytest.mark.ac("AC-5")
def test_diff_findings_reports_severity_and_message() -> None:
    expected = [_finding(code="E501", severity="error", message="line too long")]
    actual = [_finding(code="E501", severity="warning", message="line too long")]
    severity = repos.diff_findings(expected, actual)
    assert len(severity["severity"]) == 1

    expected = [_finding(code="E501", severity="error", message="line too long")]
    actual = [_finding(code="E501", severity="error", message="different")]
    message = repos.diff_findings(expected, actual)
    assert len(message["message"]) == 1


@pytest.mark.ac("AC-5")
def test_diff_findings_reports_duplicates() -> None:
    expected = [_finding(), _finding()]
    actual = [_finding()]
    result = repos.diff_findings(expected, actual)
    assert len(result["duplicate"]) == 1


@pytest.mark.ac("AC-5")
def test_diff_findings_equal_duplicates_are_not_differences() -> None:
    finding = _finding()
    result = repos.diff_findings([finding, finding], [finding, finding])
    assert result["duplicate"] == []
    assert result["missing"] == []
    assert result["extra"] == []


@pytest.mark.ac("AC-6")
def test_compare_truncation_accepts_capped_findings() -> None:
    expected = [_finding(line=line) for line in range(1, 26)]
    actual = expected[:20]
    result = repos.compare_truncation(
        expected,
        actual,
        {"truncated": True, "total_diagnostics": 25},
    )
    assert result["raw_count"] == 25
    assert result["emitted_count"] == 20
    assert result["truncated"] is True
    assert result["total_diagnostics"] == 25
    assert result["mismatches"] == []


@pytest.mark.ac("AC-6")
def test_compare_truncation_rejects_missing_flag() -> None:
    expected = [_finding(line=line) for line in range(1, 26)]
    actual = expected[:20]
    result = repos.compare_truncation(expected, actual, {})
    assert result["mismatches"]


@pytest.mark.ac("AC-7")
def test_summarize_latencies() -> None:
    assert repos.summarize_latencies([10, 20, 30, 40, 50]) == {
        "min": 10,
        "p50": 30,
        "p95": 50,
        "max": 50,
    }


@pytest.mark.ac("AC-8")
def test_render_report_has_required_sections() -> None:
    report = repos.render_report(_result(ok=True))
    for heading in (
        "Clean results",
        "Seeded parity",
        "Latency",
        "Tier latency",
        "Probe timing",
        "Errors",
        "Limitations",
        "Interpretation",
    ):
        assert heading in report
    assert "Windows subset" in report


@pytest.mark.ac("AC-8")
def test_render_report_hides_absolute_paths() -> None:
    result = _result(ok=True)
    result["entries"] = [
        {
            "name": "local",
            "url": None,
            "commit": "abc1234",
            "paths": ["C:\\secret\\app.py"],
            "seed": None,
            "cache_used": True,
            "clean": {},
            "seeded": None,
            "latency_ms": {},
            "errors": [],
        }
    ]
    report = repos.render_report(result)
    assert "C:\\secret" not in report
    assert "<absolute>" in report


@pytest.mark.ac("AC-8")
def test_write_outputs(tmp_path: Path) -> None:
    out = tmp_path / "out"
    repos.write_outputs(_result(ok=True), out)
    assert (out / "report.json").is_file()
    assert (out / "report.md").is_file()
    payload = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1"
    assert "Clean results" in (out / "report.md").read_text(encoding="utf-8")
