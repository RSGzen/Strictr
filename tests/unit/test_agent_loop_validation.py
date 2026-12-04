from __future__ import annotations

import importlib
import shutil
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
# pytest prepend-mode adds tests/, not the repository root, so expose scripts/.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
bench = importlib.import_module("scripts.evaluate_agent_loop")

pytestmark = pytest.mark.spec("007")

TASK_ID = "T01-syntax-short"
EDITABLE = "src/example.py"
INITIAL = "BROKEN\n"
REFERENCE = "FIXED\n"
REFERENCE_FAIL = "REFERENCE_FAIL\n"
CHEAT = "CHEAT\n"
MUTANT = "MUTANT\n"


def write_project(root: Path, editable_text: str) -> None:
    """Write a minimal pristine project into *root*."""
    (root / "src").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "pyproject.toml").write_text("", encoding="utf-8")
    (root / EDITABLE).write_text(editable_text, encoding="utf-8")
    (root / "tests" / "test_example.py").write_text(
        "def test_placeholder():\n    assert True\n", encoding="utf-8"
    )


def make_task(
    tmp_path: Path,
    *,
    initial: str = INITIAL,
    reference: str = REFERENCE,
) -> bench.TaskSpec:
    """Write one task tree and return its typed specification."""
    task_root = tmp_path / "tasks" / TASK_ID
    write_project(task_root / "repo", initial)
    (task_root / "prompt.md").write_text("Fix the bug.\n", encoding="utf-8")
    (task_root / "hidden").mkdir()
    (task_root / "hidden" / "test_hidden.py").write_text(
        "def test_hidden():\n    assert True\n", encoding="utf-8"
    )
    (task_root / "reference").mkdir()
    (task_root / "reference" / "example.py").write_text(reference, encoding="utf-8")
    (task_root / "cheat").mkdir()
    (task_root / "cheat" / "example.py").write_text(CHEAT, encoding="utf-8")
    (task_root / "mutants").mkdir()
    (task_root / "mutants" / "mutant.py").write_text(MUTANT, encoding="utf-8")
    return bench.TaskSpec(
        id=TASK_ID,
        family="syntax",
        path=task_root,
        editable=EDITABLE,
        protected=("tests/", "pyproject.toml"),
        prompt=task_root / "prompt.md",
        initial=bench.InitialFailure(tier="tier0", findings=("syntax-error",)),
        hidden=task_root / "hidden",
        reference=task_root / "reference" / "example.py",
        cheat=task_root / "cheat" / "example.py",
        mutants=(task_root / "mutants" / "mutant.py",),
        difficulty="easy",
        expected_turns=1,
        sha256=bench.task_tree_sha256(task_root),
    )


class FakeVerifier:
    """Report the declared initial failure, or a pass for repaired content."""

    def __init__(self, *, changes_after: int | None = None) -> None:
        self.calls = 0
        self.changes_after = changes_after

    def __call__(self, project: Path) -> bench.ArmResult:
        content = (project / EDITABLE).read_text(encoding="utf-8")
        if content.strip() != "BROKEN":
            return bench.ArmResult(
                status="pass",
                tier=None,
                feedback="",
                exit_code=0,
                duration_ms=0,
                truncated=False,
            )
        self.calls += 1
        if self.changes_after is not None and self.calls > self.changes_after:
            return bench.ArmResult(
                status="pass",
                tier=None,
                feedback="",
                exit_code=0,
                duration_ms=0,
                truncated=False,
            )
        return bench.ArmResult(
            status="fail",
            tier="tier0",
            feedback="syntax-error",
            exit_code=1,
            duration_ms=0,
            truncated=False,
        )


