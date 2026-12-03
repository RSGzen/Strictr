from __future__ import annotations

import json
from pathlib import Path

import pytest

import strictr.app as app
from strictr.cli import main
from strictr.core.models import (
    CheckContext,
    CheckResult,
    Environment,
    Scope,
    TierResult,
    Timings,
    ToolInfo,
    ToolResult,
)
from strictr.core.pipeline import run_pipeline
from strictr.tiers.pytest_tier import PytestTier

pytestmark = pytest.mark.spec("006")


class ExplodingRunner:
    """A runner that fails the test if the pytest tier touches it."""

    def run(self, command: tuple[str, ...], *, cwd: Path, timeout: float) -> ToolResult:
        raise AssertionError("pytest was invoked")


class PassTier:
    id = "tier0"
    name = "syntax"

    def run(self, context: CheckContext) -> TierResult:
        return TierResult(id=self.id, name=self.name, status="pass")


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


@pytest.mark.ac("AC-1")
def test_no_tests_flag_sets_context(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = _project(tmp_path)
    captured: list[CheckContext] = []

    def fake_pipeline(
        tiers: object,
        context: CheckContext,
        scope: Scope,
        *,
        initial_warnings: object = (),
    ) -> CheckResult:
        captured.append(context)
        return CheckResult(
            tool=ToolInfo(name="strictr", version="0.0.0"),
            status="pass",
            scope=scope,
            tiers=(),
            timings=Timings(0),
            environment=Environment(python="3.12", platform="linux", root="."),
        )

    monkeypatch.setattr(app, "run_pipeline", fake_pipeline)
    monkeypatch.chdir(project)
    app.run_check(["."], run_tests=False)
    assert captured[0].run_tests is False


@pytest.mark.ac("AC-1")
def test_pytest_tier_disabled_returns_skip(tmp_path: Path) -> None:
    context = CheckContext(root=tmp_path, targets=(), files=(), run_tests=False)
    result = PytestTier(ExplodingRunner()).run(context)
    assert result.status == "skipped"
    assert result.skipped_reason == "disabled_by_user"
    assert result.meta.get("disabled") is True


@pytest.mark.ac("AC-1")
def test_pipeline_disabled_tests_is_pass(tmp_path: Path) -> None:
    context = CheckContext(root=tmp_path, targets=(), files=(), run_tests=False)
    result = run_pipeline(
        (PassTier(), PytestTier(ExplodingRunner())),
        context,
        Scope(root=".", targets=()),
    )
    assert result.status == "pass"
    tier = result.tiers[-1]
    assert tier.status == "skipped"
    assert tier.skipped_reason == "disabled_by_user"


@pytest.mark.ac("AC-1")
def test_no_tests_cli_skips_failing_test(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _project(tmp_path)
    monkeypatch.chdir(project)
    code = main(["check", "--json", "--no-tests", "--type-checker", "mypy", "."])
    captured = capsys.readouterr()
    assert code == 0
    assert not (project / "sentinel.txt").exists()
    payload = json.loads(captured.out)
    assert payload["status"] == "pass"
    tier = next(item for item in payload["tiers"] if item["id"] == "tier2-pytest")
    assert tier["status"] == "skipped"
    assert tier["skipped_reason"] == "disabled_by_user"


@pytest.mark.ac("AC-1")
def test_default_still_runs_tests(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _project(tmp_path)
    monkeypatch.chdir(project)
    code = main(["check", "--json", "--type-checker", "mypy", "."])
    captured = capsys.readouterr()
    assert code == 1
    assert (project / "sentinel.txt").exists()
    payload = json.loads(captured.out)
    assert payload["status"] == "fail"


@pytest.mark.ac("AC-1")
def test_no_tests_missing_checker_exit_two(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = CheckResult(
        tool=ToolInfo(name="strictr", version="0.0.0"),
        status="partial",
        scope=Scope(root=".", targets=()),
        tiers=(
            TierResult(id="tier0", name="syntax", status="pass"),
            TierResult(id="tier1-ruff", name="lint", status="pass"),
            TierResult(
                id="tier1-types",
                name="types",
                status="skipped",
                skipped_reason="no type checker found",
            ),
            TierResult(
                id="tier2-pytest",
                name="tests",
                status="skipped",
                skipped_reason="disabled_by_user",
            ),
        ),
        timings=Timings(0),
        environment=Environment(python="3.12", platform="linux", root="."),
    )
    monkeypatch.setattr("strictr.cli.run_check", lambda *args, **kwargs: result)
    assert main(["check", "--no-tests", "."]) == 2
