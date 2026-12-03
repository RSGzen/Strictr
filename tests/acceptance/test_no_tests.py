from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("006")


def _project(tmp_path: Path) -> Path:
    (tmp_path / "app.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n",
        encoding="utf-8",
    )
    (tmp_path / "test_failure.py").write_text(
        "from pathlib import Path\n\n\n"
        "def test_failure() -> None:\n"
        "    Path('sentinel.txt').write_text('ran', encoding='utf-8')\n"
        "    assert False\n",
        encoding="utf-8",
    )
    return tmp_path


def _run(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "strictr", "check", "--json", *args, "."],
        cwd=project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
        check=False,
    )


@pytest.mark.ac("AC-1")
def test_no_tests_process_skips_pytest(tmp_path: Path) -> None:
    project = _project(tmp_path)
    result = _run(project, "--no-tests", "--type-checker", "mypy")
    assert result.returncode == 0
    assert not (project / "sentinel.txt").exists()
    payload = json.loads(result.stdout)
    assert payload["status"] == "pass"
    tier = next(item for item in payload["tiers"] if item["id"] == "tier2-pytest")
    assert tier["status"] == "skipped"
    assert tier["skipped_reason"] == "disabled_by_user"


@pytest.mark.ac("AC-1")
def test_default_process_runs_pytest(tmp_path: Path) -> None:
    project = _project(tmp_path)
    result = _run(project, "--type-checker", "mypy")
    assert result.returncode == 1
    assert (project / "sentinel.txt").exists()
    payload = json.loads(result.stdout)
    assert payload["status"] == "fail"


@pytest.mark.ac("AC-1")
def test_no_tests_static_failure_returns_one(tmp_path: Path) -> None:
    project = _project(tmp_path)
    (project / "ruff_fail.py").write_text("import os\n", encoding="utf-8")
    result = _run(project, "--no-tests", "--type-checker", "mypy")
    assert result.returncode == 1
    assert not (project / "sentinel.txt").exists()
    payload = json.loads(result.stdout)
    assert payload["status"] == "fail"
    tier = next(item for item in payload["tiers"] if item["id"] == "tier1-ruff")
    assert tier["status"] == "fail"


@pytest.mark.ac("AC-1")
def test_no_tests_type_checker_none_returns_zero(tmp_path: Path) -> None:
    project = _project(tmp_path)
    result = _run(project, "--no-tests", "--type-checker", "none")
    assert result.returncode == 0
    assert not (project / "sentinel.txt").exists()
    payload = json.loads(result.stdout)
    assert payload["status"] == "pass"
    types = next(item for item in payload["tiers"] if item["id"] == "tier1-types")
    assert types["status"] == "skipped"
    assert types["skipped_reason"] == "disabled_by_user"


@pytest.mark.ac("AC-1")
def test_no_tests_human_output_mentions_skip(tmp_path: Path) -> None:
    project = _project(tmp_path)
    result = subprocess.run(
        [sys.executable, "-m", "strictr", "check", "--no-tests", "."],
        cwd=project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
        check=False,
    )
    assert result.returncode == 0
    assert not (project / "sentinel.txt").exists()
    assert "disabled_by_user" in result.stdout
    assert "tier2-pytest" in result.stdout
