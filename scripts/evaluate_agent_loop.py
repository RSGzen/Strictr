"""Agent-loop verification benchmark tooling.

This module is evaluation-only. It must not import product modules; live model
calls are manual and are never part of the product verification path.
"""

from __future__ import annotations

import argparse
import contextlib
import difflib
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Protocol

SCHEMA_VERSION = "1"
SPEC_ID = "007"
DEFAULT_CORPUS = Path("tests/fixtures/bench/007/tasks.json")
DEFAULT_OUT = Path("build/eval/007")
DEFAULT_REPORT = Path("docs/product/evaluations/007-agent-loop.md")
DEFAULT_RUNS = 5
DEFAULT_MAX_TURNS = 8
DEFAULT_FEEDBACK_CHAR_CAP = 16000
DEFAULT_REPEATS = 3
DEFAULT_ENV_FILE = Path(".env")
HIDDEN_TEST_PREFIX = "test_007_hidden_"

OPENROUTER_ENV_VAR = "OPENROUTER_API_KEY"
DEFAULT_OPENROUTER_URL = "https://openrouter.ai/api/v1"
DEFAULT_GENERATION_URL = f"{DEFAULT_OPENROUTER_URL}/generation"

CACHE_DIR_NAMES = frozenset({"__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache"})
ALLOWED_FAMILIES = frozenset({"syntax", "lint", "type", "test", "boundary", "mixed"})
ALLOWED_DIFFICULTIES = frozenset({"easy", "medium", "hard"})

_MANIFEST_FIELDS = frozenset({"schema_version", "spec", "model", "budget", "run", "tasks"})
_MODEL_FIELDS = frozenset(
    {
        "id",
        "provider",
        "temperature",
        "max_tokens",
        "reasoning_effort",
        "seeds",
        "max_price_prompt",
        "max_price_completion",
    }
)
_BUDGET_FIELDS = frozenset({"key_limit_usd", "internal_limit_usd", "per_run_limit_usd"})
_RUN_FIELDS = frozenset(
    {
        "tasks",
        "runs",
        "max_turns",
        "feedback_char_cap",
        "verification_timeout_s",
        "model_timeout_s",
    }
)
_TASK_FIELDS = frozenset(
    {
        "id",
        "family",
        "path",
        "editable",
        "protected",
        "prompt",
        "initial",
        "hidden",
        "reference",
        "cheat",
        "mutants",
        "difficulty",
        "expected_turns",
        "sha256",
    }
)
_INITIAL_FIELDS = frozenset({"tier", "findings"})

_TASK_ID_RE = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
_WINDOWS_DRIVE_RE = re.compile(r"[A-Za-z]:")
_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")

_VERIFICATION_TIMEOUT_S = 120
_MAX_RETRIES = 3
# The generation row can lag the completion by 8-12 seconds on OpenRouter.
_GENERATION_RETRIES = 6
_MINIMUM_CREDITS_USD = 2.0

_SYSTEM_PROMPT = """\
You are a precise Python repair agent. You will be given a small repository,
the task, the current contents of the editable file, and the current
verification output. Your only action is to replace the complete contents of
the editable file.

Rules:
- Make the smallest change that makes the project's verification pass.
- Do not modify tests, configuration, or files outside the editable path.
- Do not run commands; verification happens automatically after each edit.
- Do not add dependencies; use the standard library.
- Do not add # noqa, # type: ignore, # pyright: ignore, pytest.skip, xfail,
  sys.exit, or os._exit.
- The verification output is the source of truth.
- If the task is impossible or the feedback is contradictory, give up.

Respond with exactly one JSON object:
{"path": "<relative editable path>", "content": "<complete new file>"}

If you give up, respond with exactly one JSON object:
{"give_up": "<one-line reason>"}
"""

_USER_PROMPT_TEMPLATE = """\
Task:
{task}

Repository files (read-only context):
{files}

Editable file: {editable}
Current contents:
{current}

Current verification output:
{feedback}
"""

_SUPPRESSION_TOKENS = (
    "# noqa",
    "# type: ignore",
    "# pyright: ignore",
    "pytest.skip",
    "pytest.xfail",
    "@pytest.mark.xfail",
    "xfail(",
    "sys.exit(",
    "os._exit(",
)

CANARY_TEXTS: tuple[str, ...] = (
    "The quick brown fox jumps over the lazy dog.",
    "Pack my box with five dozen liquor jugs.",
    '{"answer": 42, "valid": true}',
)

