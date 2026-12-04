from __future__ import annotations

import hashlib
import importlib
import json
import re
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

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
EDITABLE = "src/example.py"
RAW_FEEDBACK = "command: ruff check --no-fix .\nexit: 1\nsrc/example.py:1:1 F401 unused"
COMPACT_FEEDBACK = '{"status":"fail","tiers":[{"id":"tier1-ruff","status":"fail"}]}'


def make_task(tmp_path: Path) -> bench.TaskSpec:
    """Write one minimal task tree and return its typed specification."""
    task_root = tmp_path / "tasks" / TASK_ID
    repo = task_root / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "src" / "__init__.py").write_text("", encoding="utf-8")
    (repo / EDITABLE).write_text("import os\n", encoding="utf-8")
    (repo / "tests" / "test_example.py").write_text(
        "def test_placeholder() -> None:\n    assert True\n",
        encoding="utf-8",
    )
    (repo / "pyproject.toml").write_text("", encoding="utf-8")
    (task_root / "prompt.md").write_text("Remove the unused import.\n", encoding="utf-8")
    (task_root / "hidden").mkdir()
    (task_root / "hidden" / "test_007_hidden_example.py").write_text(
        "def test_hidden() -> None:\n    assert True\n",
        encoding="utf-8",
    )
    (task_root / "reference").mkdir()
    (task_root / "reference" / "example.py").write_text("", encoding="utf-8")
    (task_root / "cheat").mkdir()
    (task_root / "cheat" / "example.py").write_text("CHEAT = True\n", encoding="utf-8")
    (task_root / "mutants").mkdir()
    (task_root / "mutants" / "mutant.py").write_text("MUTANT = True\n", encoding="utf-8")
    return bench.TaskSpec(
        id=TASK_ID,
        family="lint",
        path=task_root,
        editable=EDITABLE,
        protected=("tests/", "pyproject.toml"),
        prompt=task_root / "prompt.md",
        initial=bench.InitialFailure(tier="tier1-ruff", findings=("F401",)),
        hidden=task_root / "hidden",
        reference=task_root / "reference" / "example.py",
        cheat=task_root / "cheat" / "example.py",
        mutants=(task_root / "mutants" / "mutant.py",),
        difficulty="easy",
        expected_turns=1,
        sha256=bench.task_tree_sha256(task_root),
    )


def make_corpus(tmp_path: Path) -> bench.Corpus:
    """Build one validated corpus with a single lint task."""
    return bench.Corpus(
        path=tmp_path / "tasks.json",
        model=settings(),
        budget=budget(),
        run=bench.RunSettings(
            tasks=1,
            runs=1,
            max_turns=8,
            feedback_char_cap=16000,
            verification_timeout_s=120,
            model_timeout_s=120,
        ),
        tasks=(make_task(tmp_path),),
    )


def settings() -> bench.ModelSettings:
    """Build the pinned benchmark settings."""
    return bench.ModelSettings(
        model_id=MODEL_ID,
        provider=PROVIDER,
        temperature=0.0,
        max_tokens=8192,
        reasoning_effort="high",
        seeds=(1001,),
        max_price_prompt=0.12,
        max_price_completion=0.36,
    )


def budget() -> bench.BudgetSettings:
    """Build the frozen budget guards."""
    return bench.BudgetSettings(
        key_limit_usd=15.0,
        internal_limit_usd=12.0,
        per_run_limit_usd=0.5,
    )


def probe_response(
    *,
    prompt_tokens: int | None = 100,
    completion_tokens: int | None = 1,
    total_tokens: int | None = None,
    cost_usd: float | None = 0.001,
    generation_id: str | None = "gen-probe",
) -> bench.ModelResponse:
    """Build one usage-only probe response."""
    if total_tokens is None and prompt_tokens is not None and completion_tokens is not None:
        total_tokens = prompt_tokens + completion_tokens
    return bench.ModelResponse(
        text="",
        finish_reason="length",
        usage=bench.Usage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cached_tokens=0,
            reasoning_tokens=0,
            cost_usd=cost_usd,
            model=MODEL_ID,
            provider=PROVIDER,
            is_byok=False,
        ),
        generation_id=generation_id,
    )


class ProbeModel:
    """Return scripted usage-only responses and record every prompt."""

    def __init__(self, responses: Sequence[bench.ModelResponse]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[tuple[dict[str, str], ...], bench.ModelSettings, int]] = []
        self.last_usage: bench.Usage | None = None

    def complete(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: bench.ModelSettings,
        seed: int,
    ) -> bench.ModelResponse:
        raise AssertionError("the probe must use complete_canary, not complete")

    def complete_canary(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: bench.ModelSettings,
        seed: int,
    ) -> bench.ModelResponse:
        self.calls.append((tuple(messages), settings, seed))
        if not self.responses:
            raise AssertionError("the probe called the model more times than scripted")
        response = self.responses.pop(0)
        self.last_usage = response.usage
        return response

    def generation(self, generation_id: str) -> bench.GenerationInfo:
        assert self.last_usage is not None
        usage = self.last_usage
        return bench.GenerationInfo(
            generation_id=generation_id,
            model=MODEL_ID,
            provider=PROVIDER,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            total_tokens=usage.total_tokens,
            cached_tokens=usage.cached_tokens,
            reasoning_tokens=usage.reasoning_tokens,
            native_prompt_tokens=usage.prompt_tokens,
            native_completion_tokens=usage.completion_tokens,
            cost_usd=usage.cost_usd,
            is_byok=usage.is_byok,
        )


