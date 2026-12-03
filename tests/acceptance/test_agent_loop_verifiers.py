from __future__ import annotations

import importlib
import json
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


@pytest.mark.ac("AC-6")
def test_clean_project_passes_both_arms(tmp_path: Path) -> None:
    project = write_project(tmp_path / "clean", CLEAN_SOURCE)

    raw = bench.run_raw_verifier(project)
    compact = bench.run_strictr_verifier(project)

    assert (raw.status, raw.tier) == ("pass", None)
    assert (compact.status, compact.tier) == ("pass", None)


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