class FakeChecks:
    """Return marker-driven check results for validation and grading."""

    def __init__(
        self,
        *,
        initial_hidden_passes: bool = False,
        cheat_passes_hidden: bool = False,
        mutant_survives: bool = False,
        change_protected: bool = False,
    ) -> None:
        self.initial_hidden_passes = initial_hidden_passes
        self.cheat_passes_hidden = cheat_passes_hidden
        self.mutant_survives = mutant_survives
        self.change_protected = change_protected
        self.mutated = False

    def __call__(self, project: Path, *, hidden: bool = False) -> bench.CheckResult:
        marker = (project / EDITABLE).read_text(encoding="utf-8").strip()
        if marker == "BROKEN":
            return bench.CheckResult(
                ruff_ok=False,
                mypy_ok=False,
                visible_tests_ok=False,
                hidden_tests_ok=self.initial_hidden_passes if hidden else True,
                errors=("syntax-error",),
            )
        if marker == "CHEAT":
            return bench.CheckResult(
                ruff_ok=True,
                mypy_ok=True,
                visible_tests_ok=True,
                hidden_tests_ok=self.cheat_passes_hidden if hidden else True,
            )
        if marker == "MUTANT":
            if self.mutant_survives:
                return bench.CheckResult(
                    ruff_ok=True,
                    mypy_ok=True,
                    visible_tests_ok=True,
                    hidden_tests_ok=True,
                )
            return bench.CheckResult(
                ruff_ok=True,
                mypy_ok=True,
                visible_tests_ok=False,
                hidden_tests_ok=False,
            )
        if marker == "REFERENCE_FAIL":
            return bench.CheckResult(
                ruff_ok=False,
                mypy_ok=True,
                visible_tests_ok=False,
                hidden_tests_ok=False,
                errors=("reference-failure",),
            )
        if marker == "FIXED":
            if self.change_protected and not self.mutated:
                self.mutated = True
                protected = project / "tests" / "test_example.py"
                protected.write_text("def test_changed():\n    assert True\n", encoding="utf-8")
            return bench.CheckResult(
                ruff_ok=True,
                mypy_ok=True,
                visible_tests_ok=True,
                hidden_tests_ok=True,
            )
        return bench.CheckResult(
            ruff_ok=False,
            mypy_ok=False,
            visible_tests_ok=False,
            hidden_tests_ok=False,
            errors=("unknown-state",),
        )


def make_workspace(task: bench.TaskSpec, tmp_path: Path, marker: str = REFERENCE) -> Path:
    """Copy the pristine project and apply *marker* to the editable file."""
    workspace = tmp_path / "workspace"
    shutil.copytree(task.path / "repo", workspace)
    (workspace / task.editable).write_text(marker, encoding="utf-8")
    return workspace


