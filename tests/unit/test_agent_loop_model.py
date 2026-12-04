from __future__ import annotations

import importlib
import json
import sys
import urllib.error
from collections.abc import Callable, Mapping, Sequence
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


class FakeTransport:
    """Return queued or routed responses and record every request."""

    def __init__(
        self,
        responses: Sequence[bench.HttpResponse | Exception] | None = None,
        *,
        handler: Callable[[str, str], bench.HttpResponse] | None = None,
    ) -> None:
        self.responses = list(responses or ())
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
        if self.handler is not None:
            return self.handler(method, url)
        if not self.responses:
            raise AssertionError("the client made an unexpected transport call")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def settings() -> bench.ModelSettings:
    """Build the pinned benchmark settings used by the request tests."""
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


def completion_body(
    *,
    text: str = "ok",
    finish_reason: str = "stop",
    model: str = MODEL_ID,
    provider: str = PROVIDER,
    include_usage: bool = True,
    prompt_tokens: int | None = 100,
    completion_tokens: int | None = 20,
    total_tokens: int | None = 120,
    cached_tokens: int | None = 10,
    reasoning_tokens: int | None = 5,
    cost: float | None = 0.0042,
    is_byok: bool | None = False,
    generation_id: str = "gen-1",
) -> bytes:
    """Build one OpenRouter chat completion body."""
    payload: dict[str, Any] = {
        "id": generation_id,
        "model": model,
        "provider": provider,
        "choices": [
            {
                "message": {"role": "assistant", "content": text},
                "finish_reason": finish_reason,
            }
        ],
    }
    if include_usage:
        usage: dict[str, Any] = {"provider_name": provider}
        for key, value in (
            ("prompt_tokens", prompt_tokens),
            ("completion_tokens", completion_tokens),
            ("total_tokens", total_tokens),
            ("cost", cost),
            ("is_byok", is_byok),
        ):
            if value is not None:
                usage[key] = value
        if cached_tokens is not None:
            usage["prompt_tokens_details"] = {"cached_tokens": cached_tokens}
        if reasoning_tokens is not None:
            usage["completion_tokens_details"] = {"reasoning_tokens": reasoning_tokens}
        payload["usage"] = usage
    return json.dumps(payload).encode("utf-8")


def generation_body(
    *,
    generation_id: str = "gen-1",
    model: str | None = MODEL_ID,
    provider: str | None = PROVIDER,
    prompt_tokens: int | None = 10,
    completion_tokens: int | None = 2,
    native_prompt_tokens: int | None = 11,
    native_completion_tokens: int | None = 3,
    cost: float | None = 0.002,
    is_byok: bool | None = False,
) -> bytes:
    """Build one OpenRouter generation metadata body."""
    data: dict[str, Any] = {"id": generation_id}
    for key, value in (
        ("model", model),
        ("provider_name", provider),
        ("tokens_prompt", prompt_tokens),
        ("tokens_completion", completion_tokens),
        ("native_tokens_prompt", native_prompt_tokens),
        ("native_tokens_completion", native_completion_tokens),
        ("total_cost", cost),
        ("is_byok", is_byok),
    ):
        if value is not None:
            data[key] = value
    return json.dumps({"data": data}).encode("utf-8")


def endpoint_body(
    *,
    provider: str = PROVIDER,
    quantization: str = "fp8",
    prompt_price: str = "0.12",
    completion_price: str = "0.36",
) -> bytes:
    """Build one OpenRouter model endpoint listing body."""
    payload = {
        "data": {
            "id": MODEL_ID,
            "endpoints": [
                {
                    "name": provider,
                    "provider_name": provider,
                    "quantization": quantization,
                    "pricing": {"prompt": prompt_price, "completion": completion_price},
                    "supported_parameters": ["temperature", "seed", "reasoning"],
                }
            ],
        }
    }
    return json.dumps(payload).encode("utf-8")


def key_body(*, remaining: float = 14.5, limit: float = 15.0) -> bytes:
    """Build one OpenRouter key metadata body."""
    payload = {
        "data": {
            "limit": limit,
            "limit_remaining": remaining,
            "usage": limit - remaining,
        }
    }
    return json.dumps(payload).encode("utf-8")


def client(transport: FakeTransport) -> bench.OpenRouterClient:
    """Build an OpenRouter client over a fake transport."""
    return bench.OpenRouterClient(API_KEY, transport=transport)


