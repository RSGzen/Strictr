from __future__ import annotations

import importlib
import json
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

TASK_ID = "T01-syntax-short"


def write_corpus(root: Path) -> Path:
    """Write one valid mini corpus and return the manifest path."""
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

    payload = {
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
        "tasks": [
            {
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
                "sha256": bench.task_tree_sha256(task_root),
            }
        ],
    }
    manifest_path = root / "tasks.json"
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")
    return manifest_path


def patch_validator(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """Replace the offline validator and return its call log."""
    calls: list[Any] = []

    def fake_validate(corpus: Any, **kwargs: Any) -> tuple[Any, ...]:
        calls.append(corpus)
        return (bench.ValidationResult(task_id=TASK_ID, ok=True, errors=()),)

    monkeypatch.setattr(bench, "validate_corpus", fake_validate)
    return calls


@pytest.mark.ac("AC-1")
@pytest.mark.ac("AC-11")
def test_validate_corpus_exits_zero_and_writes_artifact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest_path = write_corpus(tmp_path)
    out_dir = tmp_path / "build" / "007"
    calls = patch_validator(monkeypatch)

    exit_code = bench.main(
        ["--validate-corpus", "--corpus", str(manifest_path), "--out", str(out_dir)]
    )

    assert exit_code == 0
    assert calls
    assert calls[0].tasks[0].id == TASK_ID
    artifact = out_dir / "validation.json"
    assert artifact.is_file()
    payload = json.loads(artifact.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1"
    assert payload["spec"] == "007"
    assert payload["ok"] is True
    assert payload["results"][0]["task_id"] == TASK_ID
    assert payload["results"][0]["ok"] is True


@pytest.mark.ac("AC-1")
@pytest.mark.ac("AC-11")
def test_validate_corpus_rejects_stale_corpus(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest_path = write_corpus(tmp_path)
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["tasks"][0]["reference"] = "reference/missing.py"
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")
    out_dir = tmp_path / "build" / "007"

    exit_code = bench.main(
        ["--validate-corpus", "--corpus", str(manifest_path), "--out", str(out_dir)]
    )

    assert exit_code == 2
    captured = capsys.readouterr()
    assert captured.err.strip()
    assert "reference" in captured.err.lower() or "corpus" in captured.err.lower()
    artifact = out_dir / "validation.json"
    assert artifact.is_file()
    payload = json.loads(artifact.read_text(encoding="utf-8"))
    assert payload["ok"] is False
    assert payload["results"][0]["ok"] is False
    assert payload["results"][0]["errors"]
    assert not (out_dir / "report.json").exists()
    assert not (out_dir / "report.md").exists()


@pytest.mark.ac("AC-1")
@pytest.mark.ac("AC-11")
def test_validate_corpus_is_offline_without_api_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest_path = write_corpus(tmp_path)
    out_dir = tmp_path / "build" / "007"
    calls = patch_validator(monkeypatch)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    def fail_urlopen(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("validate-corpus must not access the network")

    monkeypatch.setattr(urllib.request, "urlopen", fail_urlopen)
    if hasattr(bench, "urlopen"):
        monkeypatch.setattr(bench, "urlopen", fail_urlopen)

    exit_code = bench.main(
        ["--validate-corpus", "--corpus", str(manifest_path), "--out", str(out_dir)]
    )

    assert exit_code == 0
    assert calls
    assert (out_dir / "validation.json").is_file()