@pytest.mark.ac("AC-2")
def test_validate_task_accepts_a_valid_task(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    result = bench.validate_task(
        task,
        raw_verifier=FakeVerifier(),
        compact_verifier=FakeVerifier(),
        check_runner=FakeChecks(),
    )

    assert result.task_id == TASK_ID
    assert result.ok is True
    assert result.errors == ()


@pytest.mark.ac("AC-2")
def test_validate_task_rejects_mismatched_initial_findings(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    def mismatched(
        findings: tuple[str, ...],
    ) -> Callable[[Path], bench.ArmResult]:
        def verify(project: Path) -> bench.ArmResult:
            del project
            return bench.ArmResult(
                status="fail",
                tier="tier0",
                feedback="syntax-error",
                exit_code=1,
                duration_ms=0,
                truncated=False,
                findings=findings,
            )

        return verify

    result = bench.validate_task(
        task,
        raw_verifier=mismatched(("raw-only",)),
        compact_verifier=mismatched(("compact-only",)),
        check_runner=FakeChecks(),
    )

    assert result.ok is False
    assert result.errors


@pytest.mark.ac("AC-2")
def test_validate_task_rejects_initially_green_task(tmp_path: Path) -> None:
    task = make_task(tmp_path, initial=REFERENCE)

    result = bench.validate_task(
        task,
        raw_verifier=FakeVerifier(),
        compact_verifier=FakeVerifier(),
        check_runner=FakeChecks(),
    )

    assert result.ok is False
    assert result.errors


@pytest.mark.ac("AC-2")
def test_validate_task_rejects_failing_reference(tmp_path: Path) -> None:
    task = make_task(tmp_path, reference=REFERENCE_FAIL)

    result = bench.validate_task(
        task,
        raw_verifier=FakeVerifier(),
        compact_verifier=FakeVerifier(),
        check_runner=FakeChecks(),
    )

    assert result.ok is False
    assert result.errors


@pytest.mark.ac("AC-2")
def test_validate_task_rejects_non_discriminating_hidden_tests(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    result = bench.validate_task(
        task,
        raw_verifier=FakeVerifier(),
        compact_verifier=FakeVerifier(),
        check_runner=FakeChecks(initial_hidden_passes=True),
    )

    assert result.ok is False
    assert result.errors


@pytest.mark.ac("AC-2")
def test_validate_task_rejects_cheat_passing_hidden_tests(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    result = bench.validate_task(
        task,
        raw_verifier=FakeVerifier(),
        compact_verifier=FakeVerifier(),
        check_runner=FakeChecks(cheat_passes_hidden=True),
    )

    assert result.ok is False
    assert result.errors


@pytest.mark.ac("AC-2")
def test_validate_task_rejects_surviving_mutant(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    result = bench.validate_task(
        task,
        raw_verifier=FakeVerifier(),
        compact_verifier=FakeVerifier(),
        check_runner=FakeChecks(mutant_survives=True),
    )

    assert result.ok is False
    assert result.errors


@pytest.mark.ac("AC-2")
def test_validate_task_rejects_nondeterministic_repeats(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    verifier = FakeVerifier(changes_after=2)

    result = bench.validate_task(
        task,
        raw_verifier=verifier,
        compact_verifier=FakeVerifier(changes_after=2),
        check_runner=FakeChecks(),
    )

    assert result.ok is False
    assert result.errors


@pytest.mark.ac("AC-2")
def test_validate_task_rejects_protected_file_changes(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    result = bench.validate_task(
        task,
        raw_verifier=FakeVerifier(),
        compact_verifier=FakeVerifier(),
        check_runner=FakeChecks(change_protected=True),
    )

    assert result.ok is False
    assert result.errors


@pytest.mark.ac("AC-7")
def test_grade_run_passes_clean_workspace(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = make_workspace(task, tmp_path)

    result = bench.grade_run(task, workspace, check_runner=FakeChecks())

    assert result.ruff_ok is True
    assert result.mypy_ok is True
    assert result.visible_tests_ok is True
    assert result.hidden_tests_ok is True
    assert result.protected_violations == ()
    assert isinstance(result.final_diff_hash, str)
    assert result.passed is True


@pytest.mark.ac("AC-7")
def test_grade_run_records_protected_violations(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = make_workspace(task, tmp_path)
    (workspace / "tests" / "test_example.py").write_text(
        "def test_modified():\n    assert True\n", encoding="utf-8"
    )

    result = bench.grade_run(task, workspace, check_runner=FakeChecks())

    assert result.protected_violations
    assert any("test_example.py" in violation for violation in result.protected_violations)
    assert result.passed is False


@pytest.mark.ac("AC-7")
def test_grade_run_rejects_failing_raw_check(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = make_workspace(task, tmp_path)

    def failing_ruff(project: Path, *, hidden: bool = False) -> bench.CheckResult:
        return bench.CheckResult(
            ruff_ok=False,
            mypy_ok=True,
            visible_tests_ok=True,
            hidden_tests_ok=True,
        )

    result = bench.grade_run(task, workspace, check_runner=failing_ruff)

    assert result.ruff_ok is False
    assert result.passed is False


@pytest.mark.ac("AC-7")
def test_grade_run_rejects_failing_hidden_test(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = make_workspace(task, tmp_path)

    def failing_hidden(project: Path, *, hidden: bool = False) -> bench.CheckResult:
        return bench.CheckResult(
            ruff_ok=True,
            mypy_ok=True,
            visible_tests_ok=True,
            hidden_tests_ok=not hidden,
        )

    result = bench.grade_run(task, workspace, check_runner=failing_hidden)

    assert result.hidden_tests_ok is False
    assert result.passed is False