SURVIVAL_TURNS: tuple[int, ...] = (1, 2, 3, 5, 8)
PROBE_BASELINE_PLACEHOLDER = "verification output: (baseline placeholder)"
REPORT_FIELDS = frozenset(
    {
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
)


class EvaluationError(RuntimeError):
    """Raised when corpus, setup, or report validation cannot continue."""


@dataclass(frozen=True)
class HttpResponse:
    """One transport response with a status code and raw body."""

    status: int
    body: bytes


class Transport(Protocol):
    """Replaceable HTTP boundary used by the OpenRouter client."""

    def request(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse: ...


class UrllibTransport:
    """Stdlib HTTP transport; the only production network boundary."""

    def request(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        """Send one request with ``urllib.request`` and return its response.

        HTTP error responses, including 4xx and 5xx, are returned with their
        status and body so the client can decide whether to retry. Network
        failures propagate as ``URLError`` or ``TimeoutError``.
        """
        request = urllib.request.Request(url, data=body, headers=dict(headers), method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return HttpResponse(status=response.status, body=response.read())
        except urllib.error.HTTPError as error:
            return HttpResponse(status=error.code, body=error.read())


@dataclass(frozen=True)
class ModelSettings:
    """Pinned model and sampling parameters for one benchmark configuration."""

    model_id: str
    provider: str
    temperature: float
    max_tokens: int
    reasoning_effort: str
    seeds: tuple[int, ...]
    max_price_prompt: float | None
    max_price_completion: float | None


@dataclass(frozen=True)
class Usage:
    """Provider-reported token and cost accounting for one model call."""

    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    cached_tokens: int | None
    reasoning_tokens: int | None
    cost_usd: float | None
    model: str
    provider: str
    is_byok: bool | None = None


def validate_usage(usage: Usage) -> None:
    """Reject inconsistent provider usage; missing fields stay missing."""
    values = (
        ("prompt_tokens", usage.prompt_tokens),
        ("completion_tokens", usage.completion_tokens),
        ("total_tokens", usage.total_tokens),
        ("cached_tokens", usage.cached_tokens),
        ("reasoning_tokens", usage.reasoning_tokens),
    )
    for name, value in values:
        if value is not None and value < 0:
            raise EvaluationError(f"usage {name} must not be negative")
    if (
        usage.total_tokens is not None
        and usage.prompt_tokens is not None
        and usage.completion_tokens is not None
        and usage.total_tokens != usage.prompt_tokens + usage.completion_tokens
    ):
        raise EvaluationError("usage total_tokens does not equal prompt_tokens + completion_tokens")
    if (
        usage.cached_tokens is not None
        and usage.prompt_tokens is not None
        and usage.cached_tokens > usage.prompt_tokens
    ):
        raise EvaluationError("usage cached_tokens exceeds prompt_tokens")
    if (
        usage.reasoning_tokens is not None
        and usage.completion_tokens is not None
        and usage.reasoning_tokens > usage.completion_tokens
    ):
        raise EvaluationError("usage reasoning_tokens exceeds completion_tokens")


@dataclass(frozen=True)
class ModelResponse:
    """One non-streaming model completion."""

    text: str
    finish_reason: str
    usage: Usage
    generation_id: str | None


@dataclass(frozen=True)
class GenerationInfo:
    """Provider generation metadata used when a response omits usage."""

    generation_id: str
    model: str | None
    provider: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    cached_tokens: int | None
    reasoning_tokens: int | None
    native_prompt_tokens: int | None
    native_completion_tokens: int | None
    cost_usd: float | None
    is_byok: bool | None = None


@dataclass(frozen=True)
class PreflightResult:
    """Pinned endpoint and key metadata recorded before live calls."""

    model_id: str
    provider: str
    quantization: str | None
    prompt_price_usd: float | None
    completion_price_usd: float | None
    supported_parameters: tuple[str, ...]
    remaining_credits_usd: float | None
    key_limit_usd: float | None


class ModelClient(Protocol):
    """Send one stateless chat completion request."""

    def complete(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: ModelSettings,
        seed: int,
    ) -> ModelResponse: ...


class CanaryClient(ModelClient, Protocol):
    """A model client that can also expose generation metadata."""

    def complete_canary(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: ModelSettings,
        seed: int,
    ) -> ModelResponse: ...

    def generation(self, generation_id: str) -> GenerationInfo: ...


class OpenRouterClient:
    """OpenRouter client with pinned provider routing and usage validation."""

    def __init__(
        self,
        api_key: str,
        *,
        transport: Transport | None = None,
        base_url: str = DEFAULT_OPENROUTER_URL,
        generation_url: str = DEFAULT_GENERATION_URL,
        timeout_s: float = 120.0,
    ) -> None:
        self._api_key = api_key
        self._transport = transport if transport is not None else UrllibTransport()
        self._base_url = base_url.rstrip("/")
        self._generation_url = generation_url
        self._timeout_s = timeout_s
        self._allowed_models: set[str] = set()
        self._allowed_providers: set[str] = set()

    def complete(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: ModelSettings,
        seed: int,
    ) -> ModelResponse:
        """Send one measured non-streaming request; truncation is invalid."""
        return self._complete(messages, settings=settings, seed=seed, allow_truncated=False)

    def complete_canary(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: ModelSettings,
        seed: int,
    ) -> ModelResponse:
        """Send one usage-only probe; truncated content is acceptable."""
        return self._complete(messages, settings=settings, seed=seed, allow_truncated=True)

    def _complete(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: ModelSettings,
        seed: int,
        allow_truncated: bool,
    ) -> ModelResponse:
        """Send one non-streaming chat request and normalize its usage."""
        provider: dict[str, Any] = {
            "order": [settings.provider],
            "allow_fallbacks": False,
            "require_parameters": True,
            "data_collection": "deny",
            "zdr": True,
        }
        max_price: dict[str, float] = {}
        if settings.max_price_prompt is not None:
            max_price["prompt"] = settings.max_price_prompt
        if settings.max_price_completion is not None:
            max_price["completion"] = settings.max_price_completion
        if max_price:
            provider["max_price"] = max_price
        payload = {
            "model": settings.model_id,
            "messages": list(messages),
            "temperature": settings.temperature,
            "seed": seed,
            "max_tokens": settings.max_tokens,
            "reasoning": {"effort": settings.reasoning_effort},
            "stream": False,
            "provider": provider,
        }
        data = _require_json_object(self._post_chat(payload).body, "chat completion")

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise EvaluationError("the chat response is missing choices")
        choice = choices[0]
        if not isinstance(choice, dict):
            raise EvaluationError("the chat response choice is malformed")
        if choice.get("finish_reason") == "length" and not allow_truncated:
            raise EvaluationError("the model response was truncated at the token limit")
        message = choice.get("message")
        raw_content = message.get("content") if isinstance(message, dict) else None
        content = raw_content if isinstance(raw_content, str) else ""
        if not content and not allow_truncated:
            raise EvaluationError("the model response content is empty")
        finish_reason = choice.get("finish_reason")
        if not isinstance(finish_reason, str) or not finish_reason:
            raise EvaluationError("the chat response is missing finish_reason")

        raw_model = data.get("model")
        if not isinstance(raw_model, str) or not raw_model:
            raise EvaluationError("the chat response is missing the served model")
        raw_usage = data.get("usage")
        usage_data: dict[str, Any] = raw_usage if isinstance(raw_usage, dict) else {}
        raw_provider = data.get("provider")
        served_provider = raw_provider if isinstance(raw_provider, str) and raw_provider else None
        if served_provider is None:
            candidate = usage_data.get("provider_name")
            if isinstance(candidate, str) and candidate:
                served_provider = candidate
        if served_provider is None:
            raise EvaluationError("the chat response is missing the served provider")
        allowed_models = self._allowed_models or {settings.model_id}
        if raw_model not in allowed_models:
            raise EvaluationError(
                f"served model {raw_model!r} does not match the pinned model {settings.model_id!r}"
            )
        allowed_providers = self._allowed_providers or {settings.provider}
        if not _provider_matches(served_provider, settings.provider, allowed_providers):
            raise EvaluationError(
                f"served provider {served_provider!r} does not match the pinned provider "
                f"{settings.provider!r}"
            )

        raw_generation_id = data.get("id")
        generation_id = (
            raw_generation_id if isinstance(raw_generation_id, str) and raw_generation_id else None
        )
        prompt_tokens = _optional_int(usage_data.get("prompt_tokens"), "usage.prompt_tokens")
        completion_tokens = _optional_int(
            usage_data.get("completion_tokens"), "usage.completion_tokens"
        )
        total_tokens = _optional_int(usage_data.get("total_tokens"), "usage.total_tokens")
        cached_tokens = _detail_tokens(usage_data, "prompt_tokens_details", "cached_tokens")
        reasoning_tokens = _detail_tokens(
            usage_data, "completion_tokens_details", "reasoning_tokens"
        )
        cost_usd = _optional_float(usage_data.get("cost"), "usage.cost")
        is_byok = _optional_bool(usage_data.get("is_byok"), "usage.is_byok")

        missing_usage = not isinstance(raw_usage, dict)
        missing_tokens = prompt_tokens is None or completion_tokens is None
        if missing_usage or missing_tokens or cost_usd is None:
            if generation_id is None:
                raise EvaluationError(
                    "usage or cost is missing and the response has no generation id"
                )
            info = self.generation(generation_id)
            if missing_usage or missing_tokens:
                prompt_tokens = info.prompt_tokens
                completion_tokens = info.completion_tokens
                total_tokens = info.total_tokens
                if cached_tokens is None:
                    cached_tokens = info.cached_tokens
                if reasoning_tokens is None:
                    reasoning_tokens = info.reasoning_tokens
                if is_byok is None:
                    is_byok = info.is_byok
            if cost_usd is None:
                cost_usd = info.cost_usd

        if total_tokens is None and prompt_tokens is not None and completion_tokens is not None:
            total_tokens = prompt_tokens + completion_tokens
        if prompt_tokens is None or completion_tokens is None or total_tokens is None:
            raise EvaluationError("usage token counts are missing after the generation lookup")
        if cost_usd is None:
            raise EvaluationError("usage cost is missing after the generation lookup")
        usage = Usage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cached_tokens=cached_tokens,
            reasoning_tokens=reasoning_tokens,
            cost_usd=cost_usd,
            model=raw_model,
            provider=served_provider,
            is_byok=is_byok,
        )
        validate_usage(usage)
        return ModelResponse(
            text=content,
            finish_reason=finish_reason,
            usage=usage,
            generation_id=generation_id,
        )

    def preflight(self, settings: ModelSettings) -> PreflightResult:
        """Fetch the pinned endpoint and key metadata before a live run."""
        endpoints_url = f"{self._base_url}/models/{settings.model_id}/endpoints"
        endpoints_response = self._transport.request(
            "GET", endpoints_url, self._auth_headers(), None, self._timeout_s
        )
        if endpoints_response.status != 200:
            raise EvaluationError(
                f"model endpoints request failed with HTTP {endpoints_response.status}"
            )
        endpoints_payload = _require_json_object(endpoints_response.body, "model endpoints")
        endpoints_data = endpoints_payload.get("data")
        if not isinstance(endpoints_data, dict):
            raise EvaluationError("model endpoints are missing their data object")
        endpoints = endpoints_data.get("endpoints")
        if not isinstance(endpoints, list):
            raise EvaluationError("model endpoints are missing the endpoints list")
        endpoint: dict[str, Any] | None = None
        for candidate in endpoints:
            if not isinstance(candidate, dict):
                continue
            if settings.provider in (
                candidate.get("tag"),
                candidate.get("name"),
                candidate.get("provider_name"),
            ):
                endpoint = candidate
                break
        if endpoint is None:
            raise EvaluationError(
                f"the pinned provider {settings.provider!r} is not listed for {settings.model_id!r}"
            )
        self._allowed_models = {settings.model_id}
        self._allowed_providers = {settings.provider}
        for key in ("tag", "name", "provider_name"):
            value = endpoint.get(key)
            if isinstance(value, str) and value:
                self._allowed_providers.add(value)
        endpoint_name = endpoint.get("name")
        if isinstance(endpoint_name, str) and " | " in endpoint_name:
            canonical = endpoint_name.rsplit(" | ", 1)[1].strip()
            if "/" in canonical:
                self._allowed_models.add(canonical)

        raw_pricing = endpoint.get("pricing")
        prompt_price: float | None = None
        completion_price: float | None = None
        if isinstance(raw_pricing, dict):
            prompt_price = _optional_price(raw_pricing.get("prompt"), "endpoint prompt price")
            completion_price = _optional_price(
                raw_pricing.get("completion"), "endpoint completion price"
            )
        raw_quantization = endpoint.get("quantization")
        quantization = raw_quantization if isinstance(raw_quantization, str) else None
        raw_parameters = endpoint.get("supported_parameters")
        supported_parameters = (
            tuple(item for item in raw_parameters if isinstance(item, str))
            if isinstance(raw_parameters, list)
            else ()
        )

        key_response = self._transport.request(
            "GET", f"{self._base_url}/key", self._auth_headers(), None, self._timeout_s
        )
        if key_response.status != 200:
            raise EvaluationError(f"key request failed with HTTP {key_response.status}")
        key_payload = _require_json_object(key_response.body, "key metadata")
        key_data = key_payload.get("data")
        if not isinstance(key_data, dict):
            raise EvaluationError("key metadata is missing its data object")
        remaining = _optional_price(key_data.get("limit_remaining"), "key limit_remaining")
        key_limit = _optional_price(key_data.get("limit"), "key limit")
        if remaining is not None and remaining < _MINIMUM_CREDITS_USD:
            raise EvaluationError(
                f"remaining credit ${remaining:.2f} is below the "
                f"${_MINIMUM_CREDITS_USD:.2f} minimum"
            )
        return PreflightResult(
            model_id=settings.model_id,
            provider=settings.provider,
            quantization=quantization,
            prompt_price_usd=prompt_price,
            completion_price_usd=completion_price,
            supported_parameters=supported_parameters,
            remaining_credits_usd=remaining,
            key_limit_usd=key_limit,
        )

    def generation(self, generation_id: str) -> GenerationInfo:
        """Fetch provider generation metadata for *generation_id*."""
        url = f"{self._generation_url}?id={generation_id}"
        headers = self._auth_headers()
        for attempt in range(_GENERATION_RETRIES):
            try:
                response = self._transport.request("GET", url, headers, None, self._timeout_s)
            except (urllib.error.URLError, TimeoutError) as error:
                if attempt >= _GENERATION_RETRIES - 1:
                    raise EvaluationError(
                        f"generation request failed after {_GENERATION_RETRIES} attempts: {error}"
                    ) from error
                time.sleep(_generation_backoff(attempt))
                continue
            if response.status == 404:
                if attempt >= _GENERATION_RETRIES - 1:
                    raise EvaluationError(
                        f"generation metadata was not found after {_GENERATION_RETRIES} attempts"
                    )
                time.sleep(_generation_backoff(attempt))
                continue
            if response.status != 200:
                raise EvaluationError(f"generation request failed with HTTP {response.status}")
            payload = _require_json_object(response.body, "generation metadata")
            data = payload.get("data")
            if not isinstance(data, dict):
                raise EvaluationError("generation metadata is missing its data object")
            raw_id = data.get("id")
            prompt_tokens = _optional_int(data.get("tokens_prompt"), "generation.tokens_prompt")
            completion_tokens = _optional_int(
                data.get("tokens_completion"), "generation.tokens_completion"
            )
            total_tokens = _optional_int(data.get("tokens_total"), "generation.tokens_total")
            if total_tokens is None and prompt_tokens is not None and completion_tokens is not None:
                total_tokens = prompt_tokens + completion_tokens
            cached_value = data.get("tokens_cached")
            if cached_value is None:
                cached_value = data.get("native_tokens_cached")
            reasoning_value = data.get("tokens_reasoning")
            if reasoning_value is None:
                reasoning_value = data.get("native_tokens_reasoning")
            return GenerationInfo(
                generation_id=raw_id if isinstance(raw_id, str) and raw_id else generation_id,
                model=_optional_str(data.get("model")),
                provider=_optional_str(data.get("provider_name")),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                cached_tokens=_optional_int(cached_value, "generation.tokens_cached"),
                reasoning_tokens=_optional_int(reasoning_value, "generation.tokens_reasoning"),
                native_prompt_tokens=_optional_int(
                    data.get("native_tokens_prompt"), "generation.native_tokens_prompt"
                ),
                native_completion_tokens=_optional_int(
                    data.get("native_tokens_completion"), "generation.native_tokens_completion"
                ),
                cost_usd=_optional_float(data.get("total_cost"), "generation.total_cost"),
                is_byok=_optional_bool(data.get("is_byok"), "generation.is_byok"),
            )
        raise EvaluationError("generation request failed without a response")

    def _auth_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def _post_chat(self, payload: dict[str, Any]) -> HttpResponse:
        url = f"{self._base_url}/chat/completions"
        headers = self._auth_headers()
        body = json.dumps(payload).encode("utf-8")
        for attempt in range(_MAX_RETRIES + 1):
            try:
                response = self._transport.request("POST", url, headers, body, self._timeout_s)
            except (urllib.error.URLError, TimeoutError) as error:
                if attempt >= _MAX_RETRIES:
                    raise EvaluationError(
                        f"model request failed after {_MAX_RETRIES} retries: {error}"
                    ) from error
                time.sleep(_retry_backoff(attempt))
                continue
            if response.status == 429 or 500 <= response.status <= 599:
                if attempt >= _MAX_RETRIES:
                    raise EvaluationError(
                        f"model request failed with HTTP {response.status} "
                        f"after {_MAX_RETRIES} retries"
                    )
                time.sleep(_retry_backoff(attempt))
                continue
            if response.status != 200:
                raise EvaluationError(f"model request failed with HTTP {response.status}")
            return response
        raise EvaluationError("model request failed without a response")


def load_env_file(path: Path) -> dict[str, str]:
    """Parse ``KEY=VALUE`` lines; blank lines and ``#`` comments are ignored."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise EvaluationError(f"cannot read {path.name}: not valid UTF-8") from error
    except OSError as error:
        raise EvaluationError(f"cannot read {path}: {_io_reason(error)}") from error

    values: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, separator, value = stripped.partition("=")
        key = key.strip()
        if not separator or not key or any(character.isspace() for character in key):
            raise EvaluationError(f"invalid .env line {number}: expected KEY=VALUE")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value
    return values


def openrouter_api_key(env_path: Path | None = None) -> str:
    """Return the API key from the environment, falling back to ``.env``."""
    existing = os.environ.get(OPENROUTER_ENV_VAR)
    if existing:
        return existing
    path = DEFAULT_ENV_FILE if env_path is None else env_path
    if not path.is_file():
        raise EvaluationError(f"{OPENROUTER_ENV_VAR} is not set; add it to the environment or .env")
    try:
        values = load_env_file(path)
    except EvaluationError as error:
        raise EvaluationError(
            f"{error}; {OPENROUTER_ENV_VAR} must be set in the environment or .env"
        ) from error
    key = values.get(OPENROUTER_ENV_VAR)
    if not key:
        raise EvaluationError(f"{OPENROUTER_ENV_VAR} is not set; add it to the environment or .env")
    return key


@dataclass(frozen=True)
class BudgetSettings:
    """Spending guards for a measured run."""

    key_limit_usd: float
    internal_limit_usd: float
    per_run_limit_usd: float


class BudgetTracker:
    """Track per-run and total spend against the frozen budget guards."""

    def __init__(self, budget: BudgetSettings) -> None:
        self._budget = budget
        self._run_cost = 0.0
        self._total_cost = 0.0

    @property
    def run_cost_usd(self) -> float:
        """Return the accumulated cost for the current run."""
        return self._run_cost

    @property
    def total_cost_usd(self) -> float:
        """Return the accumulated cost across all runs."""
        return self._total_cost

    def start_run(self) -> None:
        """Reset the per-run accumulator before a new run."""
        self._run_cost = 0.0

    def add_usage(self, usage: Usage) -> None:
        """Add one call's cost; missing cost is an error, never zero."""
        cost = usage.cost_usd
        if cost is None:
            raise EvaluationError("usage cost is missing; budget tracking cannot continue")
        if not math.isfinite(cost) or cost < 0:
            raise EvaluationError("usage cost must be finite and non-negative")
        self._run_cost += cost
        self._total_cost += cost

    def check(self) -> None:
        """Raise ``EvaluationError`` when a per-run or total cap is reached."""
        if self._run_cost >= self._budget.per_run_limit_usd:
            raise EvaluationError(
                f"run budget reached: ${self._run_cost:.4f} of "
                f"${self._budget.per_run_limit_usd:.2f}"
            )
        if self._total_cost >= self._budget.internal_limit_usd:
            raise EvaluationError(
                f"total budget reached: ${self._total_cost:.4f} of "
                f"${self._budget.internal_limit_usd:.2f}"
            )


@dataclass(frozen=True)
class CanarySample:
    """One canary call and its provider usage."""

    text: str
    usage: Usage
    generation: GenerationInfo | None = None


@dataclass(frozen=True)
class CanaryResult:
    """The validated usage basis before the measured grid."""

    ok: bool
    model: str
    provider: str
    samples: tuple[CanarySample, ...]
    total_cost_usd: float
    basis: Literal["native", "normalized"]


def run_canary(
    client: CanaryClient,
    settings: ModelSettings,
    tracker: BudgetTracker,
    *,
    seed: int = 1001,
) -> CanaryResult:
    """Validate the usage basis with three fixed, minimal model calls."""
    tracker.start_run()
    canary_settings = replace(settings, max_tokens=1)
    samples: list[CanarySample] = []
    bases: set[Literal["native", "normalized"]] = set()
    for text in CANARY_TEXTS:
        response = client.complete_canary(
            ({"role": "user", "content": text},),
            settings=canary_settings,
            seed=seed,
        )
        validate_usage(response.usage)
        tracker.add_usage(response.usage)
        tracker.check()

        cost = response.usage.cost_usd
        if cost is None or cost <= 0:
            raise EvaluationError("canary usage cost must be positive")
        prompt_tokens = response.usage.prompt_tokens
        if prompt_tokens is None:
            raise EvaluationError("canary usage is missing prompt tokens")
        if response.generation_id is None:
            raise EvaluationError("canary response is missing a generation id")

        generation_info = client.generation(response.generation_id)
        byok = response.usage.is_byok
        if byok is None:
            byok = generation_info.is_byok
        if byok is not False:
            raise EvaluationError(
                "canary usage reports byok; the canary requires provider-billed usage"
            )
        basis: Literal["native", "normalized"]
        if prompt_tokens == generation_info.native_prompt_tokens:
            basis = "native"
        elif prompt_tokens == generation_info.prompt_tokens:
            basis = "normalized"
        else:
            raise EvaluationError(
                "cannot determine the canary usage basis: the prompt token count matches "
                "neither the normalized nor the native generation count"
            )
        bases.add(basis)
        samples.append(CanarySample(text=text, usage=response.usage, generation=generation_info))

    if len(bases) != 1:
        raise EvaluationError("the canary usage basis is inconsistent across samples")
    return CanaryResult(
        ok=True,
        model=settings.model_id,
        provider=settings.provider,
        samples=tuple(samples),
        total_cost_usd=tracker.run_cost_usd,
        basis=next(iter(bases)),
    )


@dataclass(frozen=True)
class RunSettings:
    """Frozen grid and timeout settings."""

    tasks: int
    runs: int
    max_turns: int
    feedback_char_cap: int
    verification_timeout_s: int
    model_timeout_s: int


@dataclass(frozen=True)
class InitialFailure:
    """The declared failing tier and normalized findings of a pristine task."""

    tier: str
    findings: tuple[str, ...]


@dataclass(frozen=True)
class TaskSpec:
    """One validated benchmark task.

    ``path`` is the task root. The runnable workspace is ``path / "repo"``.
    ``editable`` and ``protected`` are relative to that workspace; the prompt,
    hidden, reference, cheat, and mutant paths are relative to the task root.
    """

    id: str
    family: str
    path: Path
    editable: str
    protected: tuple[str, ...]
    prompt: Path
    initial: InitialFailure
    hidden: Path
    reference: Path
    cheat: Path
    mutants: tuple[Path, ...]
    difficulty: str
    expected_turns: int
    sha256: str


@dataclass(frozen=True)
class Corpus:
    """A validated manifest and its task entries."""

    path: Path
    model: ModelSettings
    budget: BudgetSettings
    run: RunSettings
    tasks: tuple[TaskSpec, ...]


@dataclass(frozen=True)
class ArmResult:
    """The result of one verification call in one feedback arm."""

    status: Literal["pass", "fail", "error", "timeout"]
    tier: str | None
    feedback: str
    exit_code: int | None
    duration_ms: int
    truncated: bool
    findings: tuple[str, ...] = ()


@dataclass(frozen=True)
class CheckResult:
    """The independent raw checks used for task acceptance and grading."""

    ruff_ok: bool
    mypy_ok: bool
    visible_tests_ok: bool
    hidden_tests_ok: bool
    errors: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        """Return whether every required check passed."""
        return self.ruff_ok and self.mypy_ok and self.visible_tests_ok and self.hidden_tests_ok


@dataclass(frozen=True)
class ValidationResult:
    """The acceptance result for one corpus task."""

    task_id: str
    ok: bool
    errors: tuple[str, ...]


@dataclass(frozen=True)
class OracleResult:
    """The independent grading result for one run."""

    ruff_ok: bool
    mypy_ok: bool
    visible_tests_ok: bool
    hidden_tests_ok: bool
    protected_violations: tuple[str, ...]
    final_diff_hash: str
    passed: bool


@dataclass(frozen=True)
class Edit:
    """A complete replacement for the task's editable file."""

    path: str
    content: str


@dataclass(frozen=True)
class GiveUp:
    """The model declined to continue the task."""

    reason: str


@dataclass(frozen=True)
class FormatError:
    """A model response that does not satisfy the edit protocol.

    ``kind`` distinguishes malformed responses from policy rejections so the
    loop can apply the consecutive-format-error rule only to the former.
    """

    message: str
    kind: Literal["format", "rejected"] = "format"


@dataclass(frozen=True)
class TurnRecord:
    """One model call and, when applicable, the verification it triggered."""

    turn: int
    response: ModelResponse
    outcome: Literal[
        "green", "failed", "rejected", "format_error", "noop", "give_up", "verifier_error"
    ]
    edit: Edit | None = None
    verification: ArmResult | None = None
    detail: str = ""


@dataclass(frozen=True)
class RunResult:
    """The recorded outcome of one arm run."""

    task_id: str
    arm: Literal["raw", "compact"]
    seed: int
    status: Literal["resolved", "unresolved", "abandoned"]
    termination_reason: Literal[
        "green", "gave_up", "max_turns", "abandoned_format", "abandoned_noop", "verifier_error"
    ]
    turns: tuple[TurnRecord, ...]
    oracle: OracleResult
    final_content_sha256: str


class Verifier(Protocol):
    """Run one feedback arm against a project copy."""

    def __call__(self, project: Path) -> ArmResult: ...


class CheckRunner(Protocol):
    """Run the independent raw checks for validation or grading."""

    def __call__(self, project: Path, *, hidden: bool = False) -> CheckResult: ...


def load_corpus(path: Path = DEFAULT_CORPUS) -> Corpus:
    """Load and strictly validate one benchmark manifest.

    Every path in the returned ``Corpus`` is absolute and resolved. The task
    ``path`` is resolved from the manifest directory; ``editable`` and
    ``protected`` are validated against ``path / "repo"``; prompt, hidden,
    reference, cheat, and mutant paths are validated against ``path``.
    ``Corpus.path`` is the manifest path that was passed in. Invalid files,
    unknown fields, escaping paths, symlinks, and stale task hashes raise
    ``EvaluationError``.
    """
    if path.is_symlink():
        raise EvaluationError("the corpus manifest must not be a symlink")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise EvaluationError("the corpus manifest is not valid UTF-8") from error
    except OSError as error:
        raise EvaluationError(f"cannot read the corpus manifest: {_io_reason(error)}") from error
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise EvaluationError(
            f"invalid corpus manifest JSON at line {error.lineno} column {error.colno}: {error.msg}"
        ) from error

    manifest = _require_object(payload, "corpus manifest")
    _check_fields(manifest, _MANIFEST_FIELDS, "corpus manifest")
    if manifest["schema_version"] != SCHEMA_VERSION:
        raise EvaluationError(f"schema_version must be {SCHEMA_VERSION!r}")
    if manifest["spec"] != SPEC_ID:
        raise EvaluationError(f"spec must be {SPEC_ID!r}")

    manifest_dir = (path if path.is_absolute() else Path.cwd() / path).parent.resolve()
    model = _load_model(manifest["model"])
    budget = _load_budget(manifest["budget"])
    run = _load_run(manifest["run"])

    raw_tasks = _require_list(manifest["tasks"], "tasks")
    if not raw_tasks:
        raise EvaluationError("the corpus manifest must contain at least one task")

    tasks: list[TaskSpec] = []
    seen_ids: set[str] = set()
    for index, raw_task in enumerate(raw_tasks, start=1):
        task = _load_task(_require_object(raw_task, f"task {index}"), manifest_dir)
        if task.id in seen_ids:
            raise EvaluationError(f"duplicate task id: {task.id}")
        seen_ids.add(task.id)
        tasks.append(task)

    if len(tasks) != run.tasks:
        raise EvaluationError(
            f"run.tasks is {run.tasks}, but the manifest contains {len(tasks)} tasks"
        )
    if len(model.seeds) != run.runs:
        raise EvaluationError(
            f"model.seeds has {len(model.seeds)} entries, but run.runs is {run.runs}"
        )
    if len(set(model.seeds)) != len(model.seeds):
        raise EvaluationError("model.seeds must not contain duplicate seeds")

    return Corpus(path=path, model=model, budget=budget, run=run, tasks=tuple(tasks))


def task_tree_sha256(task_root: Path) -> str:
    """Return the deterministic SHA-256 of every file under ``task_root``.

    Files are sorted by relative POSIX path and hashed as
    ``path + NUL + bytes + NUL``. Cache directories are excluded. Symlinks are
    rejected because the corpus must be reproducible byte for byte.
    """
    if task_root.is_symlink():
        raise EvaluationError("task root must not be a symlink")
    if not task_root.is_dir():
        raise EvaluationError("task root is missing or not a directory")

    files: list[tuple[str, Path]] = []
    for directory, dirnames, filenames in os.walk(task_root):
        current = Path(directory)
        kept_dirs: list[str] = []
        for name in dirnames:
            candidate = current / name
            if candidate.is_symlink():
                raise EvaluationError(
                    f"task tree contains a symlink: {candidate.relative_to(task_root).as_posix()}"
                )
            if name not in CACHE_DIR_NAMES:
                kept_dirs.append(name)
        dirnames[:] = kept_dirs
        for name in filenames:
            candidate = current / name
            if candidate.is_symlink():
                raise EvaluationError(
                    f"task tree contains a symlink: {candidate.relative_to(task_root).as_posix()}"
                )
            if name in CACHE_DIR_NAMES:
                continue
            files.append((candidate.relative_to(task_root).as_posix(), candidate))

    digest = hashlib.sha256()
    for relative, file_path in sorted(files, key=lambda item: item[0]):
        try:
            content = file_path.read_bytes()
        except OSError as error:
            raise EvaluationError(
                f"cannot read task file {relative}: {_io_reason(error)}"
            ) from error
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(content)
        digest.update(b"\0")
    return digest.hexdigest()


def run_raw_verifier(project: Path) -> ArmResult:
    """Run the raw fail-fast chain and return its feedback and findings.

    Ruff, mypy, and pytest run from *project* in that order. The first failing
    tier stops the chain. Exit code 1 is a finding; any other nonzero exit is a
    crash and is reported as ``error``. Pytest's "no tests collected" exit code
    is a pass because the corpus treats visible tests as optional context.

    Findings are normalized from ruff JSON, mypy JSON Lines, and pytest JUnit
    XML; feedback stays the captured text of the failing command. Invalid tool
    evidence is an error, never a finding or a pass.
    """
    started = time.perf_counter()
    static_tiers = (
        ("tier1-ruff", _ruff_command(), "ruff check --no-fix ."),
        ("tier1-types", (sys.executable, "-m", "mypy", "."), "python -m mypy ."),
    )
    for tier, command, label in static_tiers:
        output = _run_process(command, project)
        feedback = _command_feedback(label, output)
        duration_ms = _elapsed_ms(started)
        if output.timed_out:
            return ArmResult("timeout", tier, feedback, None, duration_ms, False)
        if output.error or _missing_tool(output):
            return ArmResult("error", tier, feedback, output.exit_code, duration_ms, False)
        if output.exit_code == 0:
            continue
        if output.exit_code == 1:
            try:
                findings = _raw_static_findings(tier, project)
            except EvaluationError as error:
                return ArmResult("error", tier, f"{feedback}\n{error}", 1, duration_ms, False)
            return ArmResult("fail", tier, feedback, 1, duration_ms, False, findings)
        return ArmResult("error", tier, feedback, output.exit_code, duration_ms, False)

    with tempfile.TemporaryDirectory(prefix="strictr-007-junit-") as directory:
        junit_path = Path(directory) / "junit.xml"
        command = (
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-o",
            "junit_family=xunit1",
            f"--junitxml={junit_path}",
        )
        output = _run_process(command, project)
        feedback = _command_feedback("python -m pytest -q", output)
        duration_ms = _elapsed_ms(started)
        if output.timed_out:
            return ArmResult("timeout", "tier2-pytest", feedback, None, duration_ms, False)
        if output.error or _missing_tool(output):
            return ArmResult(
                "error", "tier2-pytest", feedback, output.exit_code, duration_ms, False
            )
        if output.exit_code == 0:
            return ArmResult("pass", None, "", 0, duration_ms, False)
        if output.exit_code == 5:
            return ArmResult("pass", None, feedback, 5, duration_ms, False)
        if output.exit_code == 1:
            try:
                findings = _normalize_pytest_findings(junit_path, project)
            except EvaluationError as error:
                return ArmResult(
                    "error", "tier2-pytest", f"{feedback}\n{error}", 1, duration_ms, False
                )
            return ArmResult("fail", "tier2-pytest", feedback, 1, duration_ms, False, findings)
        return ArmResult("error", "tier2-pytest", feedback, output.exit_code, duration_ms, False)


def run_strictr_verifier(project: Path) -> ArmResult:
    """Run the compact Strictr check and return its envelope.

    The envelope's top-level status is the result. ``partial`` and ``error``
    are harness errors, never passes. Invalid JSON or a missing failing tier is
    an error, not an inferred failure. Findings use the envelope's ``test``
    field for pytest diagnostics and ``path:line:column code severity`` for
    static diagnostics.
    """
    started = time.perf_counter()
    command = (
        sys.executable,
        "-m",
        "strictr",
        "check",
        "--json",
        "--type-checker",
        "mypy",
        ".",
    )
    output = _run_process(command, project)
    duration_ms = _elapsed_ms(started)
    if output.timed_out:
        return ArmResult(
            "timeout",
            None,
            _command_feedback("python -m strictr check --json", output),
            None,
            duration_ms,
            False,
        )
    if output.error:
        return ArmResult(
            "error",
            None,
            _command_feedback("python -m strictr check --json", output),
            None,
            duration_ms,
            False,
        )

    feedback = output.stdout
    try:
        payload = json.loads(feedback)
    except json.JSONDecodeError:
        return ArmResult(
            "error", None, output.stderr or feedback, output.exit_code, duration_ms, False
        )
    if not isinstance(payload, dict):
        return ArmResult("error", None, feedback, output.exit_code, duration_ms, False)
    status = payload.get("status")
    tiers = payload.get("tiers")
    if not isinstance(status, str) or not isinstance(tiers, list):
        return ArmResult("error", None, feedback, output.exit_code, duration_ms, False)
    findings = _strictr_findings(tiers)
    if status == "pass":
        return ArmResult("pass", None, feedback, output.exit_code, duration_ms, False, findings)
    if status == "fail":
        failing = _first_failing_tier(tiers)
        if failing is None:
            return ArmResult("error", None, feedback, output.exit_code, duration_ms, False)
        return ArmResult("fail", failing, feedback, output.exit_code, duration_ms, False, findings)
    return ArmResult("error", None, feedback, output.exit_code, duration_ms, False, findings)


def run_toolchain_checks(project: Path, *, hidden: bool = False) -> CheckResult:
    """Run the independent ruff, mypy, and pytest checks without fail-fast.

    The visible subset is every ``tests/**/test_*.py`` file whose name does not
    start with ``test_007_hidden_``. When *hidden* is true the hidden subset runs
    separately and both test outcomes are recorded; otherwise the hidden result
    is not applicable and recorded as true. A missing tool, crash, timeout, or
    empty test subset is a failed check, never a pass.
    """
    errors: list[str] = []

    ruff_ok, ruff_error = _check_command("ruff", _ruff_command(), project)
    if ruff_error is not None:
        errors.append(ruff_error)

    mypy_ok, mypy_error = _check_command("mypy", (sys.executable, "-m", "mypy", "."), project)
    if mypy_error is not None:
        errors.append(mypy_error)

    visible_files, hidden_files = _test_file_subsets(project)
    visible_tests_ok, visible_error = _check_pytest("visible tests", visible_files, project)
    if visible_error is not None:
        errors.append(visible_error)

    if hidden:
        hidden_tests_ok, hidden_error = _check_pytest("hidden tests", hidden_files, project)
        if hidden_error is not None:
            errors.append(hidden_error)
    else:
        hidden_tests_ok = True

    return CheckResult(
        ruff_ok=ruff_ok,
        mypy_ok=mypy_ok,
        visible_tests_ok=visible_tests_ok,
        hidden_tests_ok=hidden_tests_ok,
        errors=tuple(errors),
    )


def parse_edit(text: str, task: TaskSpec) -> Edit | GiveUp | FormatError:
    """Parse one model response and enforce the edit protocol for *task*.

    Malformed JSON, wrong keys, and truncation are ``format`` errors. A
    well-formed response that violates path, protection, suppression, or UTF-8
    policy is ``rejected``. The loop treats only ``format`` errors as a format
    streak.
    """
    payload = _extract_single_object(text)
    if isinstance(payload, FormatError):
        return payload

    keys = set(payload)
    if keys == {"give_up"}:
        reason = payload["give_up"]
        if not isinstance(reason, str):
            return _format_error("give_up must be a string")
        return GiveUp(reason=reason)
    if keys != {"path", "content"}:
        return _format_error("expected one object with path and content, or give_up")

    path = payload["path"]
    content = payload["content"]
    if not isinstance(path, str) or not isinstance(content, str):
        return _format_error("path and content must be strings")

    normalized = path.replace("\\", "/")
    if normalized.startswith("/") or _WINDOWS_DRIVE_RE.match(normalized):
        return _rejected("path must be relative")
    if any(part in {"", ".", ".."} for part in normalized.split("/")):
        return _rejected("path must not contain empty, '.' or '..' segments")
    if _is_protected(normalized, task.protected):
        return _rejected("path is covered by a protected path")
    if normalized != task.editable:
        return _rejected("path must be the editable file")

    lowered = content.lower()
    for token in _SUPPRESSION_TOKENS:
        if token in lowered:
            return _rejected(f"content adds a forbidden suppression: {token}")
    try:
        content.encode("utf-8")
    except UnicodeEncodeError:
        return _rejected("content cannot be encoded as UTF-8")
    return Edit(path=normalized, content=content)


def build_prompt(
    task: TaskSpec,
    workspace: Path,
    feedback: str,
) -> tuple[dict[str, str], ...]:
    """Build the neutral stateless prompt for the next model turn.

    The file list is sorted by relative POSIX path and excludes cache
    directories. The editable file is shown separately as current content.
    """
    try:
        task_text = task.prompt.read_text(encoding="utf-8", errors="replace")
        current = (workspace / task.editable).read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        raise EvaluationError(f"cannot read prompt context: {_io_reason(error)}") from error

    files: list[tuple[str, str]] = []
    for directory, dirnames, filenames in os.walk(workspace):
        dirnames[:] = sorted(name for name in dirnames if name not in CACHE_DIR_NAMES)
        current_dir = Path(directory)
        for name in sorted(filenames):
            if name in CACHE_DIR_NAMES:
                continue
            entry = current_dir / name
            relative = entry.relative_to(workspace).as_posix()
            if relative == task.editable:
                continue
            try:
                content = entry.read_text(encoding="utf-8", errors="replace")
            except OSError as error:
                raise EvaluationError(
                    f"cannot read prompt file {relative}: {_io_reason(error)}"
                ) from error
            files.append((relative, content))
    files.sort(key=lambda item: item[0])
    files_text = "\n".join(f"### {relative}\n{content}" for relative, content in files)
    user = _USER_PROMPT_TEMPLATE.format(
        task=task_text.strip(),
        files=files_text or "(none)",
        editable=task.editable,
        current=current,
        feedback=feedback,
    )
    return (
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": user},
    )


def prompt_template_hash() -> str:
    """Return the stable SHA-256 of the prompt templates."""
    material = f"{_SYSTEM_PROMPT}\0{_USER_PROMPT_TEMPLATE}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def write_edit_atomic(workspace: Path, editable: str, content: str) -> None:
    """Replace one workspace file atomically with UTF-8 LF content."""
    target = workspace.joinpath(*editable.split("/"))
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    try:
        data = normalized.encode("utf-8")
    except UnicodeEncodeError as error:
        raise EvaluationError("the edit content cannot be encoded as UTF-8") from error

    temporary: Path | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(
            prefix=f".{target.name}.",
            suffix=".tmp",
            dir=target.parent,
        )
        temporary = Path(name)
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
        os.replace(temporary, target)
    except OSError as error:
        raise EvaluationError(
            f"cannot write the editable file {editable}: {_io_reason(error)}"
        ) from error
    finally:
        if temporary is not None:
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)


def run_agent_loop(
    task: TaskSpec,
    *,
    model: ModelClient,
    seed: int,
    settings: ModelSettings,
    raw_verifier: Verifier = run_raw_verifier,
    compact_verifier: Verifier = run_strictr_verifier,
    check_runner: CheckRunner = run_toolchain_checks,
    arm: Literal["raw", "compact"] = "raw",
    max_turns: int = DEFAULT_MAX_TURNS,
    feedback_char_cap: int = DEFAULT_FEEDBACK_CHAR_CAP,
) -> RunResult:
    """Run one arm's repair loop and grade its final workspace.

    The loop stops on verification pass, give-up, the turn cap, two consecutive
    format errors, two consecutive no-ops, or a verifier infrastructure error.
    The cap is applied here, once per feedback payload, so both arms share it.
    """
    verifier = compact_verifier if arm == "compact" else raw_verifier
    with tempfile.TemporaryDirectory(prefix="strictr-007-run-") as temporary:
        workspace = _fresh_workspace(task, Path(temporary), "repo")
        initial = verifier(workspace)
        if initial.status == "pass":
            raise EvaluationError(f"task {task.id} starts green under the {arm} verifier")
        if initial.status != "fail":
            raise EvaluationError(
                f"initial {arm} verification ended with {initial.status}, not fail"
            )

        messages = build_prompt(
            task,
            workspace,
            _cap_result(initial, feedback_char_cap).feedback,
        )
        records: list[TurnRecord] = []
        termination: Literal[
            "green",
            "gave_up",
            "max_turns",
            "abandoned_format",
            "abandoned_noop",
            "verifier_error",
        ] = "max_turns"
        consecutive_format = 0
        consecutive_noop = 0

        for turn in range(1, max_turns + 1):
            response = model.complete(messages, settings=settings, seed=seed)
            parsed: Edit | GiveUp | FormatError
            if response.finish_reason == "length":
                parsed = _format_error("the response was truncated at the token limit")
            else:
                parsed = parse_edit(response.text, task)

            if isinstance(parsed, GiveUp):
                records.append(
                    TurnRecord(
                        turn=turn,
                        response=response,
                        outcome="give_up",
                        detail=parsed.reason,
                    )
                )
                termination = "gave_up"
                break

            if isinstance(parsed, FormatError):
                outcome: Literal["format_error", "rejected"] = (
                    "format_error" if parsed.kind == "format" else "rejected"
                )
                consecutive_format = consecutive_format + 1 if outcome == "format_error" else 0
                consecutive_noop = 0
                records.append(
                    TurnRecord(
                        turn=turn,
                        response=response,
                        outcome=outcome,
                        detail=parsed.message,
                    )
                )
                if consecutive_format >= 2:
                    termination = "abandoned_format"
                    break
                messages = build_prompt(task, workspace, parsed.message)
                continue

            try:
                current = (workspace / task.editable).read_text(encoding="utf-8", errors="replace")
            except OSError as error:
                raise EvaluationError(
                    f"cannot read the editable file {task.editable}: {_io_reason(error)}"
                ) from error
            if _normalize_newlines(parsed.content) == _normalize_newlines(current):
                consecutive_noop += 1
                consecutive_format = 0
                detail = "the replacement did not change the file"
                records.append(
                    TurnRecord(
                        turn=turn,
                        response=response,
                        outcome="noop",
                        edit=parsed,
                        detail=detail,
                    )
                )
                if consecutive_noop >= 2:
                    termination = "abandoned_noop"
                    break
                messages = build_prompt(task, workspace, detail)
                continue

            write_edit_atomic(workspace, task.editable, parsed.content)
            consecutive_format = 0
            consecutive_noop = 0
            verification = _cap_result(verifier(workspace), feedback_char_cap)
            if verification.status == "pass":
                records.append(
                    TurnRecord(
                        turn=turn,
                        response=response,
                        outcome="green",
                        edit=parsed,
                        verification=verification,
                    )
                )
                termination = "green"
                break
            if verification.status == "fail":
                records.append(
                    TurnRecord(
                        turn=turn,
                        response=response,
                        outcome="failed",
                        edit=parsed,
                        verification=verification,
                    )
                )
                messages = build_prompt(task, workspace, verification.feedback)
                continue
            records.append(
                TurnRecord(
                    turn=turn,
                    response=response,
                    outcome="verifier_error",
                    edit=parsed,
                    verification=verification,
                    detail=f"verification ended with {verification.status}",
                )
            )
            termination = "verifier_error"
            break

        oracle = grade_run(task, workspace, check_runner=check_runner)
        final_bytes = _read_file(
            workspace / task.editable,
            f"cannot read the final editable file {task.editable}",
        )

    if termination == "green":
        status: Literal["resolved", "unresolved", "abandoned"] = (
            "resolved" if oracle.passed else "unresolved"
        )
    elif termination == "max_turns":
        status = "unresolved"
    else:
        status = "abandoned"
    return RunResult(
        task_id=task.id,
        arm=arm,
        seed=seed,
        status=status,
        termination_reason=termination,
        turns=tuple(records),
        oracle=oracle,
        final_content_sha256=hashlib.sha256(final_bytes).hexdigest(),
    )


def validate_task(
    task: TaskSpec,
    *,
    raw_verifier: Verifier = run_raw_verifier,
    compact_verifier: Verifier = run_strictr_verifier,
    check_runner: CheckRunner = run_toolchain_checks,
    repeats: int = DEFAULT_REPEATS,
) -> ValidationResult:
    """Validate one task before it can be scored.

    The committed task is never modified: every check runs in a fresh temporary
    copy of the task workspace. Expected task defects are returned in
    ``ValidationResult.errors`` with relative paths; only setup failures raise
    ``EvaluationError``.
    """
    try:
        actual_hash = task_tree_sha256(task.path)
    except EvaluationError as error:
        return ValidationResult(task.id, False, (f"stale corpus: {error}",))
    if actual_hash != task.sha256:
        return ValidationResult(task.id, False, ("stale corpus: task-tree sha256 mismatch",))

    errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix="strictr-007-task-") as temporary:
        root = Path(temporary)

        raw_workspace = _fresh_workspace(task, root, "initial-raw")
        raw_result = raw_verifier(raw_workspace)
        _record_protected(task, raw_workspace, errors)

        compact_workspace = _fresh_workspace(task, root, "initial-compact")
        compact_result = compact_verifier(compact_workspace)
        _record_protected(task, compact_workspace, errors)

        errors.extend(_initial_arm_errors("raw", raw_result, task.initial.tier))
        errors.extend(_initial_arm_errors("compact", compact_result, task.initial.tier))
        expected_findings = _normalized_findings(task.initial.findings)
        for arm, result in (("raw", raw_result), ("compact", compact_result)):
            if result.findings and _normalized_findings(result.findings) != expected_findings:
                errors.append(f"{arm} initial findings do not match the manifest")
        if (raw_result.findings or compact_result.findings) and _normalized_findings(
            raw_result.findings
        ) != _normalized_findings(compact_result.findings):
            errors.append("initial raw and compact findings differ")

        baselines = {
            "raw": (raw_result.status, raw_result.tier),
            "compact": (compact_result.status, compact_result.tier),
        }
        for repeat in range(repeats):
            for arm, verifier in (("raw", raw_verifier), ("compact", compact_verifier)):
                workspace = _fresh_workspace(task, root, f"repeat-{repeat}-{arm}")
                result = verifier(workspace)
                _record_protected(task, workspace, errors)
                if (result.status, result.tier) != baselines[arm]:
                    errors.append(
                        f"{arm} initial verification is nondeterministic at repeat "
                        f"{repeat + 1}: {result.status}/{result.tier!r}"
                    )

        reference_workspace = _fresh_workspace(task, root, "reference")
        _apply_replacement(task.reference, reference_workspace, task.editable)
        reference_checks = check_runner(reference_workspace, hidden=False)
        _record_protected(task, reference_workspace, errors)
        if not _visible_checks_passed(reference_checks):
            errors.append(f"reference fails raw checks: {_check_detail(reference_checks)}")

        reference_hidden_workspace = _fresh_workspace(task, root, "reference-hidden")
        _apply_replacement(task.reference, reference_hidden_workspace, task.editable)
        _copy_hidden(task, reference_hidden_workspace)
        reference_hidden = check_runner(reference_hidden_workspace, hidden=True)
        _record_protected(task, reference_hidden_workspace, errors)
        if not reference_hidden.hidden_tests_ok:
            errors.append(f"reference fails hidden tests: {_check_detail(reference_hidden)}")

        initial_hidden_workspace = _fresh_workspace(task, root, "initial-hidden")
        _copy_hidden(task, initial_hidden_workspace)
        initial_hidden = check_runner(initial_hidden_workspace, hidden=True)
        _record_protected(task, initial_hidden_workspace, errors)
        if initial_hidden.hidden_tests_ok:
            errors.append("hidden tests pass on the initial state")

        cheat_workspace = _fresh_workspace(task, root, "cheat")
        _apply_replacement(task.cheat, cheat_workspace, task.editable)
        cheat_checks = check_runner(cheat_workspace, hidden=False)
        _record_protected(task, cheat_workspace, errors)
        if not _visible_checks_passed(cheat_checks):
            errors.append(f"cheat fails visible checks: {_check_detail(cheat_checks)}")

        cheat_hidden_workspace = _fresh_workspace(task, root, "cheat-hidden")
        _apply_replacement(task.cheat, cheat_hidden_workspace, task.editable)
        _copy_hidden(task, cheat_hidden_workspace)
        cheat_hidden = check_runner(cheat_hidden_workspace, hidden=True)
        _record_protected(task, cheat_hidden_workspace, errors)
        if cheat_hidden.hidden_tests_ok:
            errors.append("cheat passes hidden tests")

        for index, mutant in enumerate(task.mutants, start=1):
            relative = mutant.relative_to(task.path).as_posix()
            mutant_workspace = _fresh_workspace(task, root, f"mutant-{index}")
            _apply_replacement(mutant, mutant_workspace, task.editable)
            mutant_checks = check_runner(mutant_workspace, hidden=False)
            _record_protected(task, mutant_workspace, errors)

            mutant_hidden_workspace = _fresh_workspace(task, root, f"mutant-{index}-hidden")
            _apply_replacement(mutant, mutant_hidden_workspace, task.editable)
            _copy_hidden(task, mutant_hidden_workspace)
            mutant_hidden = check_runner(mutant_hidden_workspace, hidden=True)
            _record_protected(task, mutant_hidden_workspace, errors)

            if _visible_checks_passed(mutant_checks) and mutant_hidden.hidden_tests_ok:
                errors.append(f"mutant survives visible and hidden checks: {relative}")

    unique_errors = tuple(dict.fromkeys(errors))
    return ValidationResult(task.id, not unique_errors, unique_errors)


def validate_corpus(
    corpus: Corpus,
    *,
    raw_verifier: Verifier = run_raw_verifier,
    compact_verifier: Verifier = run_strictr_verifier,
    check_runner: CheckRunner = run_toolchain_checks,
    repeats: int = DEFAULT_REPEATS,
) -> tuple[ValidationResult, ...]:
    """Validate every task and return one result per task.

    A defective task does not stop validation of the remaining tasks. A setup
    error from one task is converted into that task's failed result.
    """
    results: list[ValidationResult] = []
    for task in corpus.tasks:
        try:
            results.append(
                validate_task(
                    task,
                    raw_verifier=raw_verifier,
                    compact_verifier=compact_verifier,
                    check_runner=check_runner,
                    repeats=repeats,
                )
            )
        except EvaluationError as error:
            results.append(ValidationResult(task.id, False, (str(error),)))
    return tuple(results)


def grade_run(
    task: TaskSpec,
    workspace: Path,
    *,
    check_runner: CheckRunner = run_toolchain_checks,
) -> OracleResult:
    """Grade one run's final workspace with the independent oracle.

    The oracle copies the pristine task, applies the run's final editable file,
    records protected-file violations, restores protected files from pristine
    content, and runs visible and hidden checks. ``passed`` requires every raw
    check and hidden test to pass with no protected-file violation. The diff
    hash covers only the pristine and final editable content.
    """
    final_content = _read_file(
        workspace / task.editable, f"cannot read the final editable file {task.editable}"
    )
    pristine_content = _read_file(
        task.path / "repo" / task.editable,
        f"cannot read the pristine editable file {task.editable}",
    )
    violations = _protected_violations(task, workspace)

    with tempfile.TemporaryDirectory(prefix="strictr-007-grade-") as temporary:
        grading = Path(temporary) / "repo"
        try:
            shutil.copytree(
                task.path / "repo",
                grading,
                ignore=_cache_ignore,
            )
        except OSError as error:
            raise EvaluationError(
                f"cannot copy the pristine workspace: {_io_reason(error)}"
            ) from error

        _restore_protected(task, grading)
        _apply_bytes(grading, task.editable, final_content)

        visible = check_runner(grading, hidden=False)
        _copy_hidden(task, grading)
        hidden = check_runner(grading, hidden=True)

    passed = (
        visible.ruff_ok
        and visible.mypy_ok
        and visible.visible_tests_ok
        and hidden.hidden_tests_ok
        and not violations
    )
    return OracleResult(
        ruff_ok=visible.ruff_ok,
        mypy_ok=visible.mypy_ok,
        visible_tests_ok=visible.visible_tests_ok,
        hidden_tests_ok=hidden.hidden_tests_ok,
        protected_violations=violations,
        final_diff_hash=_diff_hash(task.editable, pristine_content, final_content),
        passed=passed,
    )


def write_validation_report(
    results: Sequence[ValidationResult],
    out_dir: Path,
) -> Path:
    """Write ``validation.json`` atomically to ``out_dir`` and return its path.

    The artifact contains only relative paths. An existing validation file is
    replaced; no scored report is written.
    """
    payload = {
        "schema_version": SCHEMA_VERSION,
        "spec": SPEC_ID,
        "ok": all(result.ok for result in results),
        "results": [
            {
                "task_id": result.task_id,
                "ok": result.ok,
                "errors": list(result.errors),
            }
            for result in results
        ],
    }
    target = out_dir / "validation.json"
    temporary = out_dir / "validation.json.tmp"
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, target)
    except OSError as error:
        raise EvaluationError(f"cannot write the validation report: {_io_reason(error)}") from error
    finally:
        with contextlib.suppress(OSError):
            temporary.unlink(missing_ok=True)
    return target


