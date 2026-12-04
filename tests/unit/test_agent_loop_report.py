from __future__ import annotations

import hashlib
import importlib
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
# pytest prepend-mode adds tests/, not the repository root, so expose scripts/.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
bench = importlib.import_module("scripts.evaluate_agent_loop")

pytestmark = pytest.mark.spec("007")

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
PROVIDER = "deepinfra/fp8"
TASK_ID = "T01-lint-unused"
RESPONSE_SENTINEL = "SECRET RESPONSE TEXT"
FEEDBACK = "tier1-ruff feedback"


def usage() -> bench.Usage:
    """Build one internally consistent usage record."""
    return bench.Usage(
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
        cached_tokens=0,
        reasoning_tokens=0,
        cost_usd=0.001,
        model=MODEL_ID,
        provider=PROVIDER,
    )


def run_result() -> bench.RunResult:
    """Build one resolved run with no raw response text left in the record."""
    turn = bench.TurnRecord(
        turn=1,
        response=bench.ModelResponse(
            text=RESPONSE_SENTINEL,
            finish_reason="stop",
            usage=usage(),
            generation_id="gen-1",
        ),
        outcome="green",
        verification=bench.ArmResult(
            status="pass",
            tier=None,
            feedback=FEEDBACK,
            exit_code=0,
            duration_ms=1,
            truncated=False,
        ),
    )
    return bench.RunResult(
        task_id=TASK_ID,
        arm="raw",
        seed=1001,
        status="resolved",
        termination_reason="green",
        turns=(turn,),
        oracle=bench.OracleResult(
            ruff_ok=True,
            mypy_ok=True,
            visible_tests_ok=True,
            hidden_tests_ok=True,
            protected_violations=(),
            final_diff_hash="a" * 64,
            passed=True,
        ),
        final_content_sha256="b" * 64,
    )


def report_document() -> dict[str, Any]:
    """Build one complete report document with synthetic data only."""
    record = bench.run_record(run_result(), run_index=0)
    task = {
        "task_id": TASK_ID,
        "arms": {
            "raw": {
                "runs": 1,
                "resolved": 1,
                "resolved_rate": 1.0,
                "turns": {"median": 1.0, "q1": 1.0, "q3": 1.0},
                "tokens": {"median": 120.0, "q1": 120.0, "q3": 120.0},
                "cost_usd": 0.001,
                "survival": {1: 1, 2: 1, 3: 1, 5: 1, 8: 1},
            },
            "compact": {
                "runs": 1,
                "resolved": 1,
                "resolved_rate": 1.0,
                "turns": {"median": 1.0, "q1": 1.0, "q3": 1.0},
                "tokens": {"median": 100.0, "q1": 100.0, "q3": 100.0},
                "cost_usd": 0.001,
                "survival": {1: 1, 2: 1, 3: 1, 5: 1, 8: 1},
            },
        },
        "paired": {
            "turns": {
                "pairs": 1,
                "compact_wins": 0,
                "raw_wins": 0,
                "ties": 1,
                "median_compact": 1.0,
                "median_raw": 1.0,
                "median_delta": 0.0,
                "sign_test_p_value": 1.0,
            },
            "tokens": {
                "pairs": 1,
                "compact_wins": 1,
                "raw_wins": 0,
                "ties": 0,
                "median_compact": 100.0,
                "median_raw": 120.0,
                "median_delta": -20.0,
                "sign_test_p_value": 1.0,
            },
        },
    }
    return {
        "schema_version": "1",
        "spec": "007",
        "mode": "measure",
        "generated_at": "2026-12-04T12:00:00+00:00",
        "harness_commit": "bd040c9",
        "strictr_commit": "bd040c9",
        "command": "uv run python scripts/evaluate_agent_loop.py --measure",
        "model": MODEL_ID,
        "provider": PROVIDER,
        "quantization": "fp8",
        "parameters": {
            "temperature": 0.0,
            "max_tokens": 8192,
            "reasoning_effort": "high",
            "seeds": [1001],
        },
        "price_snapshot": {
            "date": "2026-12-04",
            "prompt_usd_per_million": 0.12,
            "completion_usd_per_million": 0.36,
        },
        "environment": {
            "python": "3.12.8",
            "platform": "Windows-11",
            "machine": "AMD64",
        },
        "corpus": {
            "task_count": 1,
            "manifest_sha256": "a" * 64,
            "hidden_sha256": "b" * 64,
            "task_hashes": {TASK_ID: "c" * 64},
            "provenance": "tests/fixtures/bench/007",
        },
        "run_settings": {
            "runs": 1,
            "max_turns": 8,
            "feedback_char_cap": 16000,
            "baseline_label": "raw",
        },
        "summary": {
            "runs_total": 2,
            "resolved": 2,
            "tool_false_passes": 0,
            "task_false_passes": 0,
            "verifier_false_negatives": 0,
            "abandoned": 0,
            "budget_usd": 0.002,
            "five_turn_sensitivity": {
                "cap": 5,
                "raw_resolved": 1,
                "raw_runs": 1,
                "compact_resolved": 1,
                "compact_runs": 1,
                "conclusion_unchanged": True,
            },
        },
        "tasks": [task],
        "runs": [record],
        "probe": {
            "model": MODEL_ID,
            "families": {
                "lint": {
                    "raw_tokens": 60,
                    "compact_tokens": 30,
                    "raw_characters": 100,
                    "compact_characters": 40,
                }
            },
        },
        "failures": [],
        "limitations": [
            "One synthetic task, one model, one provider; results are directional only."
        ],
        "interpretation": {
            "supported": ["Compact feedback used fewer diagnostic tokens on this corpus."],
            "unsupported": ["No general model, repository, or product claim."],
            "hypotheses": ["Fewer feedback tokens may reduce repair cost."],
        },
        "valid": True,
        "incomplete": False,
    }