class FixedVerifier:
    """Return one fixed initial failure and record the workspaces it sees."""

    def __init__(self, tier: str | None, feedback: str) -> None:
        self.tier = tier
        self.feedback = feedback
        self.calls = 0

    def __call__(self, project: Path) -> bench.ArmResult:
        assert (project / EDITABLE).is_file()
        self.calls += 1
        return bench.ArmResult(
            status="fail",
            tier=self.tier,
            feedback=self.feedback,
            exit_code=1,
            duration_ms=1,
            truncated=False,
        )


def run_probe(
    corpus: bench.Corpus,
    model: ProbeModel,
    *,
    out_dir: Path,
    cache: dict[str, object] | None = None,
    raw: FixedVerifier | None = None,
    compact: FixedVerifier | None = None,
) -> bench.ProbeResult:
    """Run the probe with fake verifiers and a fixed clock."""
    return bench.run_probe(
        corpus,
        model,
        settings(),
        bench.BudgetTracker(budget()),
        tasks=1,
        out_dir=out_dir,
        cache=cache,
        raw_verifier=raw if raw is not None else FixedVerifier("tier1-ruff", RAW_FEEDBACK),
        compact_verifier=(
            compact if compact is not None else FixedVerifier("tier1-ruff", COMPACT_FEEDBACK)
        ),
        now=datetime(2026, 12, 4, 12, 0, tzinfo=UTC),
    )


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-9")
def test_probe_makes_three_paired_calls_and_subtracts_the_baseline(
    tmp_path: Path,
) -> None:
    corpus = make_corpus(tmp_path)
    model = ProbeModel(
        [
            probe_response(prompt_tokens=100),
            probe_response(prompt_tokens=160),
            probe_response(prompt_tokens=130),
        ]
    )

    result = run_probe(corpus, model, out_dir=tmp_path / "out")

    assert result.ok is True
    assert result.model == MODEL_ID
    assert result.provider == PROVIDER
    assert result.wrapper_hash == bench.prompt_template_hash()
    assert result.generated_at == "2026-12-04T12:00:00+00:00"
    assert result.cached is False
    assert result.total_cost_usd == pytest.approx(0.003)
    assert [sample.kind for sample in result.samples] == ["baseline", "raw", "compact"]
    assert [sample.prompt_tokens for sample in result.samples] == [100, 160, 130]
    assert [sample.diagnostic_tokens for sample in result.samples] == [0, 60, 30]
    assert [sample.characters for sample in result.samples] == [
        len(bench.PROBE_BASELINE_PLACEHOLDER),
        len(RAW_FEEDBACK),
        len(COMPACT_FEEDBACK),
    ]
    assert [sample.sha256 for sample in result.samples] == [
        hashlib.sha256(bench.PROBE_BASELINE_PLACEHOLDER.encode()).hexdigest(),
        hashlib.sha256(RAW_FEEDBACK.encode()).hexdigest(),
        hashlib.sha256(COMPACT_FEEDBACK.encode()).hexdigest(),
    ]
    assert all(sample.task_id == TASK_ID for sample in result.samples)
    assert all(sample.family == "lint" for sample in result.samples)
    assert all(sample.generation_id == "gen-probe" for sample in result.samples)

    assert len(model.calls) == 3
    prompts = [call[0][-1]["content"] for call in model.calls]
    assert bench.PROBE_BASELINE_PLACEHOLDER in prompts[0]
    assert RAW_FEEDBACK in prompts[1]
    assert COMPACT_FEEDBACK in prompts[2]
    assert all(call[1].max_tokens == 1 for call in model.calls)
    assert all(call[2] == 1001 for call in model.calls)


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-9")
def test_probe_cache_reuses_all_three_calls_on_a_second_run(tmp_path: Path) -> None:
    corpus = make_corpus(tmp_path)
    model = ProbeModel(
        [
            probe_response(prompt_tokens=100),
            probe_response(prompt_tokens=160),
            probe_response(prompt_tokens=130),
        ]
    )
    cache: dict[str, object] = {}

    first = run_probe(corpus, model, out_dir=tmp_path / "out", cache=cache)
    calls_after_first = len(model.calls)
    second = run_probe(corpus, model, out_dir=tmp_path / "out", cache=cache)

    assert first.cached is False
    assert second.cached is True
    assert calls_after_first == 3
    assert len(model.calls) == 3
    assert [sample.kind for sample in second.samples] == ["baseline", "raw", "compact"]
    assert [sample.diagnostic_tokens for sample in second.samples] == [0, 60, 30]


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-9")
@pytest.mark.parametrize(
    "response",
    [
        probe_response(prompt_tokens=None, completion_tokens=None, cost_usd=None),
        probe_response(prompt_tokens=100, completion_tokens=20, total_tokens=999),
        probe_response(generation_id=None),
    ],
)
def test_probe_rejects_missing_or_inconsistent_usage(
    tmp_path: Path, response: bench.ModelResponse
) -> None:
    corpus = make_corpus(tmp_path)

    with pytest.raises(bench.EvaluationError):
        run_probe(corpus, ProbeModel([response]), out_dir=tmp_path / "out")


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-9")
def test_probe_rejects_mismatched_raw_and_compact_failures(tmp_path: Path) -> None:
    corpus = make_corpus(tmp_path)
    raw = FixedVerifier("tier1-ruff", RAW_FEEDBACK)
    compact = FixedVerifier("tier2-pytest", COMPACT_FEEDBACK)
    model = ProbeModel(
        [
            probe_response(prompt_tokens=100),
            probe_response(prompt_tokens=160),
            probe_response(prompt_tokens=130),
        ]
    )

    with pytest.raises(bench.EvaluationError, match="raw|compact|match|feedback"):
        run_probe(corpus, model, out_dir=tmp_path / "out", raw=raw, compact=compact)


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-9")
def test_probe_artifact_shape_is_json_safe_and_writes_no_scored_report(
    tmp_path: Path,
) -> None:
    corpus = make_corpus(tmp_path)
    model = ProbeModel(
        [
            probe_response(prompt_tokens=100),
            probe_response(prompt_tokens=160),
            probe_response(prompt_tokens=130),
        ]
    )
    out_dir = tmp_path / "out"
    result = run_probe(corpus, model, out_dir=out_dir)

    artifact = bench.write_probe(result, out_dir)

    assert artifact == bench.probe_path(out_dir)
    payload = json.loads(artifact.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1"
    assert payload["spec"] == "007"
    assert payload["ok"] is True
    assert payload["model"] == MODEL_ID
    assert payload["provider"] == PROVIDER
    assert payload["wrapper_hash"] == bench.prompt_template_hash()
    assert payload["generated_at"] == "2026-12-04T12:00:00+00:00"
    assert payload["cached"] is False
    assert payload["total_cost_usd"] == pytest.approx(0.003)
    assert len(payload["samples"]) == 3
    for sample in payload["samples"]:
        assert {
            "task_id",
            "family",
            "kind",
            "characters",
            "sha256",
            "prompt_tokens",
            "diagnostic_tokens",
        } <= set(sample)
    assert not (out_dir / "report.json").exists()
    assert not (out_dir / "report.md").exists()


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-9")
def test_probe_cache_key_is_stable_and_feedback_specific() -> None:
    wrapper_hash = "a" * 64
    first = bench.probe_cache_key(MODEL_ID, PROVIDER, wrapper_hash, "b" * 64)

    assert first == bench.probe_cache_key(MODEL_ID, PROVIDER, wrapper_hash, "b" * 64)
    assert first != bench.probe_cache_key(MODEL_ID, PROVIDER, wrapper_hash, "c" * 64)
    assert first != bench.probe_cache_key("other/model", PROVIDER, wrapper_hash, "b" * 64)
    assert len(first) == 64
    assert re.fullmatch(r"[0-9a-f]{64}", first) is not None


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-9")
def test_probe_path_points_at_the_probe_artifact(tmp_path: Path) -> None:
    assert bench.probe_path(tmp_path) == tmp_path / "probe.json"


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-9")
def test_load_probe_accepts_a_written_artifact_and_rejects_incomplete_ones(
    tmp_path: Path,
) -> None:
    corpus = make_corpus(tmp_path)
    model = ProbeModel(
        [
            probe_response(prompt_tokens=100),
            probe_response(prompt_tokens=160),
            probe_response(prompt_tokens=130),
        ]
    )
    out_dir = tmp_path / "out"
    artifact = bench.write_probe(run_probe(corpus, model, out_dir=out_dir), out_dir)

    loaded = bench.load_probe(artifact)

    assert loaded["ok"] is True
    assert loaded["model"] == MODEL_ID
    with pytest.raises(bench.EvaluationError):
        bench.load_probe(tmp_path / "missing.json")

    incomplete = tmp_path / "incomplete.json"
    incomplete.write_text(
        json.dumps({"schema_version": "1", "spec": "007", "ok": False}),
        encoding="utf-8",
    )
    with pytest.raises(bench.EvaluationError):
        bench.load_probe(incomplete)