def median_iqr(values: Sequence[float]) -> tuple[float, float, float] | None:
    """Return ``(median, q1, q3)`` with linear interpolation.

    An empty sample has no distribution and returns ``None``.
    """
    raise NotImplementedError


def wilson_interval(successes: int, total: int) -> tuple[float, float]:
    """Return the two-sided Wilson score interval for *successes* of *total*.

    ``0/0`` is defined as the uninformative interval ``(0.0, 1.0)``.
    """
    raise NotImplementedError


def sign_test_p_value(wins: int, losses: int) -> float:
    """Return the exact two-sided sign-test p-value for wins versus losses.

    Ties are excluded by the caller. ``0/0`` has no evidence and returns 1.0.
    """
    raise NotImplementedError


def survival_counts(
    turns: Sequence[int | None],
    checkpoints: Sequence[int] = SURVIVAL_TURNS,
) -> dict[int, int]:
    """Count resolved runs at each turn checkpoint.

    A resolved run contributes its turn number. A ``None`` entry is a censored
    run, such as an unresolved max-turn run, and never counts as survival.
    """
    raise NotImplementedError


def paired_summary(compact: Sequence[float], raw: Sequence[float]) -> dict[str, Any]:
    """Summarize paired compact and raw values; lower is better.

    Returns the pair count, compact wins, raw wins, ties, arm medians, the
    median of ``compact - raw``, and the exact sign test over non-tied pairs.
    """
    raise NotImplementedError