@pytest.mark.ac("AC-10")
def test_report_fields_are_frozen_and_json_is_schema_version_one() -> None:
    required = {
        "schema_version",
        "spec",
        "mode",
        "generated_at",
        "harness_commit",
        "strictr_commit",
        "command",
        "model",
        "provider",
        "quantization",
        "parameters",
        "price_snapshot",
        "environment",
        "corpus",
        "run_settings",
        "summary",
        "tasks",
        "runs",
        "probe",
        "failures",
        "limitations",
        "interpretation",
        "valid",
        "incomplete",
    }

    document = report_document()

    assert required == bench.REPORT_FIELDS
    assert set(document) == required
    assert document["schema_version"] == "1"
    json.dumps(document)


@pytest.mark.ac("AC-10")
def test_run_record_is_json_safe_and_omits_prompt_and_response_text() -> None:
    record = bench.run_record(run_result(), run_index=0)

    assert record["turns"] == 1
    assert record["prompt_tokens"] == 100
    assert record["completion_tokens"] == 20
    assert record["total_tokens"] == 120
    assert record["cost_usd"] == pytest.approx(0.001)
    assert record["feedback_characters"] == len(FEEDBACK)
    assert record["feedback_sha256"] == hashlib.sha256(FEEDBACK.encode()).hexdigest()
    assert record["turn_hashes"] == [hashlib.sha256(RESPONSE_SENTINEL.encode()).hexdigest()]
    assert record["oracle_passed"] is True

    for forbidden in ("prompt", "prompt_text", "response", "response_text", "content", "text"):
        assert forbidden not in record
    serialized = json.dumps(record)
    assert RESPONSE_SENTINEL not in serialized
    assert FEEDBACK not in serialized


