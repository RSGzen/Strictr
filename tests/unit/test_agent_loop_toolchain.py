from __future__ import annotations

import importlib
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

FAILING_TEST = """\
from src.example import add


def test_add() -> None:
    assert add(1, 2) == 4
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

PASSING_HIDDEN_TEST = """\
from src.example import add


def test_add_from_hidden() -> None:
    assert add(2, 3) == 5
"""

FAILING_HIDDEN_TEST = """\
from src.example import add


def test_add_from_hidden() -> None:
    assert add(2, 3) == 6
"""

HIDDEN_PREFIX = "test_007_hidden_"

MYPY_MARKER = """\
from pathlib import Path

Path("mypy-ran").write_text("", encoding="utf-8")
raise SystemExit(0)
"""

PYTEST_MARKER = """\
from pathlib import Path

Path("pytest-ran").write_text("", encoding="utf-8")
"""


def write_project(
    root: Path,
    source: str,
    test_source: str = PASSING_TEST,
    *,
    hidden_test_source: str | None = None,
) -> Path:
    """Write one minimal real project and return its root."""
    (root / "src").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "src" / "__init__.py").write_text("", encoding="utf-8")
    (root / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text(CONFIG, encoding="utf-8")
    (root / "src" / "example.py").write_text(source, encoding="utf-8")
    (root / "tests" / "test_example.py").write_text(test_source, encoding="utf-8")
    if hidden_test_source is not None:
        # The blueprint injects hidden tests under tests/ with this prefix.
        (root / "tests" / f"{HIDDEN_PREFIX}example.py").write_text(
            hidden_test_source, encoding="utf-8"
        )
    return root


def write_mypy_marker(project: Path) -> None:
    """Shadow mypy with a local module that records that it ran."""
    (project / "mypy").mkdir()
    (project / "mypy" / "__init__.py").write_text("", encoding="utf-8")
    (project / "mypy" / "__main__.py").write_text(MYPY_MARKER, encoding="utf-8")


def write_pytest_marker(project: Path) -> None:
    """Record that pytest ran even when an earlier tier failed."""
    (project / "conftest.py").write_text(PYTEST_MARKER, encoding="utf-8")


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


@pytest.mark.ac("AC-2")
@pytest.mark.ac("AC-7")
def test_clean_project_passes_every_visible_check(tmp_path: Path) -> None:
    project = write_project(tmp_path / "clean", CLEAN_SOURCE)

    result = bench.run_toolchain_checks(project)

    assert (
        result.ruff_ok,
        result.mypy_ok,
        result.visible_tests_ok,
        result.hidden_tests_ok,
    ) == (True, True, True, True)
    assert result.errors == ()
    assert result.passed is True


@pytest.mark.ac("AC-2")
@pytest.mark.ac("AC-7")
def test_clean_project_passes_hidden_checks(tmp_path: Path) -> None:
    project = write_project(
        tmp_path / "clean-hidden",
        CLEAN_SOURCE,
        hidden_test_source=PASSING_HIDDEN_TEST,
    )

    result = bench.run_toolchain_checks(project, hidden=True)

    assert result.visible_tests_ok is True
    assert result.hidden_tests_ok is True
    assert result.passed is True


@pytest.mark.ac("AC-2")
def test_ruff_failure_does_not_stop_mypy_or_pytest(tmp_path: Path) -> None:
    project = write_project(tmp_path / "ruff-error", RUFF_SOURCE)
    write_mypy_marker(project)
    write_pytest_marker(project)

    result = bench.run_toolchain_checks(project)

    assert result.ruff_ok is False
    assert result.mypy_ok is True
    assert result.visible_tests_ok is True
    assert (project / "mypy-ran").is_file()
    assert (project / "pytest-ran").is_file()


@pytest.mark.ac("AC-2")
def test_mypy_failure_does_not_stop_ruff_or_pytest(tmp_path: Path) -> None:
    project = write_project(tmp_path / "type-error", TYPE_SOURCE)
    write_pytest_marker(project)

    result = bench.run_toolchain_checks(project)

    assert result.ruff_ok is True
    assert result.mypy_ok is False
    assert result.visible_tests_ok is True
    assert (project / "pytest-ran").is_file()


@pytest.mark.ac("AC-2")
def test_failing_visible_test_is_recorded(tmp_path: Path) -> None:
    project = write_project(tmp_path / "visible-failure", CLEAN_SOURCE, FAILING_TEST)

    result = bench.run_toolchain_checks(project)

    assert result.ruff_ok is True
    assert result.mypy_ok is True
    assert result.visible_tests_ok is False
    assert result.passed is False


@pytest.mark.ac("AC-2")
@pytest.mark.ac("AC-7")
def test_failing_hidden_test_is_recorded_without_failing_visible(tmp_path: Path) -> None:
    project = write_project(
        tmp_path / "hidden-failure",
        CLEAN_SOURCE,
        hidden_test_source=FAILING_HIDDEN_TEST,
    )

    result = bench.run_toolchain_checks(project, hidden=True)

    assert result.visible_tests_ok is True
    assert result.hidden_tests_ok is False
    assert result.passed is False


@pytest.mark.ac("AC-7")
def test_crashed_tool_is_an_error_not_a_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = write_project(tmp_path / "crashed-ruff", CLEAN_SOURCE)
    fake_bin = tmp_path / "fake-bin"
    write_fake_ruff(fake_bin, exit_code=2, stderr="fake ruff crash")
    monkeypatch.setenv("PATH", f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}")

    result = bench.run_toolchain_checks(project)

    assert result.ruff_ok is False
    assert result.errors
    assert result.passed is False


@pytest.mark.ac("AC-7")
def test_tool_timeout_is_an_error_not_a_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = write_project(tmp_path / "timeout", CLEAN_SOURCE)

    def timeout(*args: Any, **kwargs: Any) -> bench._CommandOutput:
        del args, kwargs
        return bench._CommandOutput(None, "", "command timed out", 1, timed_out=True)

    monkeypatch.setattr(bench, "_run_process", timeout)

    result = bench.run_toolchain_checks(project)

    assert result.passed is False
    assert result.errors


@pytest.mark.ac("AC-2")
@pytest.mark.ac("AC-6")
def test_verifiers_report_matching_normalized_findings_for_pytest_failure(
    tmp_path: Path,
) -> None:
    project = write_project(tmp_path / "findings", CLEAN_SOURCE, FAILING_TEST)

    raw = bench.run_raw_verifier(project)
    compact = bench.run_strictr_verifier(project)

    assert (raw.status, raw.tier) == ("fail", "tier2-pytest")
    assert (compact.status, compact.tier) == ("fail", "tier2-pytest")
    assert raw.findings
    assert compact.findings
    assert bench._normalized_findings(raw.findings) == bench._normalized_findings(compact.findings)


@pytest.mark.ac("AC-2")
@pytest.mark.ac("AC-6")
def test_raw_arm_fails_fast_while_toolchain_runs_every_check(tmp_path: Path) -> None:
    project = write_project(tmp_path / "mixed", MIXED_SOURCE, FAILING_TEST)

    raw = bench.run_raw_verifier(project)
    checks = bench.run_toolchain_checks(project)

    assert (raw.status, raw.tier) == ("fail", "tier1-ruff")
    assert checks.ruff_ok is False
    assert checks.mypy_ok is False
    assert checks.visible_tests_ok is False


@pytest.mark.ac("AC-7")
def test_toolchain_checks_does_not_call_either_verifier(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = write_project(tmp_path / "independent", CLEAN_SOURCE)

    def fail_verifier(_project: Path) -> bench.ArmResult:
        raise AssertionError("toolchain checks must not use an arm verifier")

    monkeypatch.setattr(bench, "run_raw_verifier", fail_verifier)
    monkeypatch.setattr(bench, "run_strictr_verifier", fail_verifier)

    result = bench.run_toolchain_checks(project)

    assert isinstance(result, bench.CheckResult)
    assert result.passed is True