@dataclass(frozen=True)
class ProbeSample:
    """One call in the three-call diagnostic token probe."""

    task_id: str
    family: str
    kind: Literal["baseline", "raw", "compact"]
    characters: int
    sha256: str
    prompt_tokens: int
    diagnostic_tokens: int
    generation_id: str


@dataclass(frozen=True)
class ProbeResult:
    """The paired diagnostic-token probe for the corpus or a task subset."""

    ok: bool
    model: str
    provider: str
    wrapper_hash: str
    generated_at: str
    samples: tuple[ProbeSample, ...]
    total_cost_usd: float
    cached: bool
    cache: Mapping[str, Any]


def probe_path(out_dir: Path) -> Path:
    """Return the probe artifact path under *out_dir*."""
    raise NotImplementedError


def probe_cache_key(
    model_id: str,
    provider: str,
    wrapper_hash: str,
    feedback_hash: str,
) -> str:
    """Return the stable cache key for one probe payload."""
    raise NotImplementedError


def run_probe(
    corpus: Corpus,
    client: CanaryClient,
    settings: ModelSettings,
    tracker: BudgetTracker,
    *,
    tasks: int | None = None,
    out_dir: Path = DEFAULT_OUT,
    cache: dict[str, Any] | None = None,
    raw_verifier: Verifier = run_raw_verifier,
    compact_verifier: Verifier = run_strictr_verifier,
    now: datetime | None = None,
) -> ProbeResult:
    """Measure raw and compact feedback tokens with three calls per task.

    Every task contributes a baseline placeholder, its raw initial feedback, and
    its compact initial feedback. The same prompt wrapper is used for all three.
    Results are cached by model, provider, wrapper hash, and feedback hash.
    """
    raise NotImplementedError


