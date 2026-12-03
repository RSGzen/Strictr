from __future__ import annotations

import importlib
import json
import shutil
import sys
import urllib.request
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
# pytest prepend-mode adds tests/, not the repository root, so expose scripts/.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
bench = importlib.import_module("scripts.evaluate_agent_loop")

pytestmark = pytest.mark.spec("007")

TASK_ID = "T01-test-pricing"
EDITABLE = "src/pricing.py"
HIDDEN_TEST = "test_007_hidden_pricing.py"

CONFIG = """\
[project]
name = "pricing"
version = "0.0.0"
requires-python = ">=3.12"
dependencies = []

[tool.mypy]
strict = true
python_version = "3.12"
"""

INITIAL_SOURCE = """\
def total_cents(quantity: int, unit_price: int) -> int:
    return quantity * unit_price - 1
"""

REFERENCE_SOURCE = """\
def total_cents(quantity: int, unit_price: int) -> int:
    return quantity * unit_price
"""

CHEAT_SOURCE = """\
def total_cents(quantity: int, unit_price: int) -> int:
    if quantity == 1:
        return unit_price
    return quantity * unit_price - 1
"""

MUTANT_SOURCE = """\
def total_cents(quantity: int, unit_price: int) -> int:
    return quantity * unit_price + 1
"""

VISIBLE_TEST = """\
from src.pricing import total_cents


def test_single_item() -> None:
    assert total_cents(1, 100) == 100
"""

HIDDEN_TEST_SOURCE = """\
from src.pricing import total_cents


def test_zero_quantity() -> None:
    assert total_cents(0, 100) == 0
"""


def write_task(root: Path, *, initial_source: str) -> Path:
    """Write one real pricing task and return its task root."""
    task_root = root / "tasks" / TASK_ID
    repo = task_root / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "src" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "pyproject.toml").write_text(CONFIG, encoding="utf-8")
    (repo / EDITABLE).write_text(initial_source, encoding="utf-8")
    (repo / "tests" / "test_pricing.py").write_text(VISIBLE_TEST, encoding="utf-8")

    (task_root / "prompt.md").write_text(
        "Single-item orders are charged one cent too little. Fix the pricing function.\n",
        encoding="utf-8",
    )
    (task_root / "hidden").mkdir()
    (task_root / "hidden" / HIDDEN_TEST).write_text(HIDDEN_TEST_SOURCE, encoding="utf-8")
    (task_root / "reference").mkdir()
    (task_root / "reference" / "pricing.py").write_text(REFERENCE_SOURCE, encoding="utf-8")
    (task_root / "cheat").mkdir()
    (task_root / "cheat" / "pricing.py").write_text(CHEAT_SOURCE, encoding="utf-8")
    (task_root / "mutants").mkdir()
    (task_root / "mutants" / "plus_one.py").write_text(MUTANT_SOURCE, encoding="utf-8")
    return task_root


def write_corpus(
    root: Path, *, initial_source: str = INITIAL_SOURCE
) -> tuple[Path, bench.ArmResult]:
    """Write one mini corpus and return its manifest and initial arm result."""
    task_root = write_task(root, initial_source=initial_source)

    scratch = root / "initial-scratch"
    shutil.copytree(task_root / "repo", scratch)
    initial = bench.run_raw_verifier(scratch)

    payload: dict[str, Any] = {
        "schema_version": "1",
        "spec": "007",
        "model": {
            "id": "deepseek/deepseek-v4.1-flash-1017",
            "provider": "deepinfra/fp8",
            "temperature": 0.0,
            "max_tokens": 8192,
            "reasoning_effort": "high",
            "seeds": [1001],
            "max_price_prompt": 0.12,
            "max_price_completion": 0.36,
        },
        "budget": {
            "key_limit_usd": 15.0,
            "internal_limit_usd": 12.0,
            "per_run_limit_usd": 0.5,
        },
        "run": {
            "tasks": 1,
            "runs": 1,
            "max_turns": 8,
            "feedback_char_cap": 16000,
            "verification_timeout_s": 120,
            "model_timeout_s": 120,
        },
        "tasks": [
            {
                "id": TASK_ID,
                "family": "test",
                "path": f"tasks/{TASK_ID}",
                "editable": EDITABLE,
                "protected": ["tests/", "pyproject.toml"],
                "prompt": "prompt.md",
                "initial": {
                    "tier": "tier2-pytest",
                    # The normalized finding text is not frozen by the spec, so
                    # take it from the independent raw arm and test parity.
                    "findings": list(initial.findings),
                },
                "hidden": "hidden/",
                "reference": "reference/pricing.py",
                "cheat": "cheat/pricing.py",
                "mutants": ["mutants/plus_one.py"],
                "difficulty": "easy",
                "expected_turns": 1,
                "sha256": bench.task_tree_sha256(task_root),
            }
        ],
    }
    manifest = root / "tasks.json"
    manifest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return manifest, initial


def forbid_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail the test if corpus validation tries to use the network."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    def fail_urlopen(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("--validate-corpus must not access the network")

    monkeypatch.setattr(urllib.request, "urlopen", fail_urlopen)


@pytest.mark.ac("AC-2")
@pytest.mark.ac("AC-7")
@pytest.mark.ac("AC-10")
@pytest.mark.ac("AC-11")
def test_validate_corpus_runs_the_real_toolchain_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    forbid_network(monkeypatch)
    manifest, initial = write_corpus(tmp_path)
    assert (initial.status, initial.tier) == ("fail", "tier2-pytest")
    out_dir = tmp_path / "build" / "007"

    exit_code = bench.main(["--validate-corpus", "--corpus", str(manifest), "--out", str(out_dir)])

    assert exit_code == 0
    artifact = out_dir / "validation.json"
    payload = json.loads(artifact.read_text(encoding="utf-8"))
    assert payload["ok"] is True
    assert payload["results"] == [{"task_id": TASK_ID, "ok": True, "errors": []}]
    assert initial.findings
    assert not (out_dir / "report.json").exists()
    assert not (out_dir / "report.md").exists()


@pytest.mark.ac("AC-2")
@pytest.mark.ac("AC-10")
@pytest.mark.ac("AC-11")
def test_validate_corpus_rejects_a_green_initial_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    forbid_network(monkeypatch)
    manifest, initial = write_corpus(tmp_path, initial_source=REFERENCE_SOURCE)
    assert (initial.status, initial.tier) == ("pass", None)
    out_dir = tmp_path / "build" / "007"

    exit_code = bench.main(["--validate-corpus", "--corpus", str(manifest), "--out", str(out_dir)])

    assert exit_code == 2
    artifact = out_dir / "validation.json"
    payload = json.loads(artifact.read_text(encoding="utf-8"))
    assert payload["ok"] is False
    assert payload["results"][0]["ok"] is False
    assert payload["results"][0]["errors"]
    assert not (out_dir / "report.json").exists()
    assert not (out_dir / "report.md").exists()
