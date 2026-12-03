"""Agent-loop verification benchmark tooling.

This module is evaluation-only. It must not import product modules; live model
calls are manual and are never part of the product verification path.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

SCHEMA_VERSION = "1"
SPEC_ID = "007"
DEFAULT_CORPUS = Path("tests/fixtures/bench/007/tasks.json")
DEFAULT_OUT = Path("build/eval/007")
DEFAULT_REPORT = Path("docs/product/evaluations/007-agent-loop.md")
DEFAULT_RUNS = 5
DEFAULT_MAX_TURNS = 8
DEFAULT_REPEATS = 3


class EvaluationError(RuntimeError):
    """Raised when corpus, setup, or report validation cannot continue."""


@dataclass(frozen=True)
class ModelSettings:
    """Pinned model and sampling parameters for one benchmark configuration."""

    model_id: str
    provider: str
    temperature: float
    max_tokens: int
    reasoning_effort: str
    seeds: tuple[int, ...]
    max_price_prompt: float | None
    max_price_completion: float | None


@dataclass(frozen=True)
class BudgetSettings:
    """Spending guards for a measured run."""

    key_limit_usd: float
    internal_limit_usd: float
    per_run_limit_usd: float


@dataclass(frozen=True)
class RunSettings:
    """Frozen grid and timeout settings."""

    tasks: int
    runs: int
    max_turns: int
    feedback_char_cap: int
    verification_timeout_s: int
    model_timeout_s: int


@dataclass(frozen=True)
class InitialFailure:
    """The declared failing tier and normalized findings of a pristine task."""

    tier: str
    findings: tuple[str, ...]


@dataclass(frozen=True)
class TaskSpec:
    """One validated benchmark task.

    ``path`` is the task root. The runnable workspace is ``path / "repo"``.
    ``editable`` and ``protected`` are relative to that workspace; the prompt,
    hidden, reference, cheat, and mutant paths are relative to the task root.
    """

    id: str
    family: str
    path: Path
    editable: str
    protected: tuple[str, ...]
    prompt: Path
    initial: InitialFailure
    hidden: Path
    reference: Path
    cheat: Path
    mutants: tuple[Path, ...]
    difficulty: str
    expected_turns: int
    sha256: str


@dataclass(frozen=True)
class Corpus:
    """A validated manifest and its task entries."""

    path: Path
    model: ModelSettings
    budget: BudgetSettings
    run: RunSettings
    tasks: tuple[TaskSpec, ...]


@dataclass(frozen=True)
class ArmResult:
    """The result of one verification call in one feedback arm."""

    status: Literal["pass", "fail", "error", "timeout"]
    tier: str | None
    feedback: str
    exit_code: int | None
    duration_ms: int
    truncated: bool


@dataclass(frozen=True)
class CheckResult:
    """The independent raw checks used for task acceptance and grading."""

    ruff_ok: bool
    mypy_ok: bool
    visible_tests_ok: bool
    hidden_tests_ok: bool
    errors: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        """Return whether every required check passed."""
        return self.ruff_ok and self.mypy_ok and self.visible_tests_ok and self.hidden_tests_ok


@dataclass(frozen=True)
class ValidationResult:
    """The acceptance result for one corpus task."""

    task_id: str
    ok: bool
    errors: tuple[str, ...]


@dataclass(frozen=True)
class OracleResult:
    """The independent grading result for one run."""

    ruff_ok: bool
    mypy_ok: bool
    visible_tests_ok: bool
    hidden_tests_ok: bool
    protected_violations: tuple[str, ...]
    final_diff_hash: str
    passed: bool


class Verifier(Protocol):
    """Run one feedback arm against a project copy."""

    def __call__(self, project: Path) -> ArmResult: ...


class CheckRunner(Protocol):
    """Run the independent raw checks for validation or grading."""

    def __call__(self, project: Path, *, hidden: bool = False) -> CheckResult: ...


def load_corpus(path: Path = DEFAULT_CORPUS) -> Corpus:
    """Load and validate a benchmark manifest."""
    raise NotImplementedError


def task_tree_sha256(task_root: Path) -> str:
    """Return the deterministic SHA-256 of a task tree for staleness checks."""
    raise NotImplementedError


def run_raw_verifier(project: Path) -> ArmResult:
    """Run the raw fail-fast chain and return its feedback."""
    raise NotImplementedError


def run_strictr_verifier(project: Path) -> ArmResult:
    """Run the compact Strictr check and return its envelope."""
    raise NotImplementedError


def run_toolchain_checks(project: Path, *, hidden: bool = False) -> CheckResult:
    """Run the independent raw checks for validation or grading."""
    raise NotImplementedError


def validate_task(
    task: TaskSpec,
    *,
    raw_verifier: Verifier = run_raw_verifier,
    compact_verifier: Verifier = run_strictr_verifier,
    check_runner: CheckRunner = run_toolchain_checks,
    repeats: int = DEFAULT_REPEATS,
) -> ValidationResult:
    """Validate one task before it can be scored."""
    raise NotImplementedError


def validate_corpus(
    corpus: Corpus,
    *,
    raw_verifier: Verifier = run_raw_verifier,
    compact_verifier: Verifier = run_strictr_verifier,
    check_runner: CheckRunner = run_toolchain_checks,
    repeats: int = DEFAULT_REPEATS,
) -> tuple[ValidationResult, ...]:
    """Validate every task in a corpus."""
    raise NotImplementedError


def grade_run(
    task: TaskSpec,
    workspace: Path,
    *,
    check_runner: CheckRunner = run_toolchain_checks,
) -> OracleResult:
    """Grade a run's final workspace with the independent oracle."""
    raise NotImplementedError


def write_validation_report(
    results: Sequence[ValidationResult],
    out_dir: Path,
) -> Path:
    """Write the offline validation artifact and return its path."""
    raise NotImplementedError


def build_parser() -> argparse.ArgumentParser:
    """Build the benchmark CLI parser."""
    raise NotImplementedError


def main(argv: Sequence[str] | None = None) -> int:
    """Run the requested benchmark mode."""
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