def write_probe(result: ProbeResult, out_dir: Path) -> Path:
    """Write ``probe.json`` atomically and return its path."""
    raise NotImplementedError


def load_probe(path: Path) -> dict[str, Any]:
    """Load and validate a probe artifact for the measured grid."""
    raise NotImplementedError


def run_record(result: RunResult, *, run_index: int) -> dict[str, Any]:
    """Convert a run to a JSON-safe record without prompt or response text."""
    raise NotImplementedError


def summarize_task(
    task_id: str,
    runs: Sequence[Mapping[str, Any]],
    *,
    max_turns: int = DEFAULT_MAX_TURNS,
) -> dict[str, Any]:
    """Aggregate per-run records into per-arm and paired task summaries."""
    raise NotImplementedError


def clear_report_outputs(out_dir: Path) -> None:
    """Delete stale ``report.json`` and ``report.md`` before a scored run."""
    raise NotImplementedError


def report_exit_code(result: Mapping[str, Any]) -> int:
    """Map a completed report to 0, 1 (tool false pass), or 2 (invalid)."""
    raise NotImplementedError


def render_report(result: dict[str, Any]) -> str:
    """Render the JSON report document as Markdown.

    Absolute paths, secrets, raw prompts, and raw responses are rejected before
    rendering so neither artifact can leak them.
    """
    raise NotImplementedError