@pytest.mark.ac("AC-5")
def test_load_env_file_ignores_comments_and_blanks_and_strips_quotes(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "# comment\n\nALPHA=one\nBETA=\"two words\"\nGAMMA='three words'\n",
        encoding="utf-8",
    )

    assert bench.load_env_file(env_path) == {
        "ALPHA": "one",
        "BETA": "two words",
        "GAMMA": "three words",
    }


@pytest.mark.ac("AC-5")
def test_openrouter_api_key_prefers_existing_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(f"{bench.OPENROUTER_ENV_VAR}=file-key\n", encoding="utf-8")
    monkeypatch.setenv(bench.OPENROUTER_ENV_VAR, "env-key")

    assert bench.openrouter_api_key(env_path) == "env-key"


@pytest.mark.ac("AC-5")
def test_openrouter_api_key_requires_the_key_without_leaking_other_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("OTHER=sk-or-other-secret\n", encoding="utf-8")
    monkeypatch.delenv(bench.OPENROUTER_ENV_VAR, raising=False)

    with pytest.raises(bench.EvaluationError, match=bench.OPENROUTER_ENV_VAR) as excinfo:
        bench.openrouter_api_key(env_path)

    assert "sk-or-other-secret" not in str(excinfo.value)


@pytest.mark.ac("AC-5")
def test_load_env_file_rejects_malformed_lines_without_leaking_values(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        f"{bench.OPENROUTER_ENV_VAR}=sk-or-secret\nBROKEN LINE\n",
        encoding="utf-8",
    )

    with pytest.raises(bench.EvaluationError) as excinfo:
        bench.load_env_file(env_path)

    assert "line" in str(excinfo.value).lower()
    assert "sk-or-secret" not in str(excinfo.value)


@pytest.mark.ac("AC-5")
def test_complete_builds_the_pinned_non_streaming_request() -> None:
    transport = FakeTransport([bench.HttpResponse(200, completion_body())])
    messages = (
        {"role": "system", "content": "system text"},
        {"role": "user", "content": "user text"},
    )

    response = client(transport).complete(messages, settings=settings(), seed=1001)

    assert response.text == "ok"
    assert len(transport.calls) == 1
    call = transport.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == f"{bench.DEFAULT_OPENROUTER_URL}/chat/completions"
    assert call["timeout"] == 120
    assert call["headers"]["Authorization"] == f"Bearer {API_KEY}"
    assert call["headers"]["Content-Type"] == "application/json"
    assert all(
        API_KEY not in value
        for name, value in call["headers"].items()
        if name.lower() != "authorization"
    )
    assert isinstance(call["body"], bytes)
    payload = json.loads(call["body"])
    assert payload["model"] == MODEL_ID
    assert payload["messages"] == list(messages)
    assert payload["temperature"] == 0.0
    assert payload["seed"] == 1001
    assert payload["max_tokens"] == 8192
    assert payload["reasoning"] == {"effort": "high"}
    assert payload["stream"] is False
    assert payload["provider"] == {
        "order": [PROVIDER],
        "allow_fallbacks": False,
        "require_parameters": True,
        "data_collection": "deny",
        "zdr": True,
        "max_price": {"prompt": 0.12, "completion": 0.36},
    }
    assert API_KEY not in call["body"].decode("utf-8")


@pytest.mark.ac("AC-5")
def test_complete_parses_content_provenance_usage_and_cost() -> None:
    transport = FakeTransport(
        [
            bench.HttpResponse(
                200,
                completion_body(
                    text="answer",
                    finish_reason="stop",
                    cached_tokens=7,
                    reasoning_tokens=3,
                    cost=0.0042,
                ),
            )
        ]
    )

    response = client(transport).complete(
        ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
    )

    assert response.text == "answer"
    assert response.finish_reason == "stop"
    assert response.generation_id == "gen-1"
    usage = response.usage
    assert usage.prompt_tokens == 100
    assert usage.completion_tokens == 20
    assert usage.total_tokens == 120
    assert usage.cached_tokens == 7
    assert usage.reasoning_tokens == 3
    assert usage.cost_usd == pytest.approx(0.0042)
    assert usage.model == MODEL_ID
    assert usage.provider == PROVIDER
    assert usage.is_byok is False


