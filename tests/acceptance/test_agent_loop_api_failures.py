from __future__ import annotations

import importlib
import json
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
            "id": MODEL_ID,
            "provider": PROVIDER,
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


def chat_body(
    *,
    text: str = "ok",
    model: str = MODEL_ID,
    provider: str = PROVIDER,
    include_usage: bool = True,
    cost: float = 0.001,
) -> bytes:
    """Build one OpenRouter chat completion body."""
    payload: dict[str, Any] = {
        "id": "gen-1",
        "model": model,
        "provider": provider,
        "choices": [
            {
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }
        ],
    }
    if include_usage:
        payload["usage"] = {
            "prompt_tokens": 100,
            "completion_tokens": 20,
            "total_tokens": 120,
            "cost": cost,
            "provider_name": provider,
            "is_byok": False,
            "prompt_tokens_details": {"cached_tokens": 10},
            "completion_tokens_details": {"reasoning_tokens": 5},
        }
    return json.dumps(payload).encode("utf-8")


def generation_body(
    *,
    prompt_tokens: int | None = 10,
    completion_tokens: int | None = 2,
    native_prompt_tokens: int | None = 100,
    native_completion_tokens: int | None = 20,
    cost: float | None = 0.002,
) -> bytes:
    """Build one OpenRouter generation metadata body."""
    data: dict[str, Any] = {
        "id": "gen-1",
        "model": MODEL_ID,
        "provider_name": PROVIDER,
        "is_byok": False,
    }
    for key, value in (
        ("tokens_prompt", prompt_tokens),
        ("tokens_completion", completion_tokens),
        ("native_tokens_prompt", native_prompt_tokens),
        ("native_tokens_completion", native_completion_tokens),
        ("total_cost", cost),
    ):
        if value is not None:
            data[key] = value
    return json.dumps({"data": data}).encode("utf-8")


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
    payload = {
        "data": {
            "limit": 15.0,
            "limit_remaining": 14.5,
            "usage": 0.5,
        }
    }
    return json.dumps(payload).encode("utf-8")


def error_body(status: int) -> bytes:
    """Build one OpenRouter error body."""
    return json.dumps(
        {"error": {"message": f"request failed with HTTP {status}", "code": status}}
    ).encode("utf-8")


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

    @property
    def generation_calls(self) -> list[dict[str, Any]]:
        """Return the recorded generation lookup calls."""
        return [call for call in self.calls if "/generation" in call["url"]]


def successful_route(method: str, url: str) -> bench.HttpResponse:
    """Serve a successful preflight and chat sequence."""
    if url.endswith("/chat/completions"):
        return bench.HttpResponse(200, chat_body())
    if url.endswith("/endpoints"):
        return bench.HttpResponse(200, endpoint_body())
    if url.endswith("/key"):
        return bench.HttpResponse(200, key_body())
    if "/generation" in url:
        return bench.HttpResponse(200, generation_body())
    raise AssertionError(f"unexpected URL: {url}")


def prepare_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    key: str = API_KEY,
) -> Path:
    """Write a temp .env, remove the real environment key, and point the CLI at it."""
    env_path = tmp_path / ".env"
    env_path.write_text(f"{bench.OPENROUTER_ENV_VAR}={key}\n", encoding="utf-8")
    monkeypatch.setattr(bench, "DEFAULT_ENV_FILE", env_path)
    monkeypatch.delenv(bench.OPENROUTER_ENV_VAR, raising=False)
    return env_path


def install_transport(
    monkeypatch: pytest.MonkeyPatch,
    transport: RouteTransport,
) -> None:
    """Make the CLI construct the fake transport."""
    monkeypatch.setattr(bench, "UrllibTransport", lambda: transport)