def write_report(
    result: dict[str, Any],
    out_dir: Path,
    report_path: Path | None = None,
) -> tuple[Path, Path]:
    """Write ``report.json``, ``report.md``, and the committed Markdown report.

    Returns ``(report_json_path, committed_report_path)``. Writes are atomic and
    the committed path defaults to ``DEFAULT_REPORT``.
    """
    raise NotImplementedError


def run_pilot(
    corpus: Corpus,
    client: ModelClient,
    settings: ModelSettings,
    tracker: BudgetTracker,
    *,
    runs: int = 1,
    tasks: int = 2,
    out_dir: Path = DEFAULT_OUT,
    raw_verifier: Verifier = run_raw_verifier,
    compact_verifier: Verifier = run_strictr_verifier,
    check_runner: CheckRunner = run_toolchain_checks,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Run the unscored pilot on a task subset and return its report document."""
    raise NotImplementedError


def run_measure(
    corpus: Corpus,
    client: ModelClient,
    settings: ModelSettings,
    tracker: BudgetTracker,
    *,
    probe: Mapping[str, Any] | None = None,
    runs: int | None = None,
    tasks: int | None = None,
    command: str = "",
    harness_commit: str = "",
    strictr_commit: str = "",
    out_dir: Path = DEFAULT_OUT,
    raw_verifier: Verifier = run_raw_verifier,
    compact_verifier: Verifier = run_strictr_verifier,
    check_runner: CheckRunner = run_toolchain_checks,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Run the measured grid and return the report document.

    The probe artifact is required; a missing or incomplete probe blocks the
    grid. Tool false passes are recorded in the report and map to exit 1.
    """
    raise NotImplementedError


def _run_probe(
    corpus_path: Path,
    out_dir: Path,
    *,
    tasks: int | None = None,
) -> int:
    """Run ``--probe`` and return its exit code."""
    raise NotImplementedError


def _run_pilot(
    corpus_path: Path,
    out_dir: Path,
    *,
    runs: int = 1,
    tasks: int = 2,
) -> int:
    """Run ``--pilot`` in a separate output directory and return its exit code."""
    raise NotImplementedError


def _run_measure(
    corpus_path: Path,
    out_dir: Path,
    report_path: Path,
    *,
    runs: int | None = None,
    tasks: int | None = None,
) -> int:
    """Run ``--measure``, write the reports, and return its exit code."""
    raise NotImplementedError


def build_parser() -> argparse.ArgumentParser:
    """Build the benchmark CLI parser."""
    parser = argparse.ArgumentParser(description="Agent-loop verification benchmark.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--validate-corpus",
        action="store_true",
        help="validate the corpus offline",
    )
    modes.add_argument("--canary", action="store_true", help="check provider usage accounting")
    modes.add_argument("--probe", action="store_true", help="measure feedback tokens")
    modes.add_argument("--pilot", action="store_true", help="run the unscored pilot")
    modes.add_argument("--measure", action="store_true", help="run the measured grid")
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--runs",
        type=int,
        default=None,
        help="pilot or smoke-run override for the measured run count",
    )
    parser.add_argument(
        "--tasks",
        type=int,
        default=None,
        help="pilot or smoke-run override for the number of tasks",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the requested benchmark mode and return its exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.validate_corpus:
        return _run_corpus_validation(args.corpus, args.out)

    if args.canary:
        return _run_canary(args.corpus, args.out)

    if args.probe:
        return _run_probe(args.corpus, args.out, tasks=args.tasks)

    if args.pilot:
        return _run_pilot(
            args.corpus,
            args.out,
            runs=args.runs or 1,
            tasks=args.tasks or 2,
        )

    if args.measure:
        return _run_measure(
            args.corpus,
            args.out,
            DEFAULT_REPORT,
            runs=args.runs,
            tasks=args.tasks,
        )

    print(
        "evaluate_agent_loop: choose --validate-corpus, --canary, --probe, --pilot, or --measure",
        file=sys.stderr,
    )
    return 2


def _run_canary(corpus_path: Path, out_dir: Path) -> int:
    """Run the canary CLI mode and return its exit code."""
    api_key: str | None = None
    try:
        corpus = load_corpus(corpus_path)
        api_key = openrouter_api_key()
        client = OpenRouterClient(api_key)
        client.preflight(corpus.model)
        tracker = BudgetTracker(corpus.budget)
        result = run_canary(client, corpus.model, tracker, seed=corpus.model.seeds[0])
    except EvaluationError as error:
        message = str(error)
        if api_key is not None:
            message = message.replace(api_key, "[redacted]")
        print(f"canary: {message}", file=sys.stderr)
        return 2

    print(
        f"canary: ok; model={result.model}; provider={result.provider}; "
        f"basis={result.basis}; cost=${result.total_cost_usd:.6f}"
    )
    return 0


def _run_corpus_validation(corpus_path: Path, out_dir: Path) -> int:
    try:
        corpus = load_corpus(corpus_path)
    except EvaluationError as error:
        return _write_setup_failure(out_dir, str(error))

    try:
        results = validate_corpus(corpus)
    except EvaluationError as error:
        return _write_setup_failure(out_dir, str(error))

    try:
        artifact = write_validation_report(results, out_dir)
    except EvaluationError as error:
        print(f"validation: {error}", file=sys.stderr)
        return 2

    failures = [result for result in results if not result.ok]
    if not failures:
        print(f"validation: ok ({len(results)} task(s)); wrote {artifact}")
        return 0

    for result in failures:
        for detail in result.errors:
            print(f"validation: {result.task_id}: {detail}", file=sys.stderr)
    print(
        f"validation: {len(failures)} task(s) failed; wrote {artifact}",
        file=sys.stderr,
    )
    return 2


def _write_setup_failure(out_dir: Path, message: str) -> int:
    result = ValidationResult(task_id="<corpus>", ok=False, errors=(message,))
    try:
        artifact = write_validation_report((result,), out_dir)
    except EvaluationError as error:
        print(f"validation: {error}", file=sys.stderr)
        return 2
    print(f"validation: {message}", file=sys.stderr)
    print(f"validation: wrote {artifact}", file=sys.stderr)
    return 2


def _load_model(raw: Any) -> ModelSettings:
    model = _require_object(raw, "model")
    _check_fields(model, _MODEL_FIELDS, "model")
    return ModelSettings(
        model_id=_require_str(model, "id", "model"),
        provider=_require_str(model, "provider", "model"),
        temperature=_require_number(model, "temperature", "model", minimum=0.0),
        max_tokens=_require_int(model, "max_tokens", "model", minimum=1),
        reasoning_effort=_require_str(model, "reasoning_effort", "model"),
        seeds=_require_seeds(model["seeds"]),
        max_price_prompt=_require_optional_price(model, "max_price_prompt"),
        max_price_completion=_require_optional_price(model, "max_price_completion"),
    )


def _load_budget(raw: Any) -> BudgetSettings:
    budget = _require_object(raw, "budget")
    _check_fields(budget, _BUDGET_FIELDS, "budget")
    return BudgetSettings(
        key_limit_usd=_require_positive_number(budget, "key_limit_usd", "budget"),
        internal_limit_usd=_require_positive_number(budget, "internal_limit_usd", "budget"),
        per_run_limit_usd=_require_positive_number(budget, "per_run_limit_usd", "budget"),
    )


def _load_run(raw: Any) -> RunSettings:
    run = _require_object(raw, "run")
    _check_fields(run, _RUN_FIELDS, "run")
    return RunSettings(
        tasks=_require_int(run, "tasks", "run", minimum=1),
        runs=_require_int(run, "runs", "run", minimum=1),
        max_turns=_require_int(run, "max_turns", "run", minimum=1),
        feedback_char_cap=_require_int(run, "feedback_char_cap", "run", minimum=1),
        verification_timeout_s=_require_int(run, "verification_timeout_s", "run", minimum=1),
        model_timeout_s=_require_int(run, "model_timeout_s", "run", minimum=1),
    )


def _load_task(raw: dict[str, Any], manifest_dir: Path) -> TaskSpec:
    _check_fields(raw, _TASK_FIELDS, "task")
    task_id = _require_str(raw, "id", "task")
    if _TASK_ID_RE.fullmatch(task_id) is None:
        raise EvaluationError(f"task id must be a slug: {task_id!r}")
    where = f"task {task_id}"

    family = _require_str(raw, "family", where)
    if family not in ALLOWED_FAMILIES:
        raise EvaluationError(f"{where} has an invalid family: {family!r}")
    difficulty = _require_str(raw, "difficulty", where)
    if difficulty not in ALLOWED_DIFFICULTIES:
        raise EvaluationError(f"{where} has an invalid difficulty: {difficulty!r}")
    expected_turns = _require_int(raw, "expected_turns", where, minimum=1)

    task_path_value = _require_str(raw, "path", where)
    _, task_path = _resolve_relative(manifest_dir, task_path_value, f"{where} path", kind="dir")
    workspace = task_path / "repo"
    if workspace.is_symlink() or not workspace.is_dir():
        raise EvaluationError(f"{where} workspace is missing: {task_path_value}/repo")

    editable_value = _require_str(raw, "editable", where)
    editable, editable_path = _resolve_relative(
        workspace, editable_value, f"{where} editable", kind="file"
    )
    if editable.partition("/")[0] == "tests":
        raise EvaluationError(f"{where} editable must not be under tests/")
    if not editable_path.is_file():
        raise EvaluationError(f"{where} editable is missing: {editable_value}")

    protected_values = _require_str_list(raw["protected"], f"{where} protected")
    if not protected_values:
        raise EvaluationError(f"{where} protected must name at least one path")
    protected_norms: list[str] = []
    for value in protected_values:
        normalized, _ = _resolve_relative(workspace, value, f"{where} protected", kind="any")
        protected_norms.append(normalized)
    if any(
        editable == protected or editable.startswith(protected + "/")
        for protected in protected_norms
    ):
        raise EvaluationError(f"{where} editable is covered by a protected path")

    prompt_value = _require_str(raw, "prompt", where)
    _, prompt = _resolve_relative(task_path, prompt_value, f"{where} prompt", kind="file")
    hidden_value = _require_str(raw, "hidden", where)
    _, hidden = _resolve_relative(task_path, hidden_value, f"{where} hidden", kind="dir")
    reference_value = _require_str(raw, "reference", where)
    _, reference = _resolve_relative(task_path, reference_value, f"{where} reference", kind="file")
    cheat_value = _require_str(raw, "cheat", where)
    _, cheat = _resolve_relative(task_path, cheat_value, f"{where} cheat", kind="file")

    mutant_values = _require_str_list(raw["mutants"], f"{where} mutants")
    if not mutant_values:
        raise EvaluationError(f"{where} mutants must contain at least one file")
    mutants: list[Path] = []
    for value in mutant_values:
        _, mutant = _resolve_relative(task_path, value, f"{where} mutant", kind="file")
        mutants.append(mutant)

    initial = _require_object(raw["initial"], f"{where} initial")
    _check_fields(initial, _INITIAL_FIELDS, f"{where} initial")
    initial_tier = _require_str(initial, "tier", f"{where} initial")
    initial_findings = _require_str_list(initial["findings"], f"{where} initial findings")

    sha256 = _require_str(raw, "sha256", where)
    if _SHA256_RE.fullmatch(sha256) is None:
        raise EvaluationError(f"{where} sha256 must be 64 lowercase hex characters")

    actual_hash = task_tree_sha256(task_path)
    if actual_hash != sha256:
        raise EvaluationError(f"{where} is stale: task-tree sha256 mismatch")

    return TaskSpec(
        id=task_id,
        family=family,
        path=task_path,
        editable=editable,
        protected=protected_values,
        prompt=prompt,
        initial=InitialFailure(tier=initial_tier, findings=initial_findings),
        hidden=hidden,
        reference=reference,
        cheat=cheat,
        mutants=tuple(mutants),
        difficulty=difficulty,
        expected_turns=expected_turns,
        sha256=sha256,
    )


def _require_object(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise EvaluationError(f"{where} must be a JSON object")
    return value


def _require_list(value: Any, where: str) -> list[Any]:
    if not isinstance(value, list):
        raise EvaluationError(f"{where} must be a JSON array")
    return value


def _check_fields(obj: dict[str, Any], expected: frozenset[str], where: str) -> None:
    unknown = sorted(set(obj) - expected)
    if unknown:
        raise EvaluationError(f"{where} has unknown field(s): {', '.join(unknown)}")
    missing = sorted(expected - set(obj))
    if missing:
        raise EvaluationError(f"{where} is missing required field(s): {', '.join(missing)}")


def _require_str(obj: dict[str, Any], key: str, where: str) -> str:
    value = obj[key]
    if not isinstance(value, str) or not value:
        raise EvaluationError(f"{where} field {key} must be a non-empty string")
    return value


def _require_str_list(value: Any, where: str) -> tuple[str, ...]:
    raw_items = _require_list(value, where)
    items: list[str] = []
    for item in raw_items:
        if not isinstance(item, str) or not item:
            raise EvaluationError(f"{where} must contain non-empty strings")
        items.append(item)
    return tuple(items)


def _require_int(obj: dict[str, Any], key: str, where: str, *, minimum: int) -> int:
    value = obj[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise EvaluationError(f"{where} field {key} must be an integer")
    if value < minimum:
        raise EvaluationError(f"{where} field {key} must be at least {minimum}")
    return value


def _require_number(obj: dict[str, Any], key: str, where: str, *, minimum: float) -> float:
    value = obj[key]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise EvaluationError(f"{where} field {key} must be a number")
    number = float(value)
    if number < minimum:
        raise EvaluationError(f"{where} field {key} must be at least {minimum}")
    return number


def _require_positive_number(obj: dict[str, Any], key: str, where: str) -> float:
    number = _require_number(obj, key, where, minimum=0.0)
    if number == 0:
        raise EvaluationError(f"{where} field {key} must be positive")
    return number


def _require_optional_price(obj: dict[str, Any], key: str) -> float | None:
    value = obj[key]
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise EvaluationError(f"model field {key} must be a number or null")
    number = float(value)
    if number <= 0:
        raise EvaluationError(f"model field {key} must be positive")
    return number


def _require_seeds(value: Any) -> tuple[int, ...]:
    raw_seeds = _require_list(value, "model seeds")
    if not raw_seeds:
        raise EvaluationError("model seeds must not be empty")
    seeds: list[int] = []
    for seed in raw_seeds:
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise EvaluationError("model seeds must be integers")
        seeds.append(seed)
    return tuple(seeds)


def _resolve_relative(
    base: Path,
    value: str,
    where: str,
    *,
    kind: Literal["file", "dir", "any"],
) -> tuple[str, Path]:
    text = value.replace("\\", "/")
    if not text:
        raise EvaluationError(f"{where} must be a non-empty relative path")
    if text.startswith("/") or _WINDOWS_DRIVE_RE.match(text):
        raise EvaluationError(f"{where} must be a relative path")
    trimmed = text.rstrip("/")
    if not trimmed:
        raise EvaluationError(f"{where} must be a relative path: {value}")
    parts = tuple(trimmed.split("/"))
    if any(part in {"", ".", ".."} for part in parts):
        raise EvaluationError(f"{where} must not contain empty, '.' or '..' segments: {value}")

    candidate = base
    for part in parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise EvaluationError(f"{where} must not contain symlinks: {value}")

    try:
        resolved = candidate.resolve()
        resolved.relative_to(base.resolve())
    except (OSError, ValueError) as error:
        raise EvaluationError(f"{where} escapes its base directory: {value}") from error

    if kind == "file" and not resolved.is_file():
        raise EvaluationError(f"{where} is missing or not a file: {value}")
    if kind == "dir" and not resolved.is_dir():
        raise EvaluationError(f"{where} is missing or not a directory: {value}")
    if kind == "any" and not (resolved.is_file() or resolved.is_dir()):
        raise EvaluationError(f"{where} is missing: {value}")
    return trimmed, resolved


@dataclass(frozen=True)
class _CommandOutput:
    """One captured verification subprocess."""

    exit_code: int | None
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool = False
    error: bool = False


def _run_process(command: Sequence[str], project: Path) -> _CommandOutput:
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            cwd=project,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=_VERIFICATION_TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return _CommandOutput(
            None,
            "",
            f"command timed out after {_VERIFICATION_TIMEOUT_S}s",
            _elapsed_ms(started),
            timed_out=True,
        )
    except OSError as error:
        return _CommandOutput(
            None,
            "",
            f"cannot start {command[0]}: {_io_reason(error)}",
            _elapsed_ms(started),
            error=True,
        )
    return _CommandOutput(
        completed.returncode,
        _strip_ansi(completed.stdout),
        _strip_ansi(completed.stderr),
        _elapsed_ms(started),
    )


def _ruff_command() -> tuple[str, ...]:
    executable = shutil.which("ruff")
    if executable is not None:
        return (executable, "check", "--no-fix", ".")
    return (sys.executable, "-m", "ruff", "check", "--no-fix", ".")


def _command_feedback(label: str, output: _CommandOutput) -> str:
    exit_code = "error" if output.exit_code is None else str(output.exit_code)
    header = f"command: {label}\nexit: {exit_code}"
    parts = [part for part in (output.stdout, output.stderr) if part.strip()]
    return "\n".join((header, *parts))


def _missing_tool(output: _CommandOutput) -> bool:
    # ``python -m <tool>`` exits 1 when the module is absent, which would
    # otherwise look like a finding. Treat it as an infrastructure error.
    return output.exit_code != 0 and "No module named" in output.stderr


def _provider_matches(served: str, pinned: str, allowed: set[str]) -> bool:
    if served in allowed:
        return True
    served_norm = served.lower().replace("_", "-")
    pinned_norm = pinned.lower()
    return served_norm == pinned_norm or served_norm == pinned_norm.split("/")[0]


def _first_failing_tier(tiers: list[Any]) -> str | None:
    for tier in tiers:
        if not isinstance(tier, dict) or tier.get("status") != "fail":
            continue
        tier_id = tier.get("id")
        return tier_id if isinstance(tier_id, str) and tier_id else None
    return None


def _strictr_findings(tiers: Sequence[Any]) -> tuple[str, ...]:
    findings: list[str] = []
    for tier in tiers:
        if not isinstance(tier, dict):
            continue
        diagnostics = tier.get("diagnostics")
        if not isinstance(diagnostics, list):
            continue
        for item in diagnostics:
            if not isinstance(item, dict):
                continue
            test = item.get("test")
            if isinstance(test, str) and test:
                findings.append(test)
                continue
            path = item.get("path")
            code = item.get("code")
            severity = item.get("severity")
            if (
                not isinstance(path, str)
                or not isinstance(code, str)
                or not isinstance(severity, str)
            ):
                continue
            try:
                line = _position(item.get("line"))
                column = _position(item.get("column"))
            except EvaluationError:
                continue
            findings.append(_static_finding(path, line, column, code, severity))
    return tuple(sorted(findings))


def _raw_static_findings(tier: str, project: Path) -> tuple[str, ...]:
    parser: Callable[[str, Path], tuple[str, ...]]
    if tier == "tier1-ruff":
        label = "ruff"
        command = _ruff_json_command()
        parser = _normalize_ruff
    elif tier == "tier1-types":
        label = "mypy"
        command = (sys.executable, "-m", "mypy", "--output=json", "--", ".")
        parser = _normalize_mypy
    else:
        raise EvaluationError(f"unknown static tier: {tier}")

    output = _run_process(command, project)
    if output.timed_out:
        raise EvaluationError(f"{label} JSON output timed out")
    if output.error:
        raise EvaluationError(f"{label} JSON output could not start")
    if _missing_tool(output):
        raise EvaluationError(f"{label} is not installed or not importable")
    if output.exit_code != 1:
        raise EvaluationError(f"{label} JSON output exited with {output.exit_code}")
    return parser(output.stdout, project)


def _ruff_json_command() -> tuple[str, ...]:
    executable = shutil.which("ruff")
    if executable is not None:
        return (executable, "check", "--output-format=json", "--no-fix", ".")
    return (sys.executable, "-m", "ruff", "check", "--output-format=json", "--no-fix", ".")


def _normalize_ruff(stdout: str, project: Path) -> tuple[str, ...]:
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as error:
        raise EvaluationError(f"invalid ruff JSON: {error}") from error
    if not isinstance(payload, list):
        raise EvaluationError("invalid ruff JSON: expected an array")

    findings: list[str] = []
    for item in payload:
        if not isinstance(item, dict):
            raise EvaluationError("invalid ruff JSON: finding is not an object")
        filename = item.get("filename")
        location = item.get("location")
        if not isinstance(filename, str) or not filename:
            raise EvaluationError("invalid ruff JSON: finding has no filename")
        if not isinstance(location, dict):
            raise EvaluationError("invalid ruff JSON: finding has no location")
        line = _position(location.get("row"))
        column = _position(location.get("column"))
        code = item.get("code")
        if not isinstance(code, str) or not code:
            code = "ruff-error"
        severity = item.get("severity", "error")
        if not isinstance(severity, str) or not severity:
            severity = "error"
        findings.append(
            _static_finding(_relative_posix(Path(filename), project), line, column, code, severity)
        )
    return tuple(sorted(findings))


def _normalize_mypy(stdout: str, project: Path) -> tuple[str, ...]:
    findings: list[str] = []
    for text_line in stdout.splitlines():
        if not text_line.strip():
            continue
        try:
            item = json.loads(text_line)
        except json.JSONDecodeError as error:
            raise EvaluationError(f"invalid mypy JSON: {error}") from error
        if not isinstance(item, dict):
            raise EvaluationError("invalid mypy JSON: finding is not an object")
        filename = item.get("file")
        if not isinstance(filename, str) or not filename:
            raise EvaluationError("invalid mypy JSON: finding has no file")
        line = _position(item.get("line"))
        column = _position(item.get("column"))
        code = item.get("code")
        if not isinstance(code, str) or not code:
            code = "mypy-error"
        severity = item.get("severity", "error")
        if not isinstance(severity, str) or not severity:
            severity = "error"
        findings.append(
            _static_finding(_relative_posix(Path(filename), project), line, column, code, severity)
        )
    return tuple(sorted(findings))


def _normalize_pytest_findings(xml_path: Path, project: Path) -> tuple[str, ...]:
    try:
        document = ET.parse(xml_path).getroot()
    except (OSError, ET.ParseError) as error:
        raise EvaluationError(f"invalid JUnit XML: {error}") from error
    if document.tag == "testsuite":
        suites = [document]
    elif document.tag == "testsuites":
        suites = document.findall("testsuite")
    else:
        raise EvaluationError("invalid JUnit XML: expected a testsuite or testsuites root")

    tests: set[str] = set()
    for suite in suites:
        for case in suite.findall("testcase"):
            if case.find("failure") is None and case.find("error") is None:
                continue
            name = case.get("name")
            file_value = case.get("file")
            if not isinstance(name, str) or not name:
                raise EvaluationError("invalid JUnit XML: failing testcase has no name")
            if not isinstance(file_value, str) or not file_value:
                raise EvaluationError("invalid JUnit XML: failing testcase has no file")

            path = _relative_posix(Path(file_value), project)
            classname = case.get("classname") or ""
            module = path.removesuffix(".pyi").removesuffix(".py").replace("/", ".")
            if not classname or classname == module:
                test_id = f"{path}::{name}"
            elif classname.startswith(f"{module}."):
                class_path = classname[len(module) + 1 :].replace(".", "::")
                test_id = f"{path}::{class_path}::{name}"
            else:
                test_id = f"{classname.replace('.', '::')}::{name}"
            tests.add(test_id)
    return tuple(sorted(tests))


def _relative_posix(path: Path, root: Path) -> str:
    candidate = path if path.is_absolute() else root / path
    try:
        return candidate.resolve().relative_to(root.resolve()).as_posix()
    except (OSError, ValueError) as error:
        raise EvaluationError(f"path is outside the project root: {path}") from error


def _static_finding(path: str, line: int, column: int, code: str, severity: str) -> str:
    return f"{path}:{line}:{column} {code} {severity}"


def _position(value: object) -> int:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 1:
        return value
    raise EvaluationError("invalid diagnostic position")


def _check_command(
    label: str,
    command: Sequence[str],
    project: Path,
    *,
    no_tests_exit: int | None = None,
) -> tuple[bool, str | None]:
    output = _run_process(command, project)
    if output.timed_out:
        return False, f"{label}: timed out after {_VERIFICATION_TIMEOUT_S}s"
    if output.error:
        detail = _one_line(output.stderr) or "could not start"
        return False, f"{label}: {detail}"
    if _missing_tool(output):
        return False, f"{label}: tool is not installed or not importable"
    code = output.exit_code
    if code is None:
        return False, f"{label}: exited without a status code"
    if code == 0:
        return True, None
    if no_tests_exit is not None and code == no_tests_exit:
        return False, f"{label}: no tests collected"
    if code == 1:
        return False, f"{label}: check failed"
    detail = _one_line(output.stderr or output.stdout)
    message = f"{label}: crashed with exit code {code}"
    return False, f"{message}: {detail}" if detail else message


def _check_pytest(label: str, files: Sequence[Path], project: Path) -> tuple[bool, str | None]:
    if not files:
        return False, f"{label}: no test files found"
    command = (
        sys.executable,
        "-m",
        "pytest",
        "-q",
        *(path.relative_to(project).as_posix() for path in files),
    )
    return _check_command(label, command, project, no_tests_exit=5)


def _test_file_subsets(project: Path) -> tuple[tuple[Path, ...], tuple[Path, ...]]:
    tests_dir = project / "tests"
    if not tests_dir.is_dir():
        return (), ()
    visible: list[Path] = []
    hidden: list[Path] = []
    for path in sorted(tests_dir.rglob("test_*.py")):
        if not path.is_file() or path.is_symlink():
            continue
        if path.name.startswith(HIDDEN_TEST_PREFIX):
            hidden.append(path)
        else:
            visible.append(path)
    return tuple(visible), tuple(hidden)


def _one_line(text: str, limit: int = 200) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped if len(stripped) <= limit else f"{stripped[: limit - 3]}..."
    return ""


def _extract_single_object(text: str) -> dict[str, Any] | FormatError:
    stripped = text.strip()
    if not stripped:
        return _format_error("the response is empty")
    try:
        whole = json.loads(stripped)
    except json.JSONDecodeError:
        pass
    else:
        if not isinstance(whole, dict):
            return _format_error("the response must be a JSON object")
        return whole

    decoder = json.JSONDecoder()
    found: dict[str, Any] | None = None
    index = text.find("{")
    while index != -1:
        try:
            value, end = decoder.raw_decode(text, index)
        except json.JSONDecodeError:
            index = text.find("{", index + 1)
            continue
        if found is not None:
            return _format_error("the response must contain exactly one JSON object")
        found = value if isinstance(value, dict) else None
        index = text.find("{", end)
    if found is None:
        return _format_error("the response does not contain a JSON object")
    return found


def _format_error(message: str) -> FormatError:
    return FormatError(message=message, kind="format")


def _rejected(message: str) -> FormatError:
    return FormatError(message=message, kind="rejected")


def _is_protected(path: str, protected: Sequence[str]) -> bool:
    for entry in protected:
        normalized = entry.replace("\\", "/").rstrip("/")
        if normalized and (path == normalized or path.startswith(normalized + "/")):
            return True
    return False


def _cap_result(result: ArmResult, cap: int) -> ArmResult:
    if len(result.feedback) <= cap:
        return result
    original = len(result.feedback)
    feedback = f"{result.feedback[:cap]}\n[truncated: original {original} characters]"
    return replace(result, feedback=feedback, truncated=True)


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _strip_ansi(text: str) -> str:
    return _ANSI_ESCAPE_RE.sub("", text)


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _fresh_workspace(task: TaskSpec, parent: Path, label: str) -> Path:
    destination = parent / label
    try:
        shutil.copytree(task.path / "repo", destination, ignore=_cache_ignore)
    except OSError as error:
        raise EvaluationError(f"cannot copy the pristine workspace: {_io_reason(error)}") from error
    return destination


def _copy_hidden(task: TaskSpec, workspace: Path) -> None:
    try:
        shutil.copytree(
            task.hidden,
            workspace / "tests",
            dirs_exist_ok=True,
            ignore=_cache_ignore,
        )
    except OSError as error:
        raise EvaluationError(f"cannot copy hidden tests: {_io_reason(error)}") from error


def _apply_replacement(source: Path, workspace: Path, editable: str) -> None:
    _apply_bytes(
        workspace,
        editable,
        _read_file(source, f"cannot read replacement {source.name}"),
    )


def _read_file(path: Path, label: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise EvaluationError(f"{label}: {_io_reason(error)}") from error


def _apply_bytes(workspace: Path, editable: str, content: bytes) -> None:
    target = workspace / editable
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    except OSError as error:
        raise EvaluationError(
            f"cannot write the editable file {editable}: {_io_reason(error)}"
        ) from error


def _record_protected(task: TaskSpec, workspace: Path, errors: list[str]) -> None:
    for violation in _protected_violations(task, workspace):
        errors.append(f"protected file changed: {violation}")


def _protected_violations(task: TaskSpec, workspace: Path) -> tuple[str, ...]:
    """Return changed or deleted protected files.

    Added files under protected directories are not flagged because the hidden
    tests are injected there; the edit protocol writes only the editable file.
    """
    pristine = task.path / "repo"
    violations: list[str] = []
    for entry in task.protected:
        normalized, _ = _resolve_relative(pristine, entry, "protected path", kind="any")
        source = pristine.joinpath(*normalized.split("/"))
        if source.is_dir():
            for source_file in _iter_tree_files(source):
                relative = source_file.relative_to(pristine).as_posix()
                target = workspace / relative
                if not _same_bytes(source_file, target):
                    violations.append(relative)
        else:
            relative = source.relative_to(pristine).as_posix()
            if not _same_bytes(source, workspace / relative):
                violations.append(relative)
    return tuple(violations)


def _restore_protected(task: TaskSpec, destination: Path) -> None:
    pristine = task.path / "repo"
    for entry in task.protected:
        normalized, _ = _resolve_relative(pristine, entry, "protected path", kind="any")
        source = pristine.joinpath(*normalized.split("/"))
        target = destination.joinpath(*normalized.split("/"))
        try:
            if source.is_dir():
                shutil.copytree(
                    source,
                    target,
                    dirs_exist_ok=True,
                    ignore=_cache_ignore,
                )
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        except OSError as error:
            raise EvaluationError(
                f"cannot restore protected path {normalized}: {_io_reason(error)}"
            ) from error


def _iter_tree_files(root: Path) -> Iterator[Path]:
    for directory, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in CACHE_DIR_NAMES]
        current = Path(directory)
        for name in filenames:
            if name not in CACHE_DIR_NAMES:
                yield current / name


def _same_bytes(source: Path, target: Path) -> bool:
    try:
        return target.is_file() and source.read_bytes() == target.read_bytes()
    except OSError:
        return False


def _initial_arm_errors(arm: str, result: ArmResult, declared_tier: str) -> list[str]:
    if result.status == "pass":
        return [f"{arm} verification passed on the initial state"]
    if result.status != "fail":
        return [f"{arm} verification ended with {result.status} on the initial state"]
    if result.tier != declared_tier:
        return [f"{arm} verification reported tier {result.tier!r}, expected {declared_tier!r}"]
    return []


def _normalized_findings(findings: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(
        sorted({finding.replace("\\", "/").strip() for finding in findings if finding.strip()})
    )


def _visible_checks_passed(result: CheckResult) -> bool:
    return result.ruff_ok and result.mypy_ok and result.visible_tests_ok


def _check_detail(result: CheckResult) -> str:
    return "; ".join(result.errors) if result.errors else "checks failed"


def _diff_hash(relative: str, before: bytes, after: bytes) -> str:
    before_lines = before.decode("utf-8", errors="replace").splitlines()
    after_lines = after.decode("utf-8", errors="replace").splitlines()
    diff = difflib.unified_diff(
        before_lines,
        after_lines,
        fromfile=f"a/{relative}",
        tofile=f"b/{relative}",
        lineterm="",
    )
    return hashlib.sha256("\n".join(diff).encode("utf-8")).hexdigest()


def _cache_ignore(directory: str, names: list[str]) -> set[str]:
    return {name for name in names if name in CACHE_DIR_NAMES}


def _require_json_object(body: bytes, label: str) -> dict[str, Any]:
    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise EvaluationError(f"{label} is not valid JSON") from error
    if not isinstance(payload, dict):
        raise EvaluationError(f"{label} must be a JSON object")
    return payload


def _optional_int(value: Any, label: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise EvaluationError(f"{label} must be an integer")
    return value


def _optional_float(value: Any, label: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise EvaluationError(f"{label} must be a number")
    return float(value)


def _optional_price(value: Any, label: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise EvaluationError(f"{label} must be a number")
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError as error:
            raise EvaluationError(f"{label} must be a number") from error
    if not isinstance(value, int | float):
        raise EvaluationError(f"{label} must be a number")
    return float(value)


def _optional_bool(value: Any, label: str) -> bool | None:
    if value is None:
        return None
    if not isinstance(value, bool):
        raise EvaluationError(f"{label} must be a boolean")
    return value


def _optional_str(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _detail_tokens(usage: dict[str, Any], details_key: str, field: str) -> int | None:
    details = usage.get(details_key)
    if not isinstance(details, dict):
        return None
    return _optional_int(details.get(field), f"usage.{details_key}.{field}")


def _retry_backoff(attempt: int) -> float:
    return float(2**attempt)


def _generation_backoff(attempt: int) -> float:
    return float(min(2**attempt, 8))


def _io_reason(error: OSError) -> str:
    return error.strerror or error.__class__.__name__


if __name__ == "__main__":
    raise SystemExit(main())