@pytest.mark.ac("AC-5")
@pytest.mark.parametrize("status", [429, 500, 503])
def test_complete_retries_retryable_status_with_backoff(
    status: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr(bench.time, "sleep", sleeps.append)
    transport = FakeTransport(
        [
            bench.HttpResponse(status, b"{}"),
            bench.HttpResponse(200, completion_body()),
        ]
    )

    response = client(transport).complete(
        ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
    )

    assert response.text == "ok"
    assert len(transport.calls) == 2
    assert len(sleeps) == 1
    assert sleeps[0] > 0


@pytest.mark.ac("AC-5")
@pytest.mark.parametrize(
    "error",
    [urllib.error.URLError("offline"), TimeoutError("slow response")],
    ids=["url-error", "timeout"],
)
def test_complete_retries_network_errors(error: Exception, monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr(bench.time, "sleep", sleeps.append)
    transport = FakeTransport([error, bench.HttpResponse(200, completion_body())])

    response = client(transport).complete(
        ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
    )

    assert response.text == "ok"
    assert len(transport.calls) == 2
    assert len(sleeps) == 1


@pytest.mark.ac("AC-5")
@pytest.mark.parametrize("status", [400, 401, 403])
def test_complete_does_not_retry_client_errors(
    status: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr(bench.time, "sleep", sleeps.append)
    transport = FakeTransport([bench.HttpResponse(status, b"{}")])

    with pytest.raises(bench.EvaluationError, match=str(status)):
        client(transport).complete(
            ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
        )

    assert len(transport.calls) == 1
    assert sleeps == []


@pytest.mark.ac("AC-5")
def test_complete_stops_after_three_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr(bench.time, "sleep", sleeps.append)
    transport = FakeTransport([bench.HttpResponse(429, b"{}") for _ in range(4)])

    with pytest.raises(bench.EvaluationError, match="429"):
        client(transport).complete(
            ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
        )

    assert len(transport.calls) == 4
    assert len(sleeps) == 3


@pytest.mark.ac("AC-5")
@pytest.mark.parametrize(
    "body",
    [completion_body(text=""), completion_body(finish_reason="length")],
    ids=["empty-content", "truncated"],
)
def test_complete_rejects_empty_or_truncated_content(body: bytes) -> None:
    transport = FakeTransport([bench.HttpResponse(200, body)])

    with pytest.raises(bench.EvaluationError):
        client(transport).complete(
            ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
        )

    assert len(transport.calls) == 1


@pytest.mark.ac("AC-8")
def test_complete_canary_accepts_truncated_usage() -> None:
    transport = FakeTransport(
        [bench.HttpResponse(200, completion_body(text="", finish_reason="length"))]
    )

    response = client(transport).complete_canary(
        ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
    )

    assert response.finish_reason == "length"
    assert response.usage.prompt_tokens == 100
    assert response.usage.cost_usd == pytest.approx(0.0042)
    assert len(transport.calls) == 1


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
def test_complete_fetches_generation_when_usage_is_missing() -> None:
    transport = FakeTransport(
        [
            bench.HttpResponse(200, completion_body(include_usage=False)),
            bench.HttpResponse(200, generation_body()),
        ]
    )

    response = client(transport).complete(
        ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
    )

    usage = response.usage
    assert usage.prompt_tokens == 10
    assert usage.completion_tokens == 2
    assert usage.total_tokens == 12
    assert usage.cost_usd == pytest.approx(0.002)
    assert usage.model == MODEL_ID
    assert usage.provider == PROVIDER
    assert len(transport.calls) == 2
    assert transport.calls[1]["method"] == "GET"
    assert transport.calls[1]["url"] == f"{bench.DEFAULT_GENERATION_URL}?id=gen-1"
    assert transport.calls[1]["headers"]["Authorization"] == f"Bearer {API_KEY}"


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
def test_complete_fetches_generation_when_cost_is_missing() -> None:
    transport = FakeTransport(
        [
            bench.HttpResponse(200, completion_body(cost=None)),
            bench.HttpResponse(200, generation_body(cost=0.004)),
        ]
    )

    response = client(transport).complete(
        ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
    )

    usage = response.usage
    assert usage.prompt_tokens == 100
    assert usage.completion_tokens == 20
    assert usage.total_tokens == 120
    assert usage.cost_usd == pytest.approx(0.004)
    assert len(transport.calls) == 2


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
def test_complete_retries_generation_lookup_after_404(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(bench.time, "sleep", lambda _: None)
    transport = FakeTransport(
        [
            bench.HttpResponse(200, completion_body(include_usage=False)),
            bench.HttpResponse(404, b"{}"),
            bench.HttpResponse(200, generation_body()),
        ]
    )

    response = client(transport).complete(
        ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
    )

    assert response.usage.cost_usd == pytest.approx(0.002)
    assert len(transport.calls) == 3
    assert transport.calls[1]["url"] == f"{bench.DEFAULT_GENERATION_URL}?id=gen-1"
    assert transport.calls[2]["url"] == f"{bench.DEFAULT_GENERATION_URL}?id=gen-1"


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
def test_complete_rejects_usage_missing_after_generation_lookup() -> None:
    transport = FakeTransport(
        [
            bench.HttpResponse(200, completion_body(include_usage=False)),
            bench.HttpResponse(
                200,
                generation_body(
                    prompt_tokens=None,
                    completion_tokens=None,
                    cost=0.002,
                ),
            ),
        ]
    )

    with pytest.raises(bench.EvaluationError, match="usage|token"):
        client(transport).complete(
            ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
        )

    assert len(transport.calls) == 2


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
def test_generation_lookup_records_cost_and_native_tokens() -> None:
    transport = FakeTransport([bench.HttpResponse(200, generation_body())])

    info = client(transport).generation("gen-1")

    assert info.generation_id == "gen-1"
    assert info.model == MODEL_ID
    assert info.provider == PROVIDER
    assert info.prompt_tokens == 10
    assert info.completion_tokens == 2
    assert info.total_tokens == 12
    assert info.native_prompt_tokens == 11
    assert info.native_completion_tokens == 3
    assert info.cost_usd == pytest.approx(0.002)
    assert info.cached_tokens is None
    assert info.reasoning_tokens is None
    assert info.is_byok is False


@pytest.mark.ac("AC-5")
@pytest.mark.parametrize(
    "body",
    [
        completion_body(model="other/model"),
        completion_body(provider="other/provider"),
    ],
    ids=["model", "provider"],
)
def test_complete_rejects_served_model_or_provider_mismatch(body: bytes) -> None:
    transport = FakeTransport([bench.HttpResponse(200, body)])

    with pytest.raises(bench.EvaluationError):
        client(transport).complete(
            ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
        )

    assert len(transport.calls) == 1


@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
@pytest.mark.parametrize(
    "body",
    [
        completion_body(total_tokens=121),
        completion_body(cached_tokens=101),
        completion_body(reasoning_tokens=21),
    ],
    ids=["total", "cached", "reasoning"],
)
def test_complete_rejects_inconsistent_usage(body: bytes) -> None:
    transport = FakeTransport([bench.HttpResponse(200, body)])

    with pytest.raises(bench.EvaluationError):
        client(transport).complete(
            ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
        )

    assert len(transport.calls) == 1


@pytest.mark.ac("AC-8")
def test_complete_records_missing_detail_tokens_as_missing_not_zero() -> None:
    transport = FakeTransport(
        [
            bench.HttpResponse(
                200,
                completion_body(cached_tokens=None, reasoning_tokens=None),
            )
        ]
    )

    response = client(transport).complete(
        ({"role": "user", "content": "hello"},), settings=settings(), seed=1001
    )

    assert response.usage.cached_tokens is None
    assert response.usage.reasoning_tokens is None


@pytest.mark.ac("AC-5")
def test_preflight_records_endpoint_and_key_metadata() -> None:
    def handler(method: str, url: str) -> bench.HttpResponse:
        if url.endswith("/endpoints"):
            return bench.HttpResponse(200, endpoint_body())
        if url.endswith("/key"):
            return bench.HttpResponse(200, key_body())
        raise AssertionError(f"unexpected preflight URL: {url}")

    transport = FakeTransport(handler=handler)

    result = client(transport).preflight(settings())

    assert result.model_id == MODEL_ID
    assert result.provider == PROVIDER
    assert result.quantization == "fp8"
    assert result.prompt_price_usd == pytest.approx(0.12)
    assert result.completion_price_usd == pytest.approx(0.36)
    assert result.supported_parameters == ("temperature", "seed", "reasoning")
    assert result.remaining_credits_usd == pytest.approx(14.5)
    assert result.key_limit_usd == pytest.approx(15.0)
    urls = {call["url"] for call in transport.calls}
    assert urls == {
        f"{bench.DEFAULT_OPENROUTER_URL}/models/{MODEL_ID}/endpoints",
        f"{bench.DEFAULT_OPENROUTER_URL}/key",
    }


@pytest.mark.ac("AC-5")
def test_preflight_rejects_low_remaining_credits() -> None:
    def handler(method: str, url: str) -> bench.HttpResponse:
        if url.endswith("/endpoints"):
            return bench.HttpResponse(200, endpoint_body())
        if url.endswith("/key"):
            return bench.HttpResponse(200, key_body(remaining=1.5))
        raise AssertionError(f"unexpected preflight URL: {url}")

    transport = FakeTransport(handler=handler)

    with pytest.raises(bench.EvaluationError, match="credit|budget"):
        client(transport).preflight(settings())