@pytest.mark.ac("AC-9")
@pytest.mark.ac("AC-10")
def test_markdown_report_contains_every_required_section() -> None:
    markdown = bench.render_report(report_document())

    for expected in (
        "2026-12-04",
        "bd040c9",
        "uv run python scripts/evaluate_agent_loop.py --measure",
        MODEL_ID,
        PROVIDER,
        "fp8",
        "Windows-11",
        "3.12.8",
        "manifest_sha256",
        "provenance",
        "## Method",
        "## Results",
        "| Task",
        TASK_ID,
        "Heatmap",
        "## Aggregate",
        "## Survival",
        "## Sensitivity",
        "Wilson",
        "Sign test",
        "## Token",
        "probe",
        "## Failures",
        "## Limitations",
        "## Interpretation",
        "hypothes",
        "5-turn cap: raw 1/1; compact 1/1; conclusion unchanged: True",
        "| T01-lint-unused | raw | 1 | 1 | 1 | 1 | 1 |",
    ):
        assert expected in markdown


@pytest.mark.ac("AC-10")
def test_write_report_writes_json_build_markdown_and_committed_markdown(
    tmp_path: Path,
) -> None:
    out_dir = tmp_path / "build" / "007"
    committed = tmp_path / "docs" / "007-agent-loop.md"

    json_path, committed_path = bench.write_report(report_document(), out_dir, committed)

    assert json_path == out_dir / "report.json"
    assert committed_path == committed
    assert json_path.is_file()
    assert (out_dir / "report.md").is_file()
    assert committed.is_file()
    assert (out_dir / "report.md").read_text(encoding="utf-8") == committed.read_text(
        encoding="utf-8"
    )
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1"
    assert payload["run_settings"]["runs"] == 1

    markdown = committed.read_text(encoding="utf-8")
    for text in (json_path.read_text(encoding="utf-8"), markdown):
        assert str(tmp_path) not in text
        assert "sk-or-" not in text
        assert RESPONSE_SENTINEL not in text


@pytest.mark.ac("AC-10")
def test_write_report_defaults_to_the_committed_report_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    default_report = tmp_path / "docs" / "default.md"
    monkeypatch.setattr(bench, "DEFAULT_REPORT", default_report)

    _, committed_path = bench.write_report(report_document(), tmp_path / "build" / "007")

    assert committed_path == default_report
    assert default_report.is_file()


@pytest.mark.ac("AC-10")
@pytest.mark.parametrize(
    "unsafe",
    [
        "python C:\\Users\\owner\\scripts\\run.py",
        "OPENROUTER_API_KEY=sk-or-v1-secret",
    ],
)
def test_render_report_rejects_absolute_paths_and_secrets(unsafe: str) -> None:
    document = report_document()
    document["command"] = unsafe

    with pytest.raises(bench.EvaluationError):
        bench.render_report(document)


@pytest.mark.ac("AC-10")
def test_write_report_rejects_raw_prompt_or_response_fields(tmp_path: Path) -> None:
    document = report_document()
    document["runs"][0]["prompt"] = "raw prompt text"

    with pytest.raises(bench.EvaluationError):
        bench.write_report(document, tmp_path / "build" / "007", tmp_path / "report.md")

    assert not (tmp_path / "build" / "007" / "report.json").exists()


