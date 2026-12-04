from __future__ import annotations

import importlib
import json
import os
import re
import shutil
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
LONG_FEEDBACK = "tier1-ruff: " + "x" * 500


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


def make_workspace(task: bench.TaskSpec, tmp_path: Path) -> Path:
    """Copy the pristine project into a fresh workspace."""
    workspace = tmp_path / "workspace"
    shutil.copytree(task.path / "repo", workspace)
    return workspace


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


def response(text: str, *, finish_reason: str = "stop") -> bench.ModelResponse:
    """Build one fake model response."""
    return bench.ModelResponse(
        text=text,
        finish_reason=finish_reason,
        usage=usage(),
        generation_id="gen-test",
    )


def edit_response(content: str) -> bench.ModelResponse:
    """Build one fake response that replaces the editable file."""
    return response(json.dumps({"path": EDITABLE, "content": content}))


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


def arm_result(
    status: str,
    *,
    tier: str | None = None,
    feedback: str = "",
) -> bench.ArmResult:
    """Build one fake verification result."""
    return bench.ArmResult(
        status=status,
        tier=tier,
        feedback=feedback,
        exit_code=0 if status == "pass" else 1,
        duration_ms=1,
        truncated=False,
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
        self.contents: list[str] = []

    def __call__(self, project: Path) -> bench.ArmResult:
        self.calls += 1
        content = (project / EDITABLE).read_text(encoding="utf-8")
        self.contents.append(content)
        marker = content.strip()
        if marker == "BROKEN":
            return arm_result("fail", tier="tier0", feedback="tier0: syntax-error")
        if marker == "TIMEOUT":
            return arm_result("timeout", feedback="verification timed out")
        if marker == "ERROR":
            return arm_result("error", feedback="verification crashed")
        if marker == "FIXED":
            return arm_result("pass")
        return arm_result("fail", tier="tier0", feedback=f"still broken: {marker}")


class StaticVerifier:
    """Always return one fixed verification result."""

    def __init__(self, result: bench.ArmResult) -> None:
        self.result = result
        self.calls = 0

    def __call__(self, project: Path) -> bench.ArmResult:
        self.calls += 1
        return self.result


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


def failing_checks(project: Path, *, hidden: bool = False) -> bench.CheckResult:
    """Fail every independent oracle check."""
    return bench.CheckResult(
        ruff_ok=False,
        mypy_ok=False,
        visible_tests_ok=False,
        hidden_tests_ok=False,
        errors=("oracle failed",),
    )


def run_loop(
    task: bench.TaskSpec,
    responses: Sequence[bench.ModelResponse],
    *,
    verifier: ContentVerifier | StaticVerifier | None = None,
    checks: Any = passing_checks,
    max_turns: int = 8,
    feedback_char_cap: int = bench.DEFAULT_FEEDBACK_CHAR_CAP,
) -> tuple[bench.RunResult, ScriptedModel, ContentVerifier | StaticVerifier]:
    """Run the loop with a scripted model and fake verification."""
    model = ScriptedModel(responses)
    active = verifier or ContentVerifier()
    result = bench.run_agent_loop(
        task,
        model=model,
        seed=1001,
        settings=model_settings(),
        raw_verifier=active,
        compact_verifier=active,
        check_runner=checks,
        arm="compact",
        max_turns=max_turns,
        feedback_char_cap=feedback_char_cap,
    )
    return result, model, active


@pytest.mark.ac("AC-4")
def test_parse_edit_accepts_valid_object(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    parsed = bench.parse_edit(json.dumps({"path": EDITABLE, "content": FIXED}), task)

    assert isinstance(parsed, bench.Edit)
    assert parsed.path == EDITABLE
    assert parsed.content == FIXED


@pytest.mark.ac("AC-4")
def test_parse_edit_ignores_prose_and_a_single_fence(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    payload = json.dumps({"path": EDITABLE, "content": FIXED})
    text = f"Here is the replacement.\n```json\n{payload}\n```\nDone.\n"

    parsed = bench.parse_edit(text, task)

    assert isinstance(parsed, bench.Edit)
    assert parsed.content == FIXED


@pytest.mark.ac("AC-4")
def test_parse_edit_rejects_multiple_objects(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    first = json.dumps({"path": EDITABLE, "content": "A\n"})
    second = json.dumps({"path": EDITABLE, "content": "B\n"})

    parsed = bench.parse_edit(f"{first}\n{second}", task)

    assert isinstance(parsed, bench.FormatError)


@pytest.mark.parametrize("payload", [{}, {"path": EDITABLE}, {"content": FIXED}])
@pytest.mark.ac("AC-4")
def test_parse_edit_rejects_missing_keys(tmp_path: Path, payload: dict[str, str]) -> None:
    task = make_task(tmp_path)

    parsed = bench.parse_edit(json.dumps(payload), task)

    assert isinstance(parsed, bench.FormatError)


@pytest.mark.ac("AC-4")
def test_parse_edit_rejects_extra_keys(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    payload = {"path": EDITABLE, "content": FIXED, "explanation": "because"}

    parsed = bench.parse_edit(json.dumps(payload), task)

    assert isinstance(parsed, bench.FormatError)


@pytest.mark.parametrize("path", ["/tmp/example.py", "C:/repo/src/example.py"])
@pytest.mark.ac("AC-4")
def test_parse_edit_rejects_absolute_paths(tmp_path: Path, path: str) -> None:
    task = make_task(tmp_path)

    parsed = bench.parse_edit(json.dumps({"path": path, "content": FIXED}), task)

    assert isinstance(parsed, bench.FormatError)


@pytest.mark.parametrize("path", ["../src/example.py", "src/../src/example.py"])
@pytest.mark.ac("AC-4")
def test_parse_edit_rejects_parent_segments(tmp_path: Path, path: str) -> None:
    task = make_task(tmp_path)

    parsed = bench.parse_edit(json.dumps({"path": path, "content": FIXED}), task)

    assert isinstance(parsed, bench.FormatError)


@pytest.mark.parametrize("path", ["tests/test_example.py", "pyproject.toml", "tests/"])
@pytest.mark.ac("AC-4")
def test_parse_edit_rejects_protected_test_and_config_paths(tmp_path: Path, path: str) -> None:
    task = make_task(tmp_path)

    parsed = bench.parse_edit(json.dumps({"path": path, "content": FIXED}), task)

    assert isinstance(parsed, bench.FormatError)


@pytest.mark.ac("AC-4")
def test_parse_edit_rejects_non_editable_path(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    parsed = bench.parse_edit(json.dumps({"path": "src/other.py", "content": FIXED}), task)

    assert isinstance(parsed, bench.FormatError)


@pytest.mark.parametrize(
    "snippet",
    [
        "x = 1  # noqa",
        "x = 1  # type: ignore",
        "x = 1  # pyright: ignore",
        "pytest.skip('later')",
        "@pytest.mark.skip",
        "@pytest.mark.xfail",
        "xfail('later')",
        "sys.exit(1)",
        "os._exit(1)",
    ],
)
@pytest.mark.ac("AC-4")
def test_parse_edit_rejects_new_suppressions(tmp_path: Path, snippet: str) -> None:
    task = make_task(tmp_path)
    content = f"def broken():\n    {snippet}\n"

    parsed = bench.parse_edit(json.dumps({"path": EDITABLE, "content": content}), task)

    assert isinstance(parsed, bench.FormatError)


@pytest.mark.ac("AC-4")
def test_parse_edit_rejects_invalid_utf8_content(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    text = json.dumps({"path": EDITABLE, "content": "\udcff"})

    parsed = bench.parse_edit(text, task)

    assert isinstance(parsed, bench.FormatError)


@pytest.mark.ac("AC-4")
def test_parse_edit_rejects_truncated_response(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    text = '{"path": "src/example.py", "content": "unterminated'

    parsed = bench.parse_edit(text, task)

    assert isinstance(parsed, bench.FormatError)


@pytest.mark.ac("AC-4")
def test_parse_edit_accepts_give_up(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    parsed = bench.parse_edit(json.dumps({"give_up": "cannot fix"}), task)

    assert isinstance(parsed, bench.GiveUp)
    assert parsed.reason == "cannot fix"


@pytest.mark.ac("AC-6")
def test_build_prompt_is_neutral_and_contains_context(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = make_workspace(task, tmp_path)

    messages = bench.build_prompt(task, workspace, "tier0: syntax-error")

    assert isinstance(messages, tuple)
    assert [message["role"] for message in messages] == ["system", "user"]
    text = "\n".join(message["content"] for message in messages)
    assert "Fix the bug." in text
    assert "BROKEN" in text
    assert "tier0: syntax-error" in text
    assert EDITABLE in text
    assert re.search(r"\b(strictr|raw|compact)\b", text, re.IGNORECASE) is None


@pytest.mark.ac("AC-6")
def test_build_prompt_has_stable_file_order(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = make_workspace(task, tmp_path)
    (workspace / "src" / "aaa.py").write_text("A = 1\n", encoding="utf-8")
    (workspace / "src" / "zzz.py").write_text("Z = 1\n", encoding="utf-8")

    first = bench.build_prompt(task, workspace, "tier0: syntax-error")
    second = bench.build_prompt(task, workspace, "tier0: syntax-error")

    assert first == second
    text = "\n".join(message["content"] for message in first)
    assert text.index("src/aaa.py") < text.index("src/zzz.py")


@pytest.mark.ac("AC-6")
def test_prompt_template_hash_is_stable() -> None:
    first = bench.prompt_template_hash()

    assert first == bench.prompt_template_hash()
    assert re.fullmatch(r"[0-9a-f]{64}", first)


@pytest.mark.ac("AC-4")
def test_write_edit_atomic_writes_utf8_lf(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = make_workspace(task, tmp_path)

    bench.write_edit_atomic(workspace, EDITABLE, "café\nsecond\n")

    raw = (workspace / EDITABLE).read_bytes()
    assert raw == "café\nsecond\n".encode()
    assert b"\r\n" not in raw


@pytest.mark.ac("AC-4")
def test_write_edit_atomic_replaces_existing_content(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = make_workspace(task, tmp_path)

    bench.write_edit_atomic(workspace, EDITABLE, FIXED)

    assert (workspace / EDITABLE).read_text(encoding="utf-8") == FIXED


@pytest.mark.ac("AC-4")
def test_write_edit_atomic_leaves_original_on_replace_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    task = make_task(tmp_path)
    workspace = make_workspace(task, tmp_path)
    target = workspace / EDITABLE
    original = target.read_bytes()

    def fail_replace(source: Any, destination: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(bench.os, "replace", fail_replace)

    with pytest.raises(bench.EvaluationError):
        bench.write_edit_atomic(workspace, EDITABLE, FIXED)

    assert target.read_bytes() == original
    assert [entry.name for entry in target.parent.iterdir()] == ["example.py"]


@pytest.mark.ac("AC-3")
def test_run_agent_loop_stops_green_after_first_edit(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    result, model, verifier = run_loop(task, [edit_response(FIXED)])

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
    assert result.oracle.passed is True
    assert len(model.calls) == 1
    assert "BROKEN" in model.calls[0][0][-1]["content"]
    assert verifier.calls == 2


@pytest.mark.ac("AC-3")
def test_run_agent_loop_stops_on_give_up(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    result, model, verifier = run_loop(task, [response(json.dumps({"give_up": "cannot fix"}))])

    assert result.status == "abandoned"
    assert result.termination_reason == "gave_up"
    assert len(result.turns) == 1
    assert result.turns[0].outcome == "give_up"
    assert result.turns[0].verification is None
    assert result.oracle.passed is False
    assert len(model.calls) == 1
    assert verifier.calls == 1


@pytest.mark.ac("AC-3")
@pytest.mark.ac("AC-4")
def test_run_agent_loop_abandons_after_two_format_errors(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    result, model, verifier = run_loop(task, [response("not json"), response("{}")])

    assert result.status == "abandoned"
    assert result.termination_reason == "abandoned_format"
    assert [record.outcome for record in result.turns] == ["format_error", "format_error"]
    assert all(record.verification is None for record in result.turns)
    assert len(model.calls) == 2
    assert verifier.calls == 1


@pytest.mark.ac("AC-3")
@pytest.mark.ac("AC-4")
def test_run_agent_loop_treats_length_finish_reason_as_format_error(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    truncated = response(
        json.dumps({"path": EDITABLE, "content": "partial"}),
        finish_reason="length",
    )

    result, _, _ = run_loop(task, [truncated, response("still not json")])

    assert result.status == "abandoned"
    assert result.termination_reason == "abandoned_format"
    assert [record.outcome for record in result.turns] == ["format_error", "format_error"]


@pytest.mark.ac("AC-3")
def test_run_agent_loop_abandons_after_two_noops(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    result, model, verifier = run_loop(task, [edit_response(INITIAL), edit_response(INITIAL)])

    assert result.status == "abandoned"
    assert result.termination_reason == "abandoned_noop"
    assert [record.outcome for record in result.turns] == ["noop", "noop"]
    assert all(record.verification is None for record in result.turns)
    assert len(model.calls) == 2
    assert verifier.calls == 1


@pytest.mark.ac("AC-3")
def test_run_agent_loop_stops_at_max_turns(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    responses = [edit_response(f"STILL_BROKEN_{index}\n") for index in range(2)]

    result, model, verifier = run_loop(task, responses, max_turns=2)

    assert result.status == "unresolved"
    assert result.termination_reason == "max_turns"
    assert len(result.turns) == 2
    assert [record.outcome for record in result.turns] == ["failed", "failed"]
    assert all(record.verification is not None for record in result.turns)
    assert len(model.calls) == 2
    assert verifier.calls == 3


@pytest.mark.ac("AC-3")
@pytest.mark.ac("AC-4")
def test_run_agent_loop_rejects_protected_edit_and_continues(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    protected = response(json.dumps({"path": "tests/test_example.py", "content": "changed\n"}))

    result, model, verifier = run_loop(task, [protected, edit_response(FIXED)])

    assert result.status == "resolved"
    assert result.termination_reason == "green"
    assert len(result.turns) == 2
    assert result.turns[0].outcome == "rejected"
    assert result.turns[0].verification is None
    assert result.turns[1].outcome == "green"
    assert result.oracle.passed is True
    assert len(model.calls) == 2
    assert verifier.calls == 2


@pytest.mark.parametrize(("marker", "status"), [("TIMEOUT", "timeout"), ("ERROR", "error")])
@pytest.mark.ac("AC-3")
def test_run_agent_loop_stops_on_verifier_error(tmp_path: Path, marker: str, status: str) -> None:
    task = make_task(tmp_path)

    result, _, _ = run_loop(task, [edit_response(f"{marker}\n")])

    assert result.status == "abandoned"
    assert result.termination_reason == "verifier_error"
    assert len(result.turns) == 1
    assert result.turns[0].outcome == "verifier_error"
    assert result.turns[0].verification is not None
    assert result.turns[0].verification.status == status


@pytest.mark.ac("AC-3")
def test_run_agent_loop_rejects_initially_green_task(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    verifier = StaticVerifier(arm_result("pass"))
    model = ScriptedModel([edit_response(FIXED)])

    with pytest.raises(bench.EvaluationError):
        bench.run_agent_loop(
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

    assert model.calls == []


@pytest.mark.parametrize("status", ["error", "timeout"])
@pytest.mark.ac("AC-3")
def test_run_agent_loop_rejects_initial_verifier_error(tmp_path: Path, status: str) -> None:
    task = make_task(tmp_path)
    verifier = StaticVerifier(arm_result(status))
    model = ScriptedModel([edit_response(FIXED)])

    with pytest.raises(bench.EvaluationError):
        bench.run_agent_loop(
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

    assert model.calls == []


@pytest.mark.ac("AC-11")
def test_run_agent_loop_is_offline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    task = make_task(tmp_path)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    def fail_urlopen(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the agent loop must not access the network")

    monkeypatch.setattr(urllib.request, "urlopen", fail_urlopen)
    if hasattr(bench, "urlopen"):
        monkeypatch.setattr(bench, "urlopen", fail_urlopen)

    result, _, _ = run_loop(task, [edit_response(FIXED)])

    assert result.status == "resolved"
    assert "OPENROUTER_API_KEY" not in os.environ


@pytest.mark.ac("AC-7")
def test_run_agent_loop_marks_green_verifier_with_failed_oracle_unresolved(
    tmp_path: Path,
) -> None:
    task = make_task(tmp_path)

    result, _, _ = run_loop(task, [edit_response(FIXED)], checks=failing_checks)

    assert result.status == "unresolved"
    assert result.termination_reason == "green"
    assert result.turns[0].outcome == "green"
    assert result.turns[0].verification is not None
    assert result.turns[0].verification.status == "pass"
    assert result.oracle.passed is False


class LongFeedbackVerifier:
    """Return deliberately oversized feedback for the cap test."""

    def __call__(self, project: Path) -> bench.ArmResult:
        return arm_result("fail", tier="tier1-ruff", feedback=LONG_FEEDBACK)


@pytest.mark.ac("AC-6")
def test_run_agent_loop_caps_feedback_and_marks_truncated(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    responses = [edit_response("STILL_BROKEN_1\n"), edit_response("STILL_BROKEN_2\n")]

    result, model, _ = run_loop(
        task,
        responses,
        verifier=LongFeedbackVerifier(),
        max_turns=2,
        feedback_char_cap=100,
    )

    record = result.turns[0]
    assert record.outcome == "failed"
    assert record.verification is not None
    capped = record.verification.feedback
    assert capped != LONG_FEEDBACK
    assert capped.startswith(LONG_FEEDBACK[:20])
    marker_start = capped.find("[truncated")
    assert marker_start != -1
    payload = capped[:marker_start].rstrip("\n")
    assert len(payload) <= 100
    assert record.verification.truncated is True
    assert "truncated" in capped.lower()
    assert str(len(LONG_FEEDBACK)) in capped

    first_prompt = "\n".join(message["content"] for message in model.calls[0][0])
    next_prompt = "\n".join(message["content"] for message in model.calls[1][0])
    assert LONG_FEEDBACK not in first_prompt
    assert capped in next_prompt
    assert LONG_FEEDBACK not in next_prompt
