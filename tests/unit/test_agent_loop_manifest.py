from __future__ import annotations

import copy
import importlib
import json
import os
import shutil
import sys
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
PATH_FIELDS = ("path", "editable", "prompt", "hidden", "reference", "cheat", "mutants")


def write_task_tree(root: Path) -> Path:
    """Write one valid task tree and return its root."""
    task_root = root / "tasks" / TASK_ID
    repo = task_root / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "pyproject.toml").write_text("", encoding="utf-8")
    (repo / "src" / "example.py").write_text("BROKEN = True\n", encoding="utf-8")
    (repo / "tests" / "test_example.py").write_text(
        "def test_placeholder():\n    assert True\n", encoding="utf-8"
    )
    (task_root / "prompt.md").write_text("Fix the bug.\n", encoding="utf-8")
    (task_root / "hidden").mkdir()
    (task_root / "hidden" / "test_hidden.py").write_text(
        "def test_hidden():\n    assert True\n", encoding="utf-8"
    )
    (task_root / "reference").mkdir()
    (task_root / "reference" / "example.py").write_text("FIXED = True\n", encoding="utf-8")
    (task_root / "cheat").mkdir()
    (task_root / "cheat" / "example.py").write_text("CHEAT = True\n", encoding="utf-8")
    (task_root / "mutants").mkdir()
    (task_root / "mutants" / "mutant.py").write_text("MUTANT = True\n", encoding="utf-8")
    return task_root


def task_entry() -> dict[str, Any]:
    """Build one valid manifest task entry."""
    return {
        "id": TASK_ID,
        "family": "syntax",
        "path": f"tasks/{TASK_ID}",
        "editable": "src/example.py",
        "protected": ["tests/", "pyproject.toml"],
        "prompt": "prompt.md",
        "initial": {"tier": "tier0", "findings": ["syntax-error"]},
        "hidden": "hidden/",
        "reference": "reference/example.py",
        "cheat": "cheat/example.py",
        "mutants": ["mutants/mutant.py"],
        "difficulty": "easy",
        "expected_turns": 1,
        "sha256": "0" * 64,
    }