@pytest.mark.ac("AC-10")
def test_write_report_is_atomic_and_leaves_the_previous_report_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out_dir = tmp_path / "build" / "007"
    out_dir.mkdir(parents=True)
    previous = out_dir / "report.json"
    previous.write_text("previous report\n", encoding="utf-8")
    committed = tmp_path / "docs" / "007-agent-loop.md"

    def fail_replace(source: Any, destination: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(bench.os, "replace", fail_replace)

    with pytest.raises(bench.EvaluationError):
        bench.write_report(report_document(), out_dir, committed)

    assert previous.read_text(encoding="utf-8") == "previous report\n"
    assert not committed.exists()
    assert list(out_dir.glob("*.tmp")) == []


@pytest.mark.ac("AC-10")
def test_clear_report_outputs_removes_only_stale_reports(tmp_path: Path) -> None:
    out_dir = tmp_path / "build" / "007"
    out_dir.mkdir(parents=True)
    for name in ("report.json", "report.md", "probe.json", "keep.txt"):
        (out_dir / name).write_text(name, encoding="utf-8")

    bench.clear_report_outputs(out_dir)

    assert not (out_dir / "report.json").exists()
    assert not (out_dir / "report.md").exists()
    assert (out_dir / "probe.json").exists()
    assert (out_dir / "keep.txt").exists()


@pytest.mark.ac("AC-10")
@pytest.mark.parametrize(
    ("document", "expected"),
    [
        ({"valid": True, "incomplete": False, "summary": {"tool_false_passes": 0}}, 0),
        ({"valid": True, "incomplete": False, "summary": {"tool_false_passes": 1}}, 1),
        ({"valid": False, "incomplete": False, "summary": {"tool_false_passes": 0}}, 2),
        ({"valid": True, "incomplete": True, "summary": {"tool_false_passes": 0}}, 2),
    ],
)
def test_report_exit_code_maps_zero_one_and_two(document: dict[str, Any], expected: int) -> None:
    assert bench.report_exit_code(document) == expected


@pytest.mark.ac("AC-9")
def test_hidden_only_failure_is_a_task_false_pass_not_a_tool_false_pass() -> None:
    base = run_result()
    result = replace(
        base,
        status="unresolved",
        oracle=replace(base.oracle, hidden_tests_ok=False, passed=False),
    )
    record = bench.run_record(result, run_index=0)

    failures = bench._failure_records([result], [record])

    assert [failure["kind"] for failure in failures] == ["task_false_pass"]


@pytest.mark.ac("AC-3")
def test_run_record_persists_initial_and_per_turn_evidence() -> None:
    base = run_result()
    initial = bench.ArmResult(
        status="fail",
        tier="tier1-ruff",
        feedback=FEEDBACK,
        exit_code=1,
        duration_ms=1,
        truncated=False,
    )
    result = replace(base, initial_verification=initial)

    record = bench.run_record(result, run_index=0)

    assert record["initial_status"] == "fail"
    assert record["initial_tier"] == "tier1-ruff"
    assert record["initial_feedback_characters"] == len(FEEDBACK)
    assert record["initial_feedback_utf8_bytes"] == len(FEEDBACK.encode())
    assert record["initial_feedback_sha256"] == hashlib.sha256(FEEDBACK.encode()).hexdigest()
    turn = record["turn_records"][0]
    assert turn["outcome"] == "green"
    assert turn["generation_id"] == "gen-1"
    assert turn["finish_reason"] == "stop"
    assert turn["usage"]["total_tokens"] == 120
    assert turn["feedback_characters"] == len(FEEDBACK)
    assert turn["feedback_utf8_bytes"] == len(FEEDBACK.encode())
    serialized = json.dumps(record)
    assert FEEDBACK not in serialized
    assert RESPONSE_SENTINEL not in serialized


@pytest.mark.ac("AC-9")
def test_oracle_pass_with_non_resolved_run_is_a_verifier_false_negative() -> None:
    base = run_result()
    result = replace(
        base,
        status="unresolved",
        termination_reason="max_turns",
        oracle=base.oracle,
    )
    record = bench.run_record(result, run_index=0)

    failures = bench._failure_records([result], [record])

    assert [failure["kind"] for failure in failures] == ["verifier_false_negative"]


@pytest.mark.ac("AC-9")
def test_visible_check_failure_is_a_tool_false_pass() -> None:
    base = run_result()
    result = replace(
        base,
        status="unresolved",
        oracle=replace(base.oracle, visible_tests_ok=False, passed=False),
    )
    record = bench.run_record(result, run_index=0)

    failures = bench._failure_records([result], [record])

    assert [failure["kind"] for failure in failures] == ["tool_false_pass"]
