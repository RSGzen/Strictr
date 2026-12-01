"""Offline evaluation harness for Strictr.

The harness runs the public ``strictr check --json`` CLI and the raw tool chain
over a committed fixture corpus. It measures parity, false passes, and cold
wall-clock latency, then writes a machine-readable result and a Markdown report.
It is repository tooling and must not import product modules.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

type StaticKey = tuple[str, int, int, str, str]


class EvaluationError(RuntimeError):
    """Raised when the evaluation cannot produce trustworthy evidence."""


@dataclass(frozen=True, slots=True)
class CorpusEntry:
    """One fixture and its expected outcome."""

    name: str
    path: Path
    expected: str
    compare: str


@dataclass(frozen=True, slots=True)
class CommandResult:
    """One captured subprocess result."""

    command: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str
    duration_ms: int


@dataclass(frozen=True, slots=True)
class StrictrResult:
    """The Strictr envelope fields the harness needs."""

    status: str
    exit_code: int
    files_checked: int
    tiers: dict[str, dict[str, Any]]
    duration_ms: int


@dataclass(frozen=True, slots=True)
class BaselineResult:
    """The raw tool-chain outcome and normalized evidence."""

    failing_tier: str | None
    commands: tuple[CommandResult, ...]
    static_keys: tuple[StaticKey, ...]
    failing_tests: frozenset[str]
    duration_ms: int


def load_corpus(path: Path) -> tuple[CorpusEntry, ...]:
    """Load and validate the corpus manifest."""
    raise NotImplementedError


def preflight() -> dict[str, str]:
    """Verify the required tools and return their versions."""
    raise NotImplementedError


def copy_fixture(source: Path, destination: Path) -> None:
    """Copy a fixture to a fresh directory, omitting project caches."""
    raise NotImplementedError


def parse_strictr_output(stdout: str, exit_code: int) -> StrictrResult:
    """Parse and validate one Strictr JSON envelope."""
    raise NotImplementedError


def run_strictr(project: Path) -> StrictrResult:
    """Run the public Strictr CLI from *project* and parse the envelope."""
    raise NotImplementedError


def run_baseline(entry: CorpusEntry, project: Path, junit_path: Path) -> BaselineResult:
    """Run the fail-fast raw tool chain for *entry*."""
    raise NotImplementedError


def normalize_strictr_static(result: StrictrResult, tier: str) -> tuple[StaticKey, ...]:
    """Return Strictr's static keys for *tier*."""
    raise NotImplementedError


def normalize_ruff(stdout: str, root: Path) -> tuple[StaticKey, ...]:
    """Normalize raw ruff JSON to static keys."""
    raise NotImplementedError


def normalize_mypy(stdout: str, root: Path) -> tuple[StaticKey, ...]:
    """Normalize raw mypy JSON Lines to static keys."""
    raise NotImplementedError


def normalize_pytest_junit(xml_path: Path, root: Path) -> frozenset[str]:
    """Return failing test node IDs from a JUnit XML file."""
    raise NotImplementedError


def diff_keys(expected: Iterable[StaticKey], actual: Iterable[StaticKey]) -> dict[str, list[str]]:
    """Return missing, extra, and severity-different static keys."""
    raise NotImplementedError


def classify(
    entry: CorpusEntry, strictr: StrictrResult, baseline: BaselineResult
) -> tuple[str, ...]:
    """Return human-readable mismatches for one fixture."""
    raise NotImplementedError


def summarize_latencies(values: Sequence[int]) -> dict[str, int]:
    """Return min, p50, p95, and max for *values*."""
    raise NotImplementedError


def render_report(result: dict[str, Any]) -> str:
    """Render the Markdown report from a result mapping."""
    raise NotImplementedError


def evaluate(corpus: tuple[CorpusEntry, ...], runs: int) -> dict[str, Any]:
    """Evaluate *corpus* and return the result mapping."""
    raise NotImplementedError


def write_outputs(result: dict[str, Any], out_dir: Path) -> None:
    """Write report.json and report.md to *out_dir*."""
    raise NotImplementedError


def main(argv: Sequence[str] | None = None) -> int:
    """Run the harness CLI and return its exit code."""
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
