from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
# pytest prepend-mode adds tests/, not the repository root, so expose scripts/.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
bench = importlib.import_module("scripts.evaluate_agent_loop")

pytestmark = pytest.mark.spec("007")

CONFIG = """\
[project]
name = "sample"
version = "0.0.0"
requires-python = ">=3.12"
dependencies = []

[tool.mypy]
strict = true
python_version = "3.12"
"""

CLEAN_SOURCE = """\
def add(a: int, b: int) -> int:
    return a + b
"""

PASSING_TEST = """\
from src.example import add


def test_add() -> None:
    assert add(1, 2) == 3
"""

RUFF_SOURCE = """\
import os


def add(a: int, b: int) -> int:
    return a + b
"""

TYPE_SOURCE = """\
def add(a: int, b: int) -> int:
    return a + b


def bad() -> int:
    return add(1, "2")
"""

MIXED_SOURCE = """\
import os


def add(a: int, b: int) -> int:
    return a + b


def bad() -> int:
    return add(1, "2")
"""

FAILING_TEST = """\
from src.example import add


def test_add() -> None:
    assert add(1, 2) == 4
"""


def write_project(root: Path, source: str, test_source: str = PASSING_TEST) -> Path:
    """Write one minimal project and return its root."""
    (root / "src").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "src" / "__init__.py").write_text("", encoding="utf-8")
    (root / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text(CONFIG, encoding="utf-8")
    (root / "src" / "example.py").write_text(source, encoding="utf-8")
    (root / "tests" / "test_example.py").write_text(test_source, encoding="utf-8")
    return root


def envelope(result: bench.ArmResult) -> dict[str, Any]:
    """Parse a compact arm's JSON feedback."""
    payload = json.loads(result.feedback)
    assert isinstance(payload, dict)
    return payload


def tier(envelope_payload: dict[str, Any], tier_id: str) -> dict[str, Any]:
    """Return one tier object from a Strictr envelope."""
    match = [item for item in envelope_payload["tiers"] if item["id"] == tier_id]
    assert len(match) == 1
    return match[0]


def pass_tier(tier_id: str, name: str, tool: dict[str, str] | None) -> dict[str, Any]:
    """Build one passing tier record for the fake Strictr envelope."""
    return {
        "id": tier_id,
        "name": name,
        "status": "pass",
        "tool": tool,
        "duration_ms": 0,
        "diagnostics": [],
        "skipped_reason": None,
        "meta": {},
    }


def pass_envelope() -> dict[str, Any]:
    """Build one schema-valid passing Strictr envelope."""
    return {
        "schema_version": "1",
        "tool": {"name": "strictr", "version": "test"},
        "status": "pass",
        "scope": {
            "root": ".",
            "targets": ["."],
            "files_checked": 1,
            "files_skipped": 0,
            "tests_collected": 0,
            "tests_run": 0,
            "tests_skipped": 0,
        },
        "tiers": [
            pass_tier("tier0", "syntax", None),
            pass_tier("tier1-ruff", "lint", {"name": "ruff", "version": "test"}),
            pass_tier("tier1-types", "types", {"name": "mypy", "version": "test"}),
            pass_tier("tier2-pytest", "tests", {"name": "pytest", "version": "test"}),
        ],
        "timings": {"total_ms": 1},
        "environment": {"python": "3.12", "platform": "test", "root": "."},
        "trust": {
            "sandboxed": False,
            "warning": "Local execution; not a security boundary.",
        },
        "warnings": [],
    }


def write_fake_ruff(directory: Path, *, exit_code: int, stderr: str) -> None:
    """Write a fake ruff executable that fails without running a real tool."""
    directory.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        (directory / "ruff.cmd").write_text(
            f"@echo off\r\necho {stderr} 1>&2\r\nexit /b {exit_code}\r\n",
            encoding="utf-8",
            newline="",
        )
        return
    executable = directory / "ruff"
    executable.write_text(f"#!/bin/sh\necho {stderr} >&2\nexit {exit_code}\n", encoding="utf-8")
    executable.chmod(0o755)


@pytest.mark.ac("AC-6")
def test_clean_project_passes_both_arms(tmp_path: Path) -> None:
    project = write_project(tmp_path / "clean", CLEAN_SOURCE)

    raw = bench.run_raw_verifier(project)
    compact = bench.run_strictr_verifier(project)

    assert (raw.status, raw.tier) == ("pass", None)
    assert (compact.status, compact.tier) == ("pass", None)
    assert raw.findings == ()
    assert compact.findings == ()


@pytest.mark.ac("AC-6")
def test_ruff_error_fails_both_arms_at_the_lint_tier(tmp_path: Path) -> None:
    project = write_project(tmp_path / "ruff", RUFF_SOURCE)

    raw = bench.run_raw_verifier(project)
    compact = bench.run_strictr_verifier(project)

    assert (raw.status, raw.tier) == ("fail", "tier1-ruff")
    assert (compact.status, compact.tier) == ("fail", "tier1-ruff")


@pytest.mark.ac("AC-6")
def test_type_error_fails_both_arms_at_the_type_tier(tmp_path: Path) -> None:
    project = write_project(tmp_path / "type", TYPE_SOURCE)

    raw = bench.run_raw_verifier(project)
    compact = bench.run_strictr_verifier(project)

    assert (raw.status, raw.tier) == ("fail", "tier1-types")
    assert (compact.status, compact.tier) == ("fail", "tier1-types")


@pytest.mark.ac("AC-6")
def test_test_failure_fails_both_arms_at_the_pytest_tier(tmp_path: Path) -> None:
    project = write_project(tmp_path / "test", CLEAN_SOURCE, FAILING_TEST)

    raw = bench.run_raw_verifier(project)
    compact = bench.run_strictr_verifier(project)

    assert (raw.status, raw.tier) == ("fail", "tier2-pytest")
    assert (compact.status, compact.tier) == ("fail", "tier2-pytest")


@pytest.mark.ac("AC-6")
def test_raw_feedback_carries_the_finding(tmp_path: Path) -> None:
    project = write_project(tmp_path / "raw-feedback", RUFF_SOURCE)

    raw = bench.run_raw_verifier(project)

    assert "F401" in raw.feedback


@pytest.mark.ac("AC-6")
def test_compact_feedback_is_a_valid_envelope(tmp_path: Path) -> None:
    project = write_project(tmp_path / "compact-feedback", RUFF_SOURCE)

    compact = bench.run_strictr_verifier(project)
    payload = envelope(compact)

    assert payload["schema_version"] == "1"
    assert payload["status"] == "fail"
    assert tier(payload, "tier1-ruff")["status"] == "fail"


@pytest.mark.ac("AC-6")
def test_strictr_arm_selects_mypy(tmp_path: Path) -> None:
    project = write_project(tmp_path / "mypy-tool", TYPE_SOURCE)

    compact = bench.run_strictr_verifier(project)
    payload = envelope(compact)

    assert tier(payload, "tier1-types")["tool"]["name"] == "mypy"


@pytest.mark.ac("AC-6")
def test_raw_chain_stops_after_ruff_failure(tmp_path: Path) -> None:
    project = write_project(tmp_path / "fail-fast", MIXED_SOURCE)

    raw = bench.run_raw_verifier(project)

    assert (raw.status, raw.tier) == ("fail", "tier1-ruff")
    assert "F401" in raw.feedback
    assert "arg-type" not in raw.feedback


@pytest.mark.ac("AC-6")
def test_raw_chain_does_not_run_later_tiers_after_ruff_failure(tmp_path: Path) -> None:
    project = write_project(tmp_path / "fail-fast-markers", MIXED_SOURCE)
    (project / "mypy").mkdir()
    (project / "mypy" / "__init__.py").write_text(
        "import sys\n"
        "from pathlib import Path\n\n"
        'if "--version" not in sys.argv:\n'
        '    Path("mypy-ran").write_text("", encoding="utf-8")\n',
        encoding="utf-8",
    )
    (project / "mypy" / "__main__.py").write_text(
        'import sys\n\nif "--version" in sys.argv:\n    print("mypy 0.0.0")\nraise SystemExit(0)\n',
        encoding="utf-8",
    )
    (project / "conftest.py").write_text(
        "import sys\n"
        "from pathlib import Path\n\n"
        'if "--version" not in sys.argv:\n'
        '    Path("pytest-ran").write_text("", encoding="utf-8")\n',
        encoding="utf-8",
    )

    raw = bench.run_raw_verifier(project)

    assert (raw.status, raw.tier) == ("fail", "tier1-ruff")
    assert not (project / "mypy-ran").exists()
    assert not (project / "pytest-ran").exists()


@pytest.mark.ac("AC-6")
def test_strictr_arm_runs_the_exact_command_from_the_project_root(tmp_path: Path) -> None:
    """Use a fake strictr module so the invoked argv and cwd are observable."""
    project = write_project(tmp_path / "strictr-command", CLEAN_SOURCE)
    (project / "strictr.py").write_text(
        "import json\n"
        "import os\n"
        "import sys\n"
        "from pathlib import Path\n\n"
        "Path('strictr-invocation.json').write_text(\n"
        "    json.dumps({'argv': sys.argv[1:], 'cwd': os.getcwd()}),\n"
        "    encoding='utf-8',\n"
        ")\n"
        f"print(json.dumps({pass_envelope()!r}))\n",
        encoding="utf-8",
    )

    compact = bench.run_strictr_verifier(project)

    assert compact.status == "pass"
    invocation = json.loads((project / "strictr-invocation.json").read_text(encoding="utf-8"))
    assert invocation["argv"] == ["check", "--json", "--type-checker", "mypy", "."]
    assert Path(invocation["cwd"]).resolve() == project.resolve()


@pytest.mark.ac("AC-6")
def test_raw_arm_treats_a_crashed_tool_as_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Use a fake ruff executable because a real 120-second timeout is too slow."""
    project = write_project(tmp_path / "raw-crash", CLEAN_SOURCE)
    fake_bin = tmp_path / "fake-bin"
    write_fake_ruff(fake_bin, exit_code=2, stderr="fake ruff crash")
    monkeypatch.setenv("PATH", f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}")

    raw = bench.run_raw_verifier(project)

    assert raw.status == "error"
    assert raw.exit_code == 2
    assert "fake ruff crash" in raw.feedback


@pytest.mark.ac("AC-6")
def test_compact_arm_treats_invalid_json_as_error(tmp_path: Path) -> None:
    """Use a fake strictr module to exercise the invalid-output crash path."""
    project = write_project(tmp_path / "compact-invalid-json", CLEAN_SOURCE)
    (project / "strictr.py").write_text("print('not a strictr envelope')\n", encoding="utf-8")

    compact = bench.run_strictr_verifier(project)

    assert compact.status == "error"