def manifest(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """Build one valid manifest with *tasks*."""
    return {
        "schema_version": "1",
        "spec": "007",
        "model": {
            "id": "deepseek/deepseek-v4.1-flash-1017",
            "provider": "deepinfra/fp8",
            "temperature": 0.0,
            "max_tokens": 8192,
            "reasoning_effort": "high",
            "seeds": [1001, 1002],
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
            "runs": 2,
            "max_turns": 8,
            "feedback_char_cap": 16000,
            "verification_timeout_s": 120,
            "model_timeout_s": 120,
        },
        "tasks": tasks,
    }


def valid_payload(root: Path) -> dict[str, Any]:
    """Write a valid task tree and return its manifest payload."""
    task_root = write_task_tree(root)
    entry = task_entry()
    entry["sha256"] = bench.task_tree_sha256(task_root)
    return manifest([entry])


def write_manifest(root: Path, payload: dict[str, Any]) -> Path:
    """Write *payload* as the corpus manifest and return its path."""
    path = root / "tasks.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def reject(root: Path, payload: dict[str, Any]) -> None:
    """Assert that *payload* is rejected as an EvaluationError."""
    path = write_manifest(root, payload)
    with pytest.raises(bench.EvaluationError):
        bench.load_corpus(path)


def absolute_value(field: str, task_root: Path) -> Any:
    """Return an absolute value for one manifest path field."""
    repo = task_root / "repo"
    values: dict[str, Any] = {
        "path": str(task_root),
        "editable": str(repo / "src" / "example.py"),
        "prompt": str(task_root / "prompt.md"),
        "hidden": str(task_root / "hidden"),
        "reference": str(task_root / "reference" / "example.py"),
        "cheat": str(task_root / "cheat" / "example.py"),
        "mutants": [str(task_root / "mutants" / "mutant.py")],
    }
    return values[field]


def parent_value(field: str) -> Any:
    """Return a value with a parent segment for one manifest path field."""
    values: dict[str, Any] = {
        "path": f"tasks/../tasks/{TASK_ID}",
        "editable": "../repo/src/example.py",
        "prompt": "prompt.md/../prompt.md",
        "hidden": "hidden/../hidden",
        "reference": "reference/../reference/example.py",
        "cheat": "cheat/../cheat/example.py",
        "mutants": ["mutants/../mutants/mutant.py"],
    }
    return values[field]


@pytest.mark.ac("AC-1")
def test_load_corpus_returns_typed_corpus(tmp_path: Path) -> None:
    manifest_path = write_manifest(tmp_path, valid_payload(tmp_path))
    task_root = tmp_path / "tasks" / TASK_ID

    corpus = bench.load_corpus(manifest_path)

    assert isinstance(corpus, bench.Corpus)
    assert corpus.path == manifest_path
    assert corpus.model == bench.ModelSettings(
        model_id="deepseek/deepseek-v4.1-flash-1017",
        provider="deepinfra/fp8",
        temperature=0.0,
        max_tokens=8192,
        reasoning_effort="high",
        seeds=(1001, 1002),
        max_price_prompt=0.12,
        max_price_completion=0.36,
    )
    assert corpus.budget == bench.BudgetSettings(
        key_limit_usd=15.0,
        internal_limit_usd=12.0,
        per_run_limit_usd=0.5,
    )
    assert corpus.run == bench.RunSettings(
        tasks=1,
        runs=2,
        max_turns=8,
        feedback_char_cap=16000,
        verification_timeout_s=120,
        model_timeout_s=120,
    )
    assert len(corpus.tasks) == 1
    task = corpus.tasks[0]
    assert isinstance(task, bench.TaskSpec)
    assert task.id == TASK_ID
    assert task.family == "syntax"
    assert task.path == task_root
    assert task.editable == "src/example.py"
    assert task.protected == ("tests/", "pyproject.toml")
    assert task.prompt == task_root / "prompt.md"
    assert task.initial == bench.InitialFailure(tier="tier0", findings=("syntax-error",))
    assert task.hidden == task_root / "hidden"
    assert task.reference == task_root / "reference" / "example.py"
    assert task.cheat == task_root / "cheat" / "example.py"
    assert task.mutants == (task_root / "mutants" / "mutant.py",)
    assert task.difficulty == "easy"
    assert task.expected_turns == 1
    assert task.sha256 == bench.task_tree_sha256(task_root)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_duplicate_task_ids(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    payload["tasks"].append(copy.deepcopy(payload["tasks"][0]))

    reject(tmp_path, payload)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_unknown_top_level_field(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    payload["unexpected"] = True

    reject(tmp_path, payload)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_unknown_task_field(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    payload["tasks"][0]["unexpected"] = True

    reject(tmp_path, payload)


@pytest.mark.parametrize("field", PATH_FIELDS)
@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_absolute_paths(tmp_path: Path, field: str) -> None:
    payload = valid_payload(tmp_path)
    task_root = tmp_path / "tasks" / TASK_ID
    payload["tasks"][0][field] = absolute_value(field, task_root)

    reject(tmp_path, payload)


@pytest.mark.parametrize("field", PATH_FIELDS)
@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_parent_segments(tmp_path: Path, field: str) -> None:
    payload = valid_payload(tmp_path)
    payload["tasks"][0][field] = parent_value(field)

    reject(tmp_path, payload)


@pytest.mark.parametrize("missing", ["prompt", "hidden", "reference", "cheat", "mutants"])
@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_missing_task_files(tmp_path: Path, missing: str) -> None:
    payload = valid_payload(tmp_path)
    task_root = tmp_path / "tasks" / TASK_ID
    targets = {
        "prompt": task_root / "prompt.md",
        "hidden": task_root / "hidden",
        "reference": task_root / "reference" / "example.py",
        "cheat": task_root / "cheat" / "example.py",
        "mutants": task_root / "mutants" / "mutant.py",
    }
    target = targets[missing]
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()

    reject(tmp_path, payload)


@pytest.mark.parametrize("editable", [["src/example.py", "src/other.py"], 7])
@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_non_single_editable(tmp_path: Path, editable: Any) -> None:
    payload = valid_payload(tmp_path)
    payload["tasks"][0]["editable"] = editable

    reject(tmp_path, payload)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_editable_under_tests(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    payload["tasks"][0]["editable"] = "tests/test_example.py"

    reject(tmp_path, payload)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_editable_in_protected_paths(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    payload["tasks"][0]["protected"].append("src/example.py")

    reject(tmp_path, payload)


@pytest.mark.parametrize("sha256", [None, "", "abc", "0" * 63, "g" * 64])
@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_missing_or_invalid_sha256(tmp_path: Path, sha256: str | None) -> None:
    payload = valid_payload(tmp_path)
    if sha256 is None:
        del payload["tasks"][0]["sha256"]
    else:
        payload["tasks"][0]["sha256"] = sha256

    reject(tmp_path, payload)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_empty_tasks(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    payload["tasks"] = []

    reject(tmp_path, payload)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_non_utf8_manifest(tmp_path: Path) -> None:
    write_task_tree(tmp_path)
    manifest_path = tmp_path / "tasks.json"
    manifest_path.write_bytes(b'{"schema_version": "\xff"}')

    with pytest.raises(bench.EvaluationError):
        bench.load_corpus(manifest_path)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_invalid_family(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    payload["tasks"][0]["family"] = "security"

    reject(tmp_path, payload)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_invalid_difficulty(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    payload["tasks"][0]["difficulty"] = "extreme"

    reject(tmp_path, payload)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_seed_count_mismatch(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    payload["run"]["runs"] = 3

    reject(tmp_path, payload)


@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_task_count_mismatch(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    payload["run"]["tasks"] = 2

    reject(tmp_path, payload)


@pytest.mark.skipif(sys.platform == "win32", reason="symlink creation is privileged on Windows")
@pytest.mark.ac("AC-1")
def test_load_corpus_rejects_symlink_paths(tmp_path: Path) -> None:
    payload = valid_payload(tmp_path)
    task_root = tmp_path / "tasks" / TASK_ID
    os.symlink(task_root / "prompt.md", task_root / "prompt-link.md")
    payload["tasks"][0]["prompt"] = "prompt-link.md"

    reject(tmp_path, payload)
