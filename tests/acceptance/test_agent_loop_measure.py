from __future__ import annotations

import importlib
import json
import shutil
import sys
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
# pytest prepend-mode adds tests/, not the repository root, so expose scripts/.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
bench = importlib.import_module("scripts.evaluate_agent_loop")

pytestmark = pytest.mark.spec("007")

API_KEY = "sk-or-test-key-007"
MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
PROVIDER = "deepinfra/fp8"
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


def write_corpus(root: Path) -> Path:
    """Write one real pricing task and return its manifest path."""
    task_root = root / "tasks" / TASK_ID
    repo = task_root / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "src" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "pyproject.toml").write_text(CONFIG, encoding="utf-8")
    (repo / EDITABLE).write_text(INITIAL_SOURCE, encoding="utf-8")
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
    (task_root / "cheat" / "pricing.py").write_text(REFERENCE_SOURCE, encoding="utf-8")
    (task_root / "mutants").mkdir()
    (task_root / "mutants" / "plus_one.py").write_text(
        "def total_cents(quantity: int, unit_price: int) -> int:\n"
        "    return quantity * unit_price + 1\n",
        encoding="utf-8",
    )

    scratch = root / "initial-scratch"
    shutil.copytree(repo, scratch)
    initial = bench.run_raw_verifier(scratch)

    payload: dict[str, Any] = {
        "schema_version": "1",
        "spec": "007",
        "model": {
            "id": MODEL_ID,
            "provider": PROVIDER,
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
    return manifest


def chat_body(*, cost: float = 0.001, finish_reason: str = "stop") -> bytes:
    """Build one OpenRouter chat body that returns the reference repair."""
    content = json.dumps({"path": EDITABLE, "content": REFERENCE_SOURCE})
    payload = {
        "id": "gen-007",
        "model": MODEL_ID,
        "provider": PROVIDER,
        "choices": [
            {
                "message": {"role": "assistant", "content": content},
                "finish_reason": finish_reason,
            }
        ],
        "usage": {
            "prompt_tokens": 100,
            "completion_tokens": 20,
            "total_tokens": 120,
            "cost": cost,
            "provider_name": PROVIDER,
            "is_byok": False,
            "prompt_tokens_details": {"cached_tokens": 0},
            "completion_tokens_details": {"reasoning_tokens": 0},
        },
    }
    return json.dumps(payload).encode("utf-8")


def endpoint_body() -> bytes:
    """Build one OpenRouter model endpoint listing body."""
    payload = {
        "data": {
            "id": MODEL_ID,
            "endpoints": [
                {
                    "name": PROVIDER,
                    "provider_name": PROVIDER,
                    "quantization": "fp8",
                    "pricing": {"prompt": "0.12", "completion": "0.36"},
                    "supported_parameters": ["temperature", "seed", "reasoning"],
                }
            ],
        }
    }
    return json.dumps(payload).encode("utf-8")


def key_body() -> bytes:
    """Build one OpenRouter key metadata body."""
    return json.dumps({"data": {"limit": 15.0, "limit_remaining": 14.5, "usage": 0.5}}).encode(
        "utf-8"
    )


def generation_body() -> bytes:
    """Build one OpenRouter generation metadata body."""
    return json.dumps(
        {
            "data": {
                "id": "gen-007",
                "model": MODEL_ID,
                "provider_name": PROVIDER,
                "is_byok": False,
                "tokens_prompt": 100,
                "tokens_completion": 20,
                "native_tokens_prompt": 100,
                "native_tokens_completion": 20,
                "total_cost": 0.001,
            }
        }
    ).encode("utf-8")


def successful_route(method: str, url: str) -> bench.HttpResponse:
    """Serve a successful preflight, chat, and generation sequence."""
    if url.endswith("/chat/completions"):
        return bench.HttpResponse(200, chat_body())
    if url.endswith("/endpoints"):
        return bench.HttpResponse(200, endpoint_body())
    if url.endswith("/key"):
        return bench.HttpResponse(200, key_body())
    if "/generation" in url:
        return bench.HttpResponse(200, generation_body())
    raise AssertionError(f"unexpected URL: {url}")


class RouteTransport:
    """Dispatch fake responses by URL and record every call."""

    def __init__(self, handler: Callable[[str, str], bench.HttpResponse]) -> None:
        self.handler = handler
        self.calls: list[dict[str, Any]] = []

    def request(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        body: bytes | None,
        timeout: float,
    ) -> bench.HttpResponse:
        self.calls.append(
            {
                "method": method,
                "url": url,
                "headers": dict(headers),
                "body": body,
                "timeout": timeout,
            }
        )
        return self.handler(method, url)

    @property
    def chat_calls(self) -> list[dict[str, Any]]:
        """Return the recorded chat completion calls."""
        return [call for call in self.calls if call["url"].endswith("/chat/completions")]


def block_urlopen(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail the test if any code reaches urllib directly."""

    def fail_urlopen(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the harness must use the fake transport, not the network")

    monkeypatch.setattr(urllib.request, "urlopen", fail_urlopen)
    if hasattr(bench, "urlopen"):
        monkeypatch.setattr(bench, "urlopen", fail_urlopen)


def prepare(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path, Path, RouteTransport]:
    """Write the corpus and env, install the fake transport, and set CLI defaults."""
    manifest = write_corpus(tmp_path)
    out_dir = tmp_path / "build" / "007"
    committed = tmp_path / "docs" / "evaluations" / "007-agent-loop.md"
    env_path = tmp_path / ".env"
    env_path.write_text(f"{bench.OPENROUTER_ENV_VAR}={API_KEY}\n", encoding="utf-8")

    monkeypatch.setattr(bench, "DEFAULT_CORPUS", manifest)
    monkeypatch.setattr(bench, "DEFAULT_OUT", out_dir)
    monkeypatch.setattr(bench, "DEFAULT_REPORT", committed)
    monkeypatch.setattr(bench, "DEFAULT_ENV_FILE", env_path)
    monkeypatch.delenv(bench.OPENROUTER_ENV_VAR, raising=False)

    transport = RouteTransport(successful_route)
    monkeypatch.setattr(bench, "UrllibTransport", lambda: transport)
    block_urlopen(monkeypatch)
    return manifest, out_dir, committed, transport


def assert_no_scored_report(out_dir: Path, committed: Path) -> None:
    """Assert that no scored report was written."""
    assert not (out_dir / "report.json").exists()
    assert not (out_dir / "report.md").exists()
    assert not committed.exists()


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-9")
@pytest.mark.ac("AC-11")
def test_probe_writes_the_probe_artifact_without_a_scored_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, out_dir, committed, transport = prepare(tmp_path, monkeypatch)

    exit_code = bench.main(["--probe", "--tasks", "1"])

    assert exit_code == 0
    artifact = out_dir / "probe.json"
    payload = json.loads(artifact.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1"
    assert payload["spec"] == "007"
    assert payload["ok"] is True
    assert payload["model"] == MODEL_ID
    assert payload["provider"] == PROVIDER
    assert len(payload["samples"]) == 3
    assert {sample["kind"] for sample in payload["samples"]} == {
        "baseline",
        "raw",
        "compact",
    }
    assert API_KEY not in artifact.read_text(encoding="utf-8")
    assert_no_scored_report(out_dir, committed)
    assert len(transport.chat_calls) == 3


@pytest.mark.ac("AC-9")
@pytest.mark.ac("AC-10")
@pytest.mark.ac("AC-11")
def test_pilot_writes_only_its_separate_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, out_dir, committed, _ = prepare(tmp_path, monkeypatch)
    pilot_out = out_dir.parent / f"{out_dir.name}-pilot"

    exit_code = bench.main(["--pilot", "--tasks", "1", "--runs", "1"])

    assert exit_code == 0
    assert (pilot_out / "report.json").is_file()
    assert (pilot_out / "report.md").is_file()
    payload = json.loads((pilot_out / "report.json").read_text(encoding="utf-8"))
    assert payload["mode"] == "pilot"
    assert payload["run_settings"]["runs"] == 1
    assert payload["corpus"]["task_count"] == 1
    assert "pilot" in (pilot_out / "report.md").read_text(encoding="utf-8").lower()
    assert_no_scored_report(out_dir, committed)
    assert not (out_dir / "probe.json").exists()


@pytest.mark.ac("AC-3")
@pytest.mark.ac("AC-10")
def test_measure_records_a_truncated_run_without_aborting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, out_dir, committed, _ = prepare(tmp_path, monkeypatch)
    assert bench.main(["--probe", "--tasks", "1"]) == 0

    def truncated_route(method: str, url: str) -> bench.HttpResponse:
        if url.endswith("/chat/completions"):
            return bench.HttpResponse(200, chat_body(finish_reason="length"))
        return successful_route(method, url)

    truncated_transport = RouteTransport(truncated_route)
    monkeypatch.setattr(bench, "UrllibTransport", lambda: truncated_transport)

    exit_code = bench.main(["--measure", "--tasks", "1", "--runs", "1"])

    assert exit_code == 2
    payload = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert payload["valid"] is False
    assert payload["incomplete"] is True
    assert payload["summary"]["invalid_runs"] >= 1
    assert (out_dir / "report.md").is_file()
    assert committed.is_file()


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-10")
def test_measure_budget_stop_writes_an_incomplete_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, out_dir, committed, _ = prepare(tmp_path, monkeypatch)
    assert bench.main(["--probe", "--tasks", "1"]) == 0

    def high_cost_route(method: str, url: str) -> bench.HttpResponse:
        if url.endswith("/chat/completions"):
            return bench.HttpResponse(200, chat_body(cost=0.6))
        return successful_route(method, url)

    high_transport = RouteTransport(high_cost_route)
    monkeypatch.setattr(bench, "UrllibTransport", lambda: high_transport)

    exit_code = bench.main(["--measure", "--tasks", "1", "--runs", "1"])

    assert exit_code == 2
    payload = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert payload["valid"] is False
    assert payload["incomplete"] is True
    assert "budget" in payload["summary"]["budget_stop"].lower()
    assert (out_dir / "report.md").is_file()
    assert committed.is_file()


@pytest.mark.ac("AC-9")
@pytest.mark.ac("AC-10")
@pytest.mark.ac("AC-11")
def test_measure_writes_json_markdown_and_the_committed_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, out_dir, committed, _ = prepare(tmp_path, monkeypatch)
    assert bench.main(["--probe", "--tasks", "1"]) == 0

    exit_code = bench.main(["--measure", "--tasks", "1", "--runs", "1"])

    assert exit_code == 0
    json_path = out_dir / "report.json"
    build_markdown = out_dir / "report.md"
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1"
    assert payload["mode"] == "measure"
    assert payload["run_settings"]["runs"] == 1
    assert payload["summary"]["runs_total"] == 2
    assert payload["summary"]["resolved"] == 2
    assert payload["summary"]["tool_false_passes"] == 0
    assert len(payload["runs"]) == 2
    assert len(payload["tasks"]) == 1
    assert build_markdown.is_file()
    assert committed.is_file()
    assert build_markdown.read_text(encoding="utf-8") == committed.read_text(encoding="utf-8")

    for text in (json_path.read_text(encoding="utf-8"), committed.read_text(encoding="utf-8")):
        assert str(tmp_path) not in text
        assert API_KEY not in text
        assert "## Limitations" in text
        assert "## Interpretation" in text


@pytest.mark.ac("AC-10")
@pytest.mark.ac("AC-11")
def test_measure_without_a_probe_exits_two_without_a_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, out_dir, committed, transport = prepare(tmp_path, monkeypatch)

    exit_code = bench.main(["--measure", "--tasks", "1", "--runs", "1"])

    assert exit_code == 2
    assert_no_scored_report(out_dir, committed)
    assert transport.chat_calls == []


@pytest.mark.ac("AC-7")
@pytest.mark.ac("AC-10")
@pytest.mark.ac("AC-11")
def test_measure_records_a_tool_false_pass_and_exits_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, out_dir, committed, _ = prepare(tmp_path, monkeypatch)
    assert bench.main(["--probe", "--tasks", "1"]) == 0

    def failing_checks(project: Path, *, hidden: bool = False) -> bench.CheckResult:
        return bench.CheckResult(
            ruff_ok=False,
            mypy_ok=False,
            visible_tests_ok=False,
            hidden_tests_ok=False,
            errors=("forced oracle failure",),
        )

    monkeypatch.setattr(bench, "run_toolchain_checks", failing_checks)

    exit_code = bench.main(["--measure", "--tasks", "1", "--runs", "1"])

    assert exit_code == 1
    payload = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert payload["valid"] is True
    assert payload["summary"]["tool_false_passes"] >= 1
    report_text = (out_dir / "report.md").read_text(encoding="utf-8").lower()
    assert "tool false pass" in report_text
    assert committed.is_file()
