from __future__ import annotations

import importlib
import math
import sys
from collections.abc import Sequence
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


def usage(cost: float | None = 0.1, *, is_byok: bool | None = False) -> bench.Usage:
    """Build one internally consistent usage record."""
    return bench.Usage(
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
        cached_tokens=10,
        reasoning_tokens=5,
        cost_usd=cost,
        model=MODEL_ID,
        provider=PROVIDER,
        is_byok=is_byok,
    )


def generation_info(
    *,
    prompt_tokens: int = 100,
    native_prompt_tokens: int = 100,
    is_byok: bool = False,
) -> bench.GenerationInfo:
    """Build one canary generation record matching the fake usage."""
    return bench.GenerationInfo(
        generation_id="gen-canary",
        model=MODEL_ID,
        provider=PROVIDER,
        prompt_tokens=prompt_tokens,
        completion_tokens=20,
        total_tokens=prompt_tokens + 20,
        cached_tokens=10,
        reasoning_tokens=5,
        native_prompt_tokens=native_prompt_tokens,
        native_completion_tokens=20,
        cost_usd=0.001,
        is_byok=is_byok,
    )


def budget(
    *,
    key_limit: float = 15.0,
    internal_limit: float = 12.0,
    per_run_limit: float = 0.5,
) -> bench.BudgetSettings:
    """Build the frozen budget guards."""
    return bench.BudgetSettings(
        key_limit_usd=key_limit,
        internal_limit_usd=internal_limit,
        per_run_limit_usd=per_run_limit,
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


class ScriptedModel:
    """Return scripted responses and record every call."""

    def __init__(
        self,
        responses: Sequence[bench.ModelResponse],
        *,
        generations: Sequence[bench.GenerationInfo] | None = None,
    ) -> None:
        self.responses = list(responses)
        self.generations = list(generations or ())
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
            raise AssertionError("the canary called the model more times than scripted")
        return self.responses.pop(0)

    def complete_canary(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: bench.ModelSettings,
        seed: int,
    ) -> bench.ModelResponse:
        return self.complete(messages, settings=settings, seed=seed)

    def generation(self, generation_id: str) -> bench.GenerationInfo:
        if self.generations:
            return self.generations.pop(0)
        return generation_info()


def response(
    *,
    cost: float | None = 0.001,
    total_tokens: int = 120,
    is_byok: bool | None = False,
) -> bench.ModelResponse:
    """Build one fake canary response."""
    return bench.ModelResponse(
        text="ok",
        finish_reason="stop",
        usage=bench.Usage(
            prompt_tokens=100,
            completion_tokens=20,
            total_tokens=total_tokens,
            cached_tokens=10,
            reasoning_tokens=5,
            cost_usd=cost,
            model=MODEL_ID,
            provider=PROVIDER,
            is_byok=is_byok,
        ),
        generation_id="gen-canary",
    )


@pytest.mark.ac("AC-8")
def test_budget_tracker_accumulates_per_run_and_total() -> None:
    tracker = bench.BudgetTracker(budget())
    tracker.start_run()
    tracker.add_usage(usage(0.10))
    tracker.add_usage(usage(0.20))

    assert tracker.run_cost_usd == pytest.approx(0.30)
    assert tracker.total_cost_usd == pytest.approx(0.30)
    tracker.check()

    tracker.start_run()
    tracker.add_usage(usage(0.05))

    assert tracker.run_cost_usd == pytest.approx(0.05)
    assert tracker.total_cost_usd == pytest.approx(0.35)
    tracker.check()


@pytest.mark.ac("AC-8")
def test_budget_tracker_stops_at_the_per_run_cap() -> None:
    tracker = bench.BudgetTracker(budget(per_run_limit=0.5))
    tracker.start_run()
    tracker.add_usage(usage(0.49))

    tracker.check()

    tracker.add_usage(usage(0.01))

    assert tracker.run_cost_usd == pytest.approx(0.5)
    with pytest.raises(bench.EvaluationError, match="run|budget"):
        tracker.check()


@pytest.mark.ac("AC-8")
def test_budget_tracker_stops_at_the_total_cap() -> None:
    tracker = bench.BudgetTracker(budget(internal_limit=0.25, per_run_limit=10.0))
    tracker.start_run()
    tracker.add_usage(usage(0.30))

    assert tracker.total_cost_usd == pytest.approx(0.30)
    with pytest.raises(bench.EvaluationError, match="total|budget"):
        tracker.check()


@pytest.mark.ac("AC-8")
def test_budget_tracker_rejects_missing_cost() -> None:
    tracker = bench.BudgetTracker(budget())
    tracker.start_run()

    with pytest.raises(bench.EvaluationError, match="cost"):
        tracker.add_usage(usage(None))

    assert tracker.run_cost_usd == 0.0
    assert tracker.total_cost_usd == 0.0


@pytest.mark.ac("AC-8")
@pytest.mark.parametrize("cost", [-0.01, math.nan, math.inf])
def test_budget_tracker_rejects_negative_nan_or_infinite_cost(cost: float) -> None:
    tracker = bench.BudgetTracker(budget())
    tracker.start_run()

    with pytest.raises(bench.EvaluationError):
        tracker.add_usage(usage(cost))

    assert tracker.run_cost_usd == 0.0
    assert tracker.total_cost_usd == 0.0


@pytest.mark.ac("AC-8")
def test_run_canary_sends_three_fixed_minimal_probes_and_records_usage() -> None:
    tracker = bench.BudgetTracker(budget())
    tracker.start_run()
    model = ScriptedModel(
        [
            response(cost=0.001),
            response(cost=0.002),
            response(cost=0.003),
        ],
        generations=[generation_info() for _ in range(3)],
    )

    result = bench.run_canary(model, settings(), tracker, seed=1001)

    assert result.ok is True
    assert result.model == MODEL_ID
    assert result.provider == PROVIDER
    assert result.basis == "native"
    assert [sample.text for sample in result.samples] == list(bench.CANARY_TEXTS)
    assert all(sample.generation is not None for sample in result.samples)
    assert result.total_cost_usd == pytest.approx(0.006)
    assert tracker.run_cost_usd == pytest.approx(0.006)
    assert tracker.total_cost_usd == pytest.approx(0.006)
    assert len(model.calls) == 3
    assert [call[0][-1]["content"] for call in model.calls] == list(bench.CANARY_TEXTS)
    assert all(call[1].max_tokens == 1 for call in model.calls)
    assert all(call[1].model_id == MODEL_ID for call in model.calls)
    assert all(call[2] == 1001 for call in model.calls)
    assert all(
        sample.usage.cost_usd is not None and sample.usage.cost_usd > 0 for sample in result.samples
    )


@pytest.mark.ac("AC-8")
def test_run_canary_rejects_missing_usage() -> None:
    tracker = bench.BudgetTracker(budget())
    tracker.start_run()
    missing = bench.ModelResponse(
        text="ok",
        finish_reason="stop",
        usage=bench.Usage(
            prompt_tokens=None,
            completion_tokens=None,
            total_tokens=None,
            cached_tokens=None,
            reasoning_tokens=None,
            cost_usd=None,
            model=MODEL_ID,
            provider=PROVIDER,
        ),
        generation_id="gen-canary",
    )
    model = ScriptedModel([missing])

    with pytest.raises(bench.EvaluationError):
        bench.run_canary(model, settings(), tracker, seed=1001)


@pytest.mark.ac("AC-8")
def test_run_canary_rejects_inconsistent_usage() -> None:
    tracker = bench.BudgetTracker(budget())
    tracker.start_run()
    model = ScriptedModel([response(total_tokens=121)])

    with pytest.raises(bench.EvaluationError):
        bench.run_canary(model, settings(), tracker, seed=1001)


@pytest.mark.ac("AC-8")
def test_run_canary_requires_positive_cost() -> None:
    tracker = bench.BudgetTracker(budget())
    tracker.start_run()
    model = ScriptedModel([response(cost=0.0)])

    with pytest.raises(bench.EvaluationError, match="cost"):
        bench.run_canary(model, settings(), tracker, seed=1001)


@pytest.mark.ac("AC-8")
def test_run_canary_stops_at_the_per_run_budget() -> None:
    tracker = bench.BudgetTracker(budget(per_run_limit=0.5))
    tracker.start_run()
    model = ScriptedModel([response(cost=0.6)])

    with pytest.raises(bench.EvaluationError, match="budget|run"):
        bench.run_canary(model, settings(), tracker, seed=1001)

    assert len(model.calls) == 1


@pytest.mark.ac("AC-8")
def test_run_canary_rejects_unknown_usage_basis() -> None:
    tracker = bench.BudgetTracker(budget())
    tracker.start_run()
    model = ScriptedModel(
        [response(cost=0.001)],
        generations=[generation_info(prompt_tokens=80, native_prompt_tokens=90)],
    )

    with pytest.raises(bench.EvaluationError, match="basis|token"):
        bench.run_canary(model, settings(), tracker, seed=1001)


@pytest.mark.ac("AC-8")
def test_run_canary_requires_non_byok_usage() -> None:
    tracker = bench.BudgetTracker(budget())
    tracker.start_run()
    model = ScriptedModel(
        [response(cost=0.001, is_byok=True)],
        generations=[generation_info()],
    )

    with pytest.raises(bench.EvaluationError, match="byok"):
        bench.run_canary(model, settings(), tracker, seed=1001)