def block_urlopen(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail the test if any code reaches urllib directly."""

    def fail_urlopen(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the canary tests must not access the network")

    monkeypatch.setattr(urllib.request, "urlopen", fail_urlopen)
    if hasattr(bench, "urlopen"):
        monkeypatch.setattr(bench, "urlopen", fail_urlopen)


def run_canary(manifest_path: Path, out_dir: Path) -> int:
    """Run the canary CLI mode against a temp corpus."""
    return bench.main(["--canary", "--corpus", str(manifest_path), "--out", str(out_dir)])


def assert_no_scored_report(out_dir: Path) -> None:
    """Assert that no scored report was written."""
    assert not (out_dir / "report.json").exists()
    assert not (out_dir / "report.md").exists()


def assert_key_not_echoed(key: str, stdout: str, stderr: str, out_dir: Path) -> None:
    """Assert that a key never reaches output or a written artifact."""
    assert key not in stdout
    assert key not in stderr
    if out_dir.exists():
        for path in out_dir.rglob("*"):
            if path.is_file():
                assert key not in path.read_text(encoding="utf-8", errors="ignore")


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-11")
def test_canary_without_api_key_exits_two_without_network(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    manifest_path = write_corpus(tmp_path)
    out_dir = tmp_path / "build" / "007"
    monkeypatch.setattr(bench, "DEFAULT_CORPUS", manifest_path)
    monkeypatch.setattr(bench, "DEFAULT_OUT", out_dir)
    monkeypatch.setattr(bench, "DEFAULT_ENV_FILE", tmp_path / "missing.env")
    monkeypatch.delenv(bench.OPENROUTER_ENV_VAR, raising=False)
    block_urlopen(monkeypatch)

    exit_code = bench.main(["--canary"])

    assert exit_code == 2
    captured = capsys.readouterr()
    assert bench.OPENROUTER_ENV_VAR in captured.err
    assert ".env" in captured.err
    assert_no_scored_report(out_dir)


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-11")
def test_canary_succeeds_with_fake_transport_and_temp_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    manifest_path = write_corpus(tmp_path)
    out_dir = tmp_path / "build" / "007"
    transport = RouteTransport(successful_route)
    prepare_env(tmp_path, monkeypatch)
    install_transport(monkeypatch, transport)
    block_urlopen(monkeypatch)

    exit_code = run_canary(manifest_path, out_dir)

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "canary" in captured.out.lower()
    assert "ok" in captured.out.lower()
    assert_key_not_echoed(API_KEY, captured.out, captured.err, out_dir)
    assert_no_scored_report(out_dir)
    assert len(transport.chat_calls) == 3
    for call in transport.chat_calls:
        assert isinstance(call["body"], bytes)
        assert json.loads(call["body"])["max_tokens"] == 1


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-11")
@pytest.mark.parametrize("status", [401, 403])
def test_canary_auth_failure_exits_two_and_redacts_the_key(
    status: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    manifest_path = write_corpus(tmp_path)
    out_dir = tmp_path / "build" / "007"

    def handler(method: str, url: str) -> bench.HttpResponse:
        if url.endswith("/chat/completions"):
            return bench.HttpResponse(status, error_body(status))
        return successful_route(method, url)

    transport = RouteTransport(handler)
    prepare_env(tmp_path, monkeypatch)
    install_transport(monkeypatch, transport)
    block_urlopen(monkeypatch)
    monkeypatch.setattr(bench.time, "sleep", lambda _: None)

    exit_code = run_canary(manifest_path, out_dir)

    assert exit_code == 2
    captured = capsys.readouterr()
    assert str(status) in captured.err
    assert_key_not_echoed(API_KEY, captured.out, captured.err, out_dir)
    assert_no_scored_report(out_dir)
    assert len(transport.chat_calls) == 1
    assert transport.generation_calls == []


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-11")
def test_canary_exhausted_rate_limit_exits_two(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    manifest_path = write_corpus(tmp_path)
    out_dir = tmp_path / "build" / "007"

    def handler(method: str, url: str) -> bench.HttpResponse:
        if url.endswith("/chat/completions"):
            return bench.HttpResponse(429, error_body(429))
        return successful_route(method, url)

    transport = RouteTransport(handler)
    prepare_env(tmp_path, monkeypatch)
    install_transport(monkeypatch, transport)
    block_urlopen(monkeypatch)
    monkeypatch.setattr(bench.time, "sleep", lambda _: None)

    exit_code = run_canary(manifest_path, out_dir)

    assert exit_code == 2
    captured = capsys.readouterr()
    assert "429" in captured.err
    assert_key_not_echoed(API_KEY, captured.out, captured.err, out_dir)
    assert_no_scored_report(out_dir)
    assert len(transport.chat_calls) == 4


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-11")
def test_canary_provider_mismatch_exits_two_without_generation_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    manifest_path = write_corpus(tmp_path)
    out_dir = tmp_path / "build" / "007"

    def handler(method: str, url: str) -> bench.HttpResponse:
        if url.endswith("/chat/completions"):
            return bench.HttpResponse(200, chat_body(model="other/model"))
        return successful_route(method, url)

    transport = RouteTransport(handler)
    prepare_env(tmp_path, monkeypatch)
    install_transport(monkeypatch, transport)
    block_urlopen(monkeypatch)

    exit_code = run_canary(manifest_path, out_dir)

    assert exit_code == 2
    captured = capsys.readouterr()
    assert "model" in captured.err.lower() or "provider" in captured.err.lower()
    assert_key_not_echoed(API_KEY, captured.out, captured.err, out_dir)
    assert_no_scored_report(out_dir)
    assert len(transport.chat_calls) == 1
    assert transport.generation_calls == []


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-11")
def test_canary_missing_usage_exits_two_without_scored_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    manifest_path = write_corpus(tmp_path)
    out_dir = tmp_path / "build" / "007"

    def handler(method: str, url: str) -> bench.HttpResponse:
        if url.endswith("/chat/completions"):
            return bench.HttpResponse(200, chat_body(include_usage=False))
        if "/generation" in url:
            return bench.HttpResponse(
                200,
                generation_body(prompt_tokens=None, completion_tokens=None),
            )
        return successful_route(method, url)

    transport = RouteTransport(handler)
    prepare_env(tmp_path, monkeypatch)
    install_transport(monkeypatch, transport)
    block_urlopen(monkeypatch)

    exit_code = run_canary(manifest_path, out_dir)

    assert exit_code == 2
    captured = capsys.readouterr()
    assert "usage" in captured.err.lower() or "token" in captured.err.lower()
    assert_key_not_echoed(API_KEY, captured.out, captured.err, out_dir)
    assert_no_scored_report(out_dir)
    assert len(transport.chat_calls) == 1
    assert len(transport.generation_calls) == 1


@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-11")
def test_canary_budget_stop_exits_two_without_scored_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    manifest_path = write_corpus(tmp_path)
    out_dir = tmp_path / "build" / "007"

    def handler(method: str, url: str) -> bench.HttpResponse:
        if url.endswith("/chat/completions"):
            return bench.HttpResponse(200, chat_body(cost=0.6))
        return successful_route(method, url)

    transport = RouteTransport(handler)
    prepare_env(tmp_path, monkeypatch)
    install_transport(monkeypatch, transport)
    block_urlopen(monkeypatch)

    exit_code = run_canary(manifest_path, out_dir)

    assert exit_code == 2
    captured = capsys.readouterr()
    assert "budget" in captured.err.lower()
    assert_key_not_echoed(API_KEY, captured.out, captured.err, out_dir)
    assert_no_scored_report(out_dir)
    assert len(transport.chat_calls) == 1
