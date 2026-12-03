from __future__ import annotations

import importlib
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
# pytest prepend-mode adds tests/, not the repository root, so expose scripts/.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
bench = importlib.import_module("scripts.evaluate_agent_loop")

pytestmark = pytest.mark.spec("007")


@pytest.mark.ac("AC-9")
def test_median_iqr_handles_odd_even_single_and_empty_inputs() -> None:
    assert bench.median_iqr([]) is None
    assert bench.median_iqr([7]) == (7.0, 7.0, 7.0)
    assert bench.median_iqr([4, 1, 5, 2, 3]) == (3.0, 2.0, 4.0)
    assert bench.median_iqr([4, 1, 3, 2]) == (2.5, 1.75, 3.25)


@pytest.mark.ac("AC-9")
@pytest.mark.parametrize(
    ("successes", "total", "expected"),
    [
        (0, 0, (0.0, 1.0)),
        (0, 10, (0.0, 0.2775401687666166)),
        (10, 10, (0.7224598312333834, 1.0)),
        (5, 10, (0.23658959361548731, 0.7634104063845126)),
        (8, 10, (0.49015684672072335, 0.9433190520193067)),
    ],
)
def test_wilson_interval_has_exact_bounds(
    successes: int, total: int, expected: tuple[float, float]
) -> None:
    lower, upper = bench.wilson_interval(successes, total)

    assert lower == pytest.approx(expected[0], abs=1e-12)
    assert upper == pytest.approx(expected[1], abs=1e-12)
    assert 0.0 <= lower <= upper <= 1.0


@pytest.mark.ac("AC-9")
@pytest.mark.parametrize(
    ("successes", "total"),
    [(-1, 10), (11, 10), (1, 0)],
)
def test_wilson_interval_rejects_impossible_counts(successes: int, total: int) -> None:
    with pytest.raises(ValueError):
        bench.wilson_interval(successes, total)


@pytest.mark.ac("AC-9")
@pytest.mark.parametrize(
    ("wins", "losses", "expected"),
    [
        (0, 0, 1.0),
        (8, 0, 0.0078125),
        (9, 1, 0.021484375),
        (8, 2, 0.109375),
    ],
)
def test_sign_test_p_value_is_exact(wins: int, losses: int, expected: float) -> None:
    assert bench.sign_test_p_value(wins, losses) == pytest.approx(expected, abs=1e-12)


@pytest.mark.ac("AC-9")
def test_sign_test_excludes_tied_pairs() -> None:
    summary = bench.paired_summary([1.0, 2.0, 3.0], [1.0, 4.0, 5.0])

    assert summary["pairs"] == 3
    assert summary["ties"] == 1
    assert summary["compact_wins"] == 2
    assert summary["raw_wins"] == 0
    # Two non-tied pairs, both compact wins: 2 * C(2, 0) / 2**2.
    assert summary["sign_test_p_value"] == pytest.approx(0.5)


@pytest.mark.ac("AC-9")
def test_survival_counts_exclude_censored_max_turn_runs() -> None:
    turns: list[int | None] = [1, 1, 2, 3, 5, 8, 8, None, None]

    counts = bench.survival_counts(turns)

    assert counts == {1: 2, 2: 3, 3: 4, 5: 5, 8: 6}
    assert bench.survival_counts([], checkpoints=(1, 2)) == {1: 0, 2: 0}
    assert bench.survival_counts([2, None], checkpoints=(1, 3)) == {1: 0, 3: 1}


@pytest.mark.ac("AC-9")
def test_paired_summary_counts_wins_losses_ties_and_median_delta() -> None:
    summary = bench.paired_summary([1.0, 2.0, 3.0], [2.0, 2.0, 4.0])

    assert summary["pairs"] == 3
    assert summary["compact_wins"] == 2
    assert summary["raw_wins"] == 0
    assert summary["ties"] == 1
    assert summary["median_compact"] == 2.0
    assert summary["median_raw"] == 2.0
    assert summary["median_delta"] == -1.0
    assert summary["sign_test_p_value"] == pytest.approx(0.5)


@pytest.mark.ac("AC-9")
def test_paired_summary_handles_empty_and_mismatched_inputs() -> None:
    empty = bench.paired_summary([], [])

    assert empty == {
        "pairs": 0,
        "compact_wins": 0,
        "raw_wins": 0,
        "ties": 0,
        "median_compact": None,
        "median_raw": None,
        "median_delta": None,
        "sign_test_p_value": 1.0,
    }
    with pytest.raises(ValueError):
        bench.paired_summary([1.0], [1.0, 2.0])


@pytest.mark.ac("AC-9")
def test_summarize_task_reports_arm_medians_survival_and_paired_counts() -> None:
    runs = [
        {
            "task_id": "T01",
            "arm": "raw",
            "run_index": 0,
            "turns": 2,
            "resolved": True,
            "total_tokens": 100,
            "cost_usd": 0.01,
        },
        {
            "task_id": "T01",
            "arm": "compact",
            "run_index": 0,
            "turns": 1,
            "resolved": True,
            "total_tokens": 80,
            "cost_usd": 0.008,
        },
        {
            "task_id": "T01",
            "arm": "raw",
            "run_index": 1,
            "turns": 8,
            "resolved": False,
            "total_tokens": 300,
            "cost_usd": 0.03,
        },
        {
            "task_id": "T01",
            "arm": "compact",
            "run_index": 1,
            "turns": 8,
            "resolved": False,
            "total_tokens": 200,
            "cost_usd": 0.02,
        },
    ]

    summary = bench.summarize_task("T01", runs)

    assert summary["task_id"] == "T01"
    raw = summary["arms"]["raw"]
    assert raw["runs"] == 2
    assert raw["resolved"] == 1
    assert raw["resolved_rate"] == 0.5
    assert raw["turns"] == {"median": 5.0, "q1": 3.5, "q3": 6.5}
    assert raw["tokens"] == {"median": 200.0, "q1": 150.0, "q3": 250.0}
    assert raw["cost_usd"] == pytest.approx(0.04)
    assert raw["survival"] == {1: 0, 2: 1, 3: 1, 5: 1, 8: 1}

    compact = summary["arms"]["compact"]
    assert compact["resolved_rate"] == 0.5
    assert compact["survival"] == {1: 1, 2: 1, 3: 1, 5: 1, 8: 1}

    assert summary["paired"]["turns"]["compact_wins"] == 1
    assert summary["paired"]["turns"]["raw_wins"] == 0
    assert summary["paired"]["turns"]["ties"] == 1
    assert summary["paired"]["tokens"]["compact_wins"] == 2
    assert summary["paired"]["tokens"]["ties"] == 0

    assert math.isfinite(summary["paired"]["tokens"]["sign_test_p_value"])
    json.dumps(summary)
