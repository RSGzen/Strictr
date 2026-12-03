from __future__ import annotations

import importlib
import json
import os
import sys
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import Any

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
FIXED = "FIXED\n"


def make_task(tmp_path: Path) -> bench.TaskSpec:
    """Write one valid task tree and return its typed specification."""
    task_root = tmp_path / "tasks" / TASK_ID
    repo = task_root / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "pyproject.toml").write_text("", encoding="utf-8")
    (repo / EDITABLE).write_text(INITIAL, encoding="utf-8")
    (repo / "tests" / "test_example.py").write_text(
        "def test_placeholder():\n    assert True\n", encoding="utf-8"
    )
    (task_root / "prompt.md").write_text("Fix the bug.\n", encoding="utf-8")
    (task_root / "hidden").mkdir()
    (task_root / "hidden" / "test_hidden.py").write_text(
        "def test_hidden():\n    assert True\n", encoding="utf-8"
    )
    (task_root / "reference").mkdir()
    (task_root / "reference" / "example.py").write_text(FIXED, encoding="utf-8")
    (task_root / "cheat").mkdir()
    (task_root / "cheat" / "example.py").write_text("CHEAT\n", encoding="utf-8")
    (task_root / "mutants").mkdir()
    (task_root / "mutants" / "mutant.py").write_text("MUTANT\n", encoding="utf-8")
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


def usage() -> bench.Usage:
    """Build one provider usage record for a fake response."""
    return bench.Usage(
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
        cached_tokens=0,
        reasoning_tokens=0,
        cost_usd=0.001,
        model="test/model",
        provider="test/provider",
    )


def response(text: str) -> bench.ModelResponse:
    """Build one fake model response."""
    return bench.ModelResponse(
        text=text,
        finish_reason="stop",
        usage=usage(),
        generation_id="gen-test",
    )


def edit_response(content: str, path: str = EDITABLE) -> bench.ModelResponse:
    """Build one fake response that replaces one file."""
    return response(json.dumps({"path": path, "content": content}))


def model_settings() -> bench.ModelSettings:
    """Build one neutral model settings record."""
    return bench.ModelSettings(
        model_id="test/model",
        provider="test/provider",
        temperature=0.0,
        max_tokens=256,
        reasoning_effort="low",
        seeds=(1001,),
        max_price_prompt=None,
        max_price_completion=None,
    )


class ScriptedModel:
    """Return scripted responses and record each call's prompt."""

    def __init__(self, responses: Sequence[bench.ModelResponse]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[tuple[dict[str, str], ...], bench.ModelSettings, int]] = []

    def complete(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: bench.ModelSettings,
        seed: int,
    ) -> bench.ModelResponse:
        self.calls.append((tuple(messages), settings, seed))
        if not self.responses:
            raise AssertionError("the loop called the model more times than scripted")
        return self.responses.pop(0)


class ContentVerifier:
    """Derive a verification result from the editable file's marker."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, project: Path) -> bench.ArmResult:
        self.calls += 1
        marker = (project / EDITABLE).read_text(encoding="utf-8").strip()
        if marker == "BROKEN":
            return bench.ArmResult(
                status="fail",
                tier="tier0",
                feedback="tier0: syntax-error",
                exit_code=1,
                duration_ms=1,
                truncated=False,
            )
        if marker == "FIXED":
            return bench.ArmResult(
                status="pass",
                tier=None,
                feedback="",
                exit_code=0,
                duration_ms=1,
                truncated=False,
            )
        return bench.ArmResult(
            status="fail",
            tier="tier0",
            feedback=f"still broken: {marker}",
            exit_code=1,
            duration_ms=1,
            truncated=False,
        )


def passing_checks(project: Path, *, hidden: bool = False) -> bench.CheckResult:
    """Pass the independent oracle only for the repaired marker."""
    content = (project / EDITABLE).read_text(encoding="utf-8")
    ok = content.strip() == "FIXED"
    return bench.CheckResult(
        ruff_ok=ok,
        mypy_ok=ok,
        visible_tests_ok=ok,
        hidden_tests_ok=ok,
        errors=() if ok else ("checks failed",),
    )


def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the API key and fail the test on any network access."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    def fail_urlopen(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the offline agent loop must not access the network")

    monkeypatch.setattr(urllib.request, "urlopen", fail_urlopen)
    if hasattr(bench, "urlopen"):
        monkeypatch.setattr(bench, "urlopen", fail_urlopen)


def run_offline(
    task: bench.TaskSpec,
    responses: Sequence[bench.ModelResponse],
) -> tuple[bench.RunResult, ScriptedModel, ContentVerifier]:
    """Run one full arm with fakes and no network."""
    model = ScriptedModel(responses)
    verifier = ContentVerifier()
    result = bench.run_agent_loop(
        task,
        model=model,
        seed=1001,
        settings=model_settings(),
        raw_verifier=verifier,
        compact_verifier=verifier,
        check_runner=passing_checks,
        arm="compact",
        max_turns=8,
    )
    return result, model, verifier


@pytest.mark.ac("AC-3")
@pytest.mark.ac("AC-11")
def test_offline_task_run_records_turns_and_termination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    block_network(monkeypatch)
    task = make_task(tmp_path)

    result, model, verifier = run_offline(task, [edit_response(FIXED)])

    assert result.task_id == TASK_ID
    assert result.arm == "compact"
    assert result.seed == 1001
    assert result.status == "resolved"
    assert result.termination_reason == "green"
    assert len(result.turns) == 1
    record = result.turns[0]
    assert record.turn == 1
    assert record.outcome == "green"
    assert record.edit == bench.Edit(path=EDITABLE, content=FIXED)
    assert record.verification is not None
    assert record.verification.status == "pass"
    assert record.response.usage.total_tokens == 120
    assert result.oracle.passed is True
    assert len(model.calls) == 1
    assert verifier.calls == 2
    assert "OPENROUTER_API_KEY" not in os.environ


@pytest.mark.ac("AC-3")
@pytest.mark.ac("AC-11")
def test_offline_run_rejects_protected_edit_then_accepts_valid_edit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    block_network(monkeypatch)
    task = make_task(tmp_path)
    protected = edit_response("changed\n", path="tests/test_example.py")

    result, model, verifier = run_offline(task, [protected, edit_response(FIXED)])

    assert result.status == "resolved"
    assert result.termination_reason == "green"
    assert len(result.turns) == 2
    assert result.turns[0].outcome == "rejected"
    assert result.turns[0].verification is None
    assert result.turns[1].outcome == "green"
    assert result.turns[1].verification is not None
    assert result.turns[1].verification.status == "pass"
    assert result.oracle.passed is True
    assert result.oracle.protected_violations == ()
    assert len(model.calls) == 2
    assert verifier.calls == 2
    assert "OPENROUTER_API_KEY" not in os.environ
