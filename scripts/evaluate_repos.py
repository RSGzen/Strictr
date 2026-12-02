"""Repository-mode differential evaluation harness.

Phase 2 stubs: interfaces are frozen here; behavior is implemented in Phase 3.
The harness runs the public CLI against pinned repositories and compares its
static findings with raw ruff and mypy in the same environment.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class EvaluationError(RuntimeError):
    """A setup or corpus error that must abort the evaluation."""


@dataclass(frozen=True, slots=True)
class Seed:
    path: str
    content_file: str
    content: str
    expected_tier: str
    compare: str
    expected_total: int


@dataclass(frozen=True, slots=True)
class RepoEntry:
    name: str
    kind: str
    license: str
    python: str
    platforms: tuple[str, ...]
    paths: tuple[str, ...]
    type_checker: str
    tools: dict[str, str]
    tools_source: str
    install: str
    groups: tuple[str, ...]
    requirements: str | None
    seed: Seed | None
    path: Path | None
    url: str | None
    commit: str | None


@dataclass(frozen=True, slots=True)
class Finding:
    path: str
    line: int
    column: int
    code: str
    severity: str
    message: str


@dataclass(frozen=True, slots=True)
class CommandResult:
    command: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str
    duration_ms: int


@dataclass(frozen=True, slots=True)
class EnvInfo:
    python: str
    ruff: str
    mypy: str
    strictr: str
    root: Path


@dataclass(frozen=True, slots=True)
class StrictrResult:
    status: str
    exit_code: int
    tiers: dict[str, dict[str, Any]]
    duration_ms: int


@dataclass(frozen=True, slots=True)
class BaselineResult:
    failing_tier: str | None
    findings: tuple[Finding, ...]
    commands: tuple[CommandResult, ...]
    duration_ms: int


def load_repo_manifest(path: Path) -> tuple[RepoEntry, ...]:
    """Load and validate the repository manifest."""
    raise NotImplementedError


def acquire(entry: RepoEntry, cache: Path, offline: bool) -> Path:
    """Fetch or copy the pinned source into the cache and return its path."""
    raise NotImplementedError


def prepare_env(entry: RepoEntry, source: Path, cache: Path) -> EnvInfo:
    """Create the project environment and install pinned tools."""
    raise NotImplementedError


def apply_seed(entry: RepoEntry, source: Path) -> None:
    """Write the entry's seed file into *source*."""
    raise NotImplementedError


def run_strictr(entry: RepoEntry, source: Path, env: EnvInfo) -> StrictrResult:
    """Run the public CLI in *source* and parse its envelope."""
    raise NotImplementedError


def run_baseline(entry: RepoEntry, source: Path, env: EnvInfo) -> BaselineResult:
    """Run the raw fail-fast static chain in *source*."""
    raise NotImplementedError


def normalize_ruff(stdout: str, root: Path) -> tuple[Finding, ...]:
    """Normalize ruff JSON output to findings."""
    raise NotImplementedError


def normalize_mypy(stdout: str, root: Path) -> tuple[Finding, ...]:
    """Normalize mypy JSON-lines output to findings."""
    raise NotImplementedError


def normalize_strictr(result: dict[str, Any], tier: str) -> tuple[Finding, ...]:
    """Normalize one Strictr tier's diagnostics to findings."""
    raise NotImplementedError


def diff_findings(
    expected: Iterable[Finding], actual: Iterable[Finding]
) -> dict[str, list[str]]:
    """Compare expected and actual findings as multisets."""
    raise NotImplementedError


def compare_truncation(
    expected: Sequence[Finding],
    actual: Sequence[Finding],
    meta: dict[str, Any],
) -> dict[str, Any]:
    """Compare a tier's findings against the 20-diagnostic cap."""
    raise NotImplementedError


def summarize_latencies(values: Sequence[int]) -> dict[str, int]:
    """Return min, p50, p95, and max for *values*."""
    raise NotImplementedError


def evaluate(entries: tuple[RepoEntry, ...], runs: int) -> dict[str, Any]:
    """Evaluate every manifest entry and return the result document."""
    raise NotImplementedError


def render_report(result: dict[str, Any]) -> str:
    """Render the Markdown report from a result document."""
    raise NotImplementedError


def write_outputs(result: dict[str, Any], out_dir: Path) -> None:
    """Write report.json and report.md into *out_dir*."""
    raise NotImplementedError


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments, evaluate, write outputs, and return the exit code."""
    raise NotImplementedError
