"""Repository-mode differential evaluation harness.

The harness runs the public CLI against pinned repositories and compares its
static findings with raw ruff and mypy in the same environment.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS = REPO_ROOT / "tests/fixtures/eval/repos.json"
DEFAULT_OUT = REPO_ROOT / "build/eval/006"
CACHE_ROOT = REPO_ROOT / "build/eval/cache/006"

_ALLOWED_LICENSES = frozenset(
    {
        "Apache-2.0",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "ISC",
        "MIT",
        "MPL-2.0",
        "PSF-2.0",
    }
)
_ALLOWED_PLATFORMS = frozenset({"linux", "win32"})
_ALLOWED_INSTALLS = frozenset({"editable", "lockfile", "none", "requirements"})
_ALLOWED_TIERS = frozenset({"tier1-ruff", "tier1-types"})
_TIER_COMPARE = {"tier1-ruff": "ruff", "tier1-types": "mypy"}
_ENTRY_FIELDS = frozenset(
    {
        "archive_sha256",
        "commit",
        "groups",
        "install",
        "kind",
        "license",
        "name",
        "path",
        "paths",
        "platforms",
        "python",
        "requirements",
        "seed",
        "tools",
        "tools_source",
        "type_checker",
        "url",
    }
)
_SEED_FIELDS = frozenset({"compare", "content_file", "expected_tier", "expected_total", "path"})
_IGNORE = shutil.ignore_patterns(
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
)
_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_OFFLINE = False

type FindingKey = tuple[str, int, int, str, str]
type BaseKey = tuple[str, int, int, str]


class EvaluationError(RuntimeError):
    """A setup or corpus error that must abort the evaluation."""


@dataclass(frozen=True, slots=True)
class Seed:
    path: str
    content_file: str
    content: str
    expected_tier: str
    compare: str
    expected_total: int


@dataclass(frozen=True, slots=True)
class RepoEntry:
    name: str
    kind: str
    license: str
    python: str
    platforms: tuple[str, ...]
    paths: tuple[str, ...]
    type_checker: str
    tools: dict[str, str]
    tools_source: str
    install: str
    groups: tuple[str, ...]
    requirements: str | None
    seed: Seed | None
    path: Path | None
    url: str | None
    commit: str | None
    archive_sha256: str | None = None


@dataclass(frozen=True, slots=True)
class Finding:
    path: str
    line: int
    column: int
    code: str
    severity: str
    message: str


@dataclass(frozen=True, slots=True)
class CommandResult:
    command: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str
    duration_ms: int


@dataclass(frozen=True, slots=True)
class EnvInfo:
    python: str
    ruff: str
    mypy: str
    strictr: str
    root: Path
    ruff_version: str
    python_version: str
    probe_ms: int


@dataclass(frozen=True, slots=True)
class StrictrResult:
    status: str
    exit_code: int
    tiers: dict[str, dict[str, Any]]
    duration_ms: int


@dataclass(frozen=True, slots=True)
class BaselineResult:
    failing_tier: str | None
    findings: tuple[Finding, ...]
    commands: tuple[CommandResult, ...]
    duration_ms: int


def load_repo_manifest(path: Path) -> tuple[RepoEntry, ...]:
    """Load and validate the repository manifest."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise EvaluationError(f"cannot read manifest {path}: {error}") from error
    try:
        payload: Any = json.loads(text)
    except json.JSONDecodeError as error:
        raise EvaluationError(f"invalid manifest JSON: {error}") from error
    data = _as_dict(payload, "manifest")
    _check_keys(data, {"entries", "schema_version", "spec", "title"}, "manifest")
    if data.get("schema_version") != "1":
        raise EvaluationError("manifest schema_version must be '1'")
    raw_entries = _as_list(data.get("entries"), "entries")
    if not raw_entries:
        raise EvaluationError("manifest has no entries")
    entries: list[RepoEntry] = []
    names: set[str] = set()
    for index, raw in enumerate(raw_entries):
        entry = _parse_entry(raw, index, path.parent)
        if entry.name in names:
            raise EvaluationError(f"duplicate entry name: {entry.name}")
        names.add(entry.name)
        entries.append(entry)
    return tuple(entries)


def acquire(entry: RepoEntry, cache: Path, offline: bool) -> Path:
    """Fetch or copy the pinned source into the cache and return its path."""
    cache.mkdir(parents=True, exist_ok=True)
    if entry.kind == "local":
        if entry.path is None:
            raise EvaluationError(f"{entry.name}: local path missing")
        status = _git_checked(entry.path, "status", "--porcelain")
        if status:
            raise EvaluationError(f"{entry.name}: local worktree is dirty")
        commit = _git_checked(entry.path, "rev-parse", "HEAD")
        target = cache / "sources" / f"{entry.name}-{commit[:12]}"
        if target.exists():
            return target
        _copy(entry.path, target)
        return target
    if entry.kind != "git" or not entry.url or not entry.commit:
        raise EvaluationError(f"{entry.name}: incomplete git entry")
    target = cache / "sources" / f"{entry.name}-{entry.commit[:12]}"
    if target.exists():
        return target
    if offline:
        raise EvaluationError(f"{entry.name}: cache miss in offline mode")
    archive = _download(entry)
    with tempfile.TemporaryDirectory(prefix="strictr-source-") as temp:
        root = Path(temp)
        try:
            with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
                bundle.extractall(root, filter="data")
        except (OSError, tarfile.TarError) as error:
            raise EvaluationError(f"{entry.name}: cannot extract archive: {error}") from error
        children = [child for child in root.iterdir() if child.is_dir()]
        source = children[0] if len(children) == 1 else root
        _copy(source, target)
    return target


def prepare_env(entry: RepoEntry, source: Path, cache: Path) -> EnvInfo:
    """Create the project environment and install pinned tools."""
    if sys.platform not in entry.platforms:
        raise EvaluationError(
            f"{entry.name}: platform {sys.platform} not in {list(entry.platforms)}"
        )
    uv = shutil.which("uv")
    if uv is None:
        raise EvaluationError("uv is not installed")
    key = _env_key(entry, source)
    venv = cache / "venvs" / key
    python = _venv_python(venv)
    ruff = _venv_ruff(venv)
    if _OFFLINE:
        if not python.is_file() or not ruff.is_file():
            raise EvaluationError(f"{entry.name}: cached environment missing in offline mode")
    else:
        venv.parent.mkdir(parents=True, exist_ok=True)
        if not python.is_file():
            _run_checked(
                [uv, "venv", "--python", "3.12", str(venv)],
                cwd=source,
                timeout=600,
            )
        project_env = os.environ.copy()
        project_env["UV_PROJECT_ENVIRONMENT"] = str(venv)
        group_args = _group_args(entry.groups)
        if entry.install == "lockfile":
            _run_checked(
                [uv, "sync", "--frozen", *group_args],
                cwd=source,
                env=project_env,
                timeout=600,
            )
        elif entry.install == "requirements":
            requirements = entry.requirements or "requirements.txt"
            _run_checked(
                [uv, "pip", "install", "--python", str(python), "-r", requirements],
                cwd=source,
                timeout=600,
            )
        elif entry.install == "editable":
            _run_checked(
                [uv, "pip", "install", "--python", str(python), "-e", str(source), *group_args],
                cwd=source,
                timeout=600,
            )
        elif entry.install != "none":
            raise EvaluationError(f"{entry.name}: invalid install mode {entry.install}")
        _run_checked(
            [uv, "pip", "install", "--python", str(python), "--no-deps", "-e", str(REPO_ROOT)],
            cwd=REPO_ROOT,
            timeout=600,
        )
        _run_checked(
            [
                uv,
                "pip",
                "install",
                "--python",
                str(python),
                f"ruff=={entry.tools['ruff']}",
                f"mypy=={entry.tools['mypy']}",
            ],
            cwd=REPO_ROOT,
            timeout=600,
        )
    python_probe = _run_checked([str(python), "--version"], cwd=source, timeout=60)
    ruff_probe = _run_checked([str(ruff), "--version"], cwd=source, timeout=60)
    mypy_probe = _run_checked([str(python), "-m", "mypy", "--version"], cwd=source, timeout=60)
    strictr_probe = _run_checked(
        [str(python), "-m", "strictr", "--version"], cwd=source, timeout=60
    )
    python_version = _parse_version(python_probe.stdout, r"Python\s+(\d+\.\d+\.\d+)")
    ruff_version = _parse_version(ruff_probe.stdout, r"(\d+\.\d+\.\d+)")
    mypy_version = _parse_version(mypy_probe.stdout, r"(\d+\.\d+\.\d+)")
    strictr_version = _parse_version(strictr_probe.stdout, r"(\d+\.\d+\.\d+)")
    if ruff_version != entry.tools["ruff"]:
        raise EvaluationError(f"{entry.name}: ruff {ruff_version} != {entry.tools['ruff']}")
    if mypy_version != entry.tools["mypy"]:
        raise EvaluationError(f"{entry.name}: mypy {mypy_version} != {entry.tools['mypy']}")
    probe_ms = sum(
        item.duration_ms for item in (python_probe, ruff_probe, mypy_probe, strictr_probe)
    )
    return EnvInfo(
        python=str(python),
        ruff=str(ruff),
        mypy=mypy_version,
        strictr=strictr_version,
        root=venv,
        ruff_version=ruff_version,
        python_version=python_version,
        probe_ms=probe_ms,
    )


def apply_seed(entry: RepoEntry, source: Path) -> None:
    """Write the entry's seed file into *source*."""
    seed = entry.seed
    if seed is None:
        return
    target = source / seed.path
    if target.exists():
        raise EvaluationError(f"{entry.name}: seed path already exists: {seed.path}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(seed.content, encoding="utf-8")


def run_strictr(entry: RepoEntry, source: Path, env: EnvInfo) -> StrictrResult:
    """Run the public CLI in *source* and parse its envelope."""
    command = (
        env.python,
        "-m",
        "strictr",
        "check",
        "--json",
        "--no-tests",
        "--type-checker",
        "mypy",
        *entry.paths,
    )
    result = _run_timed(command, cwd=source, env=_tool_env(env), timeout=300)
    if result.returncode not in (0, 1, 2):
        raise EvaluationError(f"{entry.name}: strictr exit {result.returncode}")
    try:
        payload: Any = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise EvaluationError(f"{entry.name}: invalid Strictr JSON: {error}") from error
    data = _as_dict(payload, "strictr")
    status = _as_str(data.get("status"), "status")
    tiers: dict[str, dict[str, Any]] = {}
    for raw in _as_list(data.get("tiers"), "tiers"):
        tier = _as_dict(raw, "tier")
        tier_id = _as_str(tier.get("id"), "tier.id")
        tiers[tier_id] = tier
    return StrictrResult(
        status=status,
        exit_code=result.returncode,
        tiers=tiers,
        duration_ms=result.duration_ms,
    )


def run_baseline(entry: RepoEntry, source: Path, env: EnvInfo) -> BaselineResult:
    """Run the raw fail-fast static chain in *source*."""
    commands: list[CommandResult] = []
    syntax = _syntax_findings(source, entry.paths)
    if syntax:
        return BaselineResult("tier0", syntax, (CommandResult(("ast.parse",), 1, "", "", 0),), 0)
    paths = list(entry.paths)
    ruff_command = (
        env.ruff,
        "check",
        "--output-format=json",
        "--no-fix",
        "--",
        *paths,
    )
    ruff_result = _run_timed(ruff_command, cwd=source, env=_tool_env(env), timeout=300)
    commands.append(ruff_result)
    if ruff_result.returncode == 2:
        raise EvaluationError(f"{entry.name}: ruff failed: {ruff_result.stderr[:300]}")
    ruff_findings = normalize_ruff(ruff_result.stdout, source)
    if ruff_result.returncode == 1 or ruff_findings:
        return BaselineResult(
            "tier1-ruff",
            ruff_findings,
            tuple(commands),
            _total_ms(commands),
        )
    if ruff_result.returncode != 0:
        raise EvaluationError(f"{entry.name}: ruff exit {ruff_result.returncode}")

    mypy_command = (
        env.python,
        "-m",
        "mypy",
        "--output=json",
        "--",
        *paths,
    )
    mypy_result = _run_timed(mypy_command, cwd=source, env=_tool_env(env), timeout=300)
    commands.append(mypy_result)
    if mypy_result.returncode == 2:
        raise EvaluationError(f"{entry.name}: mypy failed: {mypy_result.stderr[:300]}")
    mypy_findings = normalize_mypy(mypy_result.stdout, source)
    if mypy_result.returncode == 1 or mypy_findings:
        return BaselineResult(
            "tier1-types",
            mypy_findings,
            tuple(commands),
            _total_ms(commands),
        )
    if mypy_result.returncode != 0:
        raise EvaluationError(f"{entry.name}: mypy exit {mypy_result.returncode}")
    return BaselineResult(None, (), tuple(commands), _total_ms(commands))


def normalize_ruff(stdout: str, root: Path) -> tuple[Finding, ...]:
    """Normalize ruff JSON output to findings."""
    try:
        payload: Any = json.loads(stdout)
    except json.JSONDecodeError as error:
        raise EvaluationError(f"invalid ruff JSON: {error}") from error
    findings: list[Finding] = []
    for raw in _as_list(payload, "ruff"):
        data = _as_dict(raw, "ruff finding")
        filename = _as_str(data.get("filename"), "ruff filename")
        location = _as_dict(data.get("location"), "ruff location")
        findings.append(
            Finding(
                path=_relative(Path(filename), root),
                line=_as_int(location.get("row"), "ruff row"),
                column=_as_int(location.get("column"), "ruff column"),
                code=_as_str(data.get("code") or "ruff-error", "ruff code"),
                severity="error",
                message=_normalize_message(
                    _as_str(data.get("message") or "", "ruff message"), root
                ),
            )
        )
    return tuple(findings)


def normalize_mypy(stdout: str, root: Path) -> tuple[Finding, ...]:
    """Normalize mypy JSON-lines output to findings."""
    findings: list[Finding] = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            payload: Any = json.loads(line)
        except json.JSONDecodeError as error:
            raise EvaluationError(f"invalid mypy JSON: {error}") from error
        data = _as_dict(payload, "mypy finding")
        filename = _as_str(data.get("file"), "mypy file")
        findings.append(
            Finding(
                path=_relative(Path(filename), root),
                line=_as_int(data.get("line"), "mypy line"),
                column=_as_int(data.get("column"), "mypy column"),
                code=_as_str(data.get("code") or "mypy-error", "mypy code"),
                severity=_as_str(data.get("severity") or "error", "mypy severity"),
                message=_normalize_message(
                    _as_str(data.get("message") or "", "mypy message"), root
                ),
            )
        )
    return tuple(findings)


def normalize_strictr(
    result: dict[str, Any], tier: str, root: Path | None = None
) -> tuple[Finding, ...]:
    """Normalize one Strictr tier's diagnostics to findings."""
    raw_tiers: Any = result.get("tiers")
    tier_data: dict[str, Any] | None = None
    if isinstance(raw_tiers, list):
        for raw in raw_tiers:
            candidate = _as_dict(raw, "strictr tier")
            if candidate.get("id") == tier:
                tier_data = candidate
                break
    else:
        raw_tier = result.get(tier)
        if isinstance(raw_tier, dict):
            tier_data = _as_dict(raw_tier, "strictr tier")
    if tier_data is None:
        raise EvaluationError(f"Strictr tier missing: {tier}")
    findings: list[Finding] = []
    for raw in _as_list(tier_data.get("diagnostics"), "diagnostics"):
        data = _as_dict(raw, "diagnostic")
        findings.append(
            Finding(
                path=_as_str(data.get("path"), "diagnostic path"),
                line=_as_int(data.get("line"), "diagnostic line"),
                column=_as_int(data.get("column"), "diagnostic column"),
                code=_as_str(data.get("code") or "strictr-error", "diagnostic code"),
                severity=_as_str(data.get("severity") or "error", "diagnostic severity"),
                message=_normalize_message(
                    _as_str(data.get("message") or "", "diagnostic message"), root
                ),
            )
        )
    return tuple(findings)


def diff_findings(expected: Iterable[Finding], actual: Iterable[Finding]) -> dict[str, list[str]]:
    """Compare expected and actual findings as multisets."""
    expected_list = list(expected)
    actual_list = list(actual)
    expected_counts = Counter(_identity(item) for item in expected_list)
    actual_counts = Counter(_identity(item) for item in actual_list)
    missing = [
        _format_key(key)
        for key, count in (expected_counts - actual_counts).items()
        for _ in range(count)
    ]
    extra = [
        _format_key(key)
        for key, count in (actual_counts - expected_counts).items()
        for _ in range(count)
    ]
    expected_by_base = _by_base(expected_list)
    actual_by_base = _by_base(actual_list)
    severity: list[str] = []
    for base in sorted(set(expected_by_base) | set(actual_by_base)):
        expected_sev = Counter(item.severity for item in expected_by_base.get(base, []))
        actual_sev = Counter(item.severity for item in actual_by_base.get(base, []))
        if expected_sev != actual_sev:
            severity.append(
                f"{_format_base(base)} expected {dict(expected_sev)} actual {dict(actual_sev)}"
            )
    expected_by_identity = _by_identity(expected_list)
    actual_by_identity = _by_identity(actual_list)
    message: list[str] = []
    for identity in sorted(set(expected_by_identity) & set(actual_by_identity)):
        expected_msg = Counter(item.message for item in expected_by_identity[identity])
        actual_msg = Counter(item.message for item in actual_by_identity[identity])
        if expected_msg != actual_msg:
            message.append(f"{_format_key(identity)} message differs")
    duplicate: list[str] = []
    for key in sorted(set(expected_counts) & set(actual_counts)):
        if expected_counts[key] != actual_counts[key] and (
            expected_counts[key] > 1 or actual_counts[key] > 1
        ):
            duplicate.append(
                f"{_format_key(key)} expected {expected_counts[key]} actual {actual_counts[key]}"
            )
    return {
        "missing": missing,
        "extra": extra,
        "severity": severity,
        "message": message,
        "duplicate": duplicate,
    }


def _sorted_limited(findings: Sequence[Finding]) -> list[Finding]:
    ordered = sorted(
        findings,
        key=lambda item: (item.path, item.line, item.column, item.code, item.message),
    )
    return ordered[:20] if len(ordered) > 20 else ordered


def compare_truncation(
    expected: Sequence[Finding],
    actual: Sequence[Finding],
    meta: dict[str, Any],
) -> dict[str, Any]:
    """Compare a tier's findings against the 20-diagnostic cap."""
    raw_count = len(expected)
    emitted_count = len(actual)
    parity = diff_findings(_sorted_limited(expected), actual)
    truncated = bool(meta.get("truncated", False))
    total_raw = meta.get("total_diagnostics")
    total = total_raw if isinstance(total_raw, int) and not isinstance(total_raw, bool) else None
    mismatches: list[str] = []
    if raw_count > 20:
        if not truncated:
            mismatches.append("truncated flag missing")
        if total != raw_count:
            mismatches.append(f"total_diagnostics {total} != {raw_count}")
        if emitted_count != 20:
            mismatches.append(f"emitted {emitted_count} findings, expected 20")
        if any(parity[key] for key in ("missing", "extra", "severity", "message", "duplicate")):
            mismatches.append("first-20 parity differs")
    elif total is not None and total > emitted_count:
        mismatches.append(f"diagnostic-count truncation {emitted_count} of {total}")
    return {
        "raw_count": raw_count,
        "emitted_count": emitted_count,
        "truncated": truncated,
        "total_diagnostics": total,
        "missing": parity["missing"],
        "extra": parity["extra"],
        "mismatches": mismatches,
    }


def summarize_latencies(values: Sequence[int]) -> dict[str, int]:
    """Return min, p50, p95, and max for *values*."""
    if not values:
        raise EvaluationError("no latency values")
    ordered = sorted(values)
    last = len(ordered) - 1
    return {
        "min": ordered[0],
        "p50": ordered[min(last, math.ceil(0.50 * len(ordered)) - 1)],
        "p95": ordered[min(last, math.ceil(0.95 * len(ordered)) - 1)],
        "max": ordered[last],
    }


def evaluate(entries: tuple[RepoEntry, ...], runs: int) -> dict[str, Any]:
    """Evaluate every manifest entry and return the result document."""
    if not entries:
        raise EvaluationError("empty corpus")
    if runs < 1:
        raise EvaluationError("runs must be at least 1")
    entries_out: list[dict[str, Any]] = []
    false_passes = 0
    false_positives = 0
    parity_differences = 0
    truncation_differences = 0
    error_count = 0
    for entry in entries:
        errors: list[str] = []
        source: Path | None = None
        env: EnvInfo | None = None
        commit = entry.commit or _git_optional(entry.path, "rev-parse", "HEAD")
        strictr_latencies: list[int] = []
        baseline_latencies: list[int] = []
        strictr_tiers: dict[str, list[int]] = {}
        baseline_tiers: dict[str, list[int]] = {}
        clean_status: str | None = None
        clean_exit = 0
        clean_tier2: dict[str, str] = {}
        clean_mismatches: list[str] = []
        clean_false_positive = False
        seeded: dict[str, Any] | None = None
        try:
            source = acquire(entry, CACHE_ROOT, _OFFLINE)
            _validate_entry_paths(entry, source)
            env = prepare_env(entry, source, CACHE_ROOT)
            for _ in range(runs):
                with tempfile.TemporaryDirectory(prefix="strictr-eval-") as temp:
                    strictr_copy = Path(temp) / "strictr"
                    baseline_copy = Path(temp) / "baseline"
                    _copy(source, strictr_copy)
                    _copy(source, baseline_copy)
                    strictr = run_strictr(entry, strictr_copy, env)
                    baseline = run_baseline(entry, baseline_copy, env)
                    strictr_latencies.append(strictr.duration_ms)
                    baseline_latencies.append(baseline.duration_ms)
                    if baseline.failing_tier is not None or baseline.findings:
                        raise EvaluationError(f"{entry.name}: clean baseline has findings")
                    if strictr.status != "pass" or strictr.exit_code != 0:
                        clean_false_positive = True
                        clean_mismatches.append(
                            f"clean run status {strictr.status} exit {strictr.exit_code}"
                        )
                    for tier_id in ("tier0", "tier1-ruff", "tier1-types"):
                        tier = strictr.tiers.get(tier_id)
                        if tier is None:
                            clean_mismatches.append(f"missing tier {tier_id}")
                        else:
                            duration = tier.get("duration_ms")
                            if isinstance(duration, int) and not isinstance(duration, bool):
                                strictr_tiers.setdefault(tier_id, []).append(duration)
                        if tier is not None and (
                            tier.get("status") != "pass" or tier.get("diagnostics")
                        ):
                            clean_mismatches.append(f"{tier_id} is not clean")
                    tier2 = strictr.tiers.get("tier2-pytest")
                    if tier2 is None:
                        clean_mismatches.append("missing tier2-pytest")
                    else:
                        clean_tier2 = {
                            "status": _as_str(tier2.get("status") or "", "tier2 status"),
                            "reason": _as_str(tier2.get("skipped_reason") or "", "tier2 reason"),
                        }
                        if (
                            clean_tier2["status"] != "skipped"
                            or clean_tier2["reason"] != "disabled_by_user"
                        ):
                            clean_mismatches.append("tier2 was not explicitly skipped")
                    if len(baseline.commands) >= 2:
                        baseline_tiers.setdefault("tier1-ruff", []).append(
                            baseline.commands[0].duration_ms
                        )
                        baseline_tiers.setdefault("tier1-types", []).append(
                            baseline.commands[1].duration_ms
                        )
                    if clean_status is None:
                        clean_status = strictr.status
                        clean_exit = strictr.exit_code
                    elif clean_status != strictr.status:
                        clean_mismatches.append("clean status changed across runs")
            seeded = _seeded_result(entry, source, env)
        except EvaluationError as error:
            errors.append(_safe_error(str(error), source))
        clean: dict[str, Any] = {
            "strictr_status": clean_status or ("error" if errors else "unknown"),
            "strictr_exit": clean_exit,
            "tier2": clean_tier2,
            "baseline": "error" if errors and clean_status is None else "pass",
            "false_positive": clean_false_positive,
            "mismatches": _unique(clean_mismatches),
        }
        if seeded is not None:
            false_passes += 1 if seeded["false_pass"] else 0
            parity_differences += sum(
                len(seeded[key]) for key in ("missing", "extra", "severity", "message", "duplicate")
            )
            truncation_differences += 1 if seeded["truncation"]["mismatches"] else 0
        false_positives += 1 if clean_false_positive else 0
        parity_differences += len(clean["mismatches"])
        error_count += len(_unique(errors))
        entries_out.append(
            {
                "name": entry.name,
                "kind": entry.kind,
                "url": entry.url,
                "commit": commit,
                "license": entry.license,
                "python": entry.python,
                "platforms": list(entry.platforms),
                "paths": list(entry.paths),
                "tools": dict(entry.tools),
                "tools_source": entry.tools_source,
                "install": entry.install,
                "seed": entry.seed.path if entry.seed is not None else None,
                "actual_tools": (
                    {
                        "ruff": env.ruff_version,
                        "mypy": env.mypy,
                        "strictr": env.strictr,
                        "python": env.python_version,
                    }
                    if env is not None
                    else {}
                ),
                "cache_used": True,
                "errors": _unique(errors),
                "clean": clean,
                "seeded": seeded,
                "latency_ms": {
                    "strictr": _latency_summary(strictr_latencies),
                    "baseline": _latency_summary(baseline_latencies),
                    "strictr_n": len(strictr_latencies),
                    "baseline_n": len(baseline_latencies),
                    "strictr_tiers": {
                        key: _latency_summary(values) for key, values in strictr_tiers.items()
                    },
                    "baseline_tiers": {
                        key: _latency_summary(values) for key, values in baseline_tiers.items()
                    },
                    "probe_ms": env.probe_ms if env is not None else 0,
                },
            }
        )
    ok = not (
        error_count
        or false_passes
        or false_positives
        or parity_differences
        or truncation_differences
    )
    limitations = [
        "Initial corpus; claims are limited to these pinned repositories.",
        "Static tiers only; pytest is never executed.",
        "Linux-first corpus; Click and Flask are not Windows-clean.",
        "A Windows subset (HTTPX, Starlette, Poetry, Strictr) is a follow-up.",
        "Local execution is not a sandbox.",
        "Python 3.12 project environments; the harness runs under its own Python.",
        "One seeded fault per entry; seeds are representative, not exhaustive.",
        "No mypy plugin case or 100k-LOC repository in this corpus.",
        "No mutation corpus, agent loop, or token accounting.",
    ]
    if runs < 5:
        limitations.append("Smoke measurement: fewer than 5 runs; latency is not final.")
    return {
        "schema_version": "1",
        "spec": "006",
        "commit": _repo_commit(),
        "generated_at": datetime.now(UTC).isoformat(),
        "command": f"python scripts/evaluate_repos.py --runs {runs}",
        "platform": sys.platform,
        "environment": {
            "python": "3.12",
            "harness_python": platform.python_version(),
            "platform": sys.platform,
            "machine": platform.machine(),
            "cpu_count": os.cpu_count() or 0,
        },
        "runs": runs,
        "entries": entries_out,
        "summary": {
            "entries": len(entries_out),
            "errors": error_count,
            "false_passes": false_passes,
            "false_positives": false_positives,
            "parity_differences": parity_differences,
            "truncation_differences": truncation_differences,
            "ok": ok,
        },
        "limitations": limitations,
    }


def render_report(result: dict[str, Any]) -> str:
    """Render the Markdown report from a result document."""
    lines = [
        "# Evaluation 006: Real-repository differential parity",
        "",
        f"- Date: {result.get('generated_at', 'unknown')}",
        f"- Commit: {result.get('commit', 'unknown')}",
        f"- Command: {result.get('command', 'unknown')}",
        f"- Platform: {result.get('platform', 'unknown')}",
        f"- Runs: {result.get('runs', 'unknown')}",
        "",
        "## Environment",
        "",
        "| Item | Value |",
        "|---|---|",
    ]
    environment = result.get("environment", {})
    if isinstance(environment, dict):
        for key in ("python", "harness_python", "platform", "machine", "cpu_count"):
            lines.append(f"| {key} | {environment.get(key, 'unknown')} |")
    lines.extend(
        [
            "",
            "## Summary",
            "",
            "| Metric | Value |",
            "|---|---|",
        ]
    )
    summary = result.get("summary", {})
    if isinstance(summary, dict):
        for key in (
            "entries",
            "errors",
            "false_passes",
            "false_positives",
            "parity_differences",
            "truncation_differences",
            "ok",
        ):
            lines.append(f"| {key} | {summary.get(key, '')} |")
    entries = result.get("entries", [])
    lines.extend(
        [
            "",
            "## Corpus provenance",
            "",
            "| Entry | License | Python | Platforms | Ruff | mypy | Tools source | Install |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            tools = entry.get("tools", {})
            if not isinstance(tools, dict):
                tools = {}
            platforms = ", ".join(str(item) for item in entry.get("platforms", []))
            lines.append(
                f"| {entry.get('name', 'unknown')} | {entry.get('license', '')} | "
                f"{entry.get('python', '')} | {platforms} | "
                f"{tools.get('ruff', '')} | {tools.get('mypy', '')} | "
                f"{entry.get('tools_source', '')} | {entry.get('install', '')} |"
            )
    lines.extend(
        [
            "",
            "## Actual tool versions",
            "",
            "| Entry | Python | Ruff | mypy | Strictr |",
            "|---|---|---|---|---|",
        ]
    )
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            actual = entry.get("actual_tools", {})
            if not isinstance(actual, dict):
                actual = {}
            lines.append(
                f"| {entry.get('name', 'unknown')} | {actual.get('python', '')} | "
                f"{actual.get('ruff', '')} | {actual.get('mypy', '')} | "
                f"{actual.get('strictr', '')} |"
            )
    lines.extend(
        [
            "",
            "## Corpus and outcomes",
            "",
            "| Entry | Source | Commit | Paths | Seed | Cache |",
            "|---|---|---|---|---|---|",
        ]
    )
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            source = entry.get("url") or "local"
            paths = ", ".join(_display_path(path) for path in entry.get("paths", []))
            seed = _display_path(entry.get("seed") or "")
            lines.append(
                f"| {entry.get('name', 'unknown')} | {source} | "
                f"{str(entry.get('commit', 'unknown'))[:12]} | {paths} | "
                f"{seed} | {entry.get('cache_used', '')} |"
            )
    lines.extend(
        [
            "",
            "## Clean results",
            "",
            "| Entry | Baseline | Strictr | Tier 2 | False positive | Mismatches |",
            "|---|---|---|---|---|---|",
        ]
    )
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            clean = entry.get("clean", {})
            if not isinstance(clean, dict):
                continue
            tier2 = clean.get("tier2", {})
            if not isinstance(tier2, dict):
                tier2 = {}
            mismatches = ", ".join(str(item) for item in clean.get("mismatches", []))
            tier2_text = f"{tier2.get('status', '')}/{tier2.get('reason', '')}"
            lines.append(
                f"| {entry.get('name', 'unknown')} | {clean.get('baseline', '')} | "
                f"{clean.get('strictr_status', '')} | {tier2_text} | "
                f"{clean.get('false_positive', '')} | {mismatches} |"
            )
    lines.extend(
        [
            "",
            "## Seeded parity",
            "",
            "Tier is the expected failing tier; Base is the baseline failing tier;",
            "Ms/Ex are missing/extra; FP is a false pass; Emit is the number of",
            "findings Strictr emitted; Tr is truncated; Tot is total_diagnostics.",
            "",
            "| Entry | Tier | Base | Ms | Ex | Sev | Msg | Dup | FP | Raw | Emit | Tr | Tot |",
            "|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|---:|",
        ]
    )
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            seeded = entry.get("seeded")
            if not isinstance(seeded, dict):
                continue
            truncation = seeded.get("truncation", {})
            if not isinstance(truncation, dict):
                truncation = {}
            lines.append(
                f"| {entry.get('name', 'unknown')} | {seeded.get('expected_tier', '')} | "
                f"{seeded.get('baseline_tier', '')} | {len(seeded.get('missing', []))} | "
                f"{len(seeded.get('extra', []))} | {len(seeded.get('severity', []))} | "
                f"{len(seeded.get('message', []))} | {len(seeded.get('duplicate', []))} | "
                f"{seeded.get('false_pass', '')} | {truncation.get('raw_count', '')} | "
                f"{truncation.get('emitted_count', '')} | "
                f"{truncation.get('truncated', '')} | "
                f"{truncation.get('total_diagnostics', '')} |"
            )
    lines.extend(["", "## Truncation", ""])
    truncation_lines: list[str] = []
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            seeded = entry.get("seeded")
            if not isinstance(seeded, dict):
                continue
            truncation = seeded.get("truncation", {})
            if isinstance(truncation, dict) and truncation.get("raw_count", 0) > 20:
                truncation_lines.append(
                    f"- {entry.get('name', 'unknown')}: raw "
                    f"{truncation.get('raw_count')}, emitted "
                    f"{truncation.get('emitted_count')}, truncated "
                    f"{truncation.get('truncated')}, total_diagnostics "
                    f"{truncation.get('total_diagnostics')}, mismatches "
                    f"{len(truncation.get('mismatches', []))}."
                )
    lines.extend(truncation_lines or ["- No entry exceeded the 20-diagnostic cap."])
    lines.extend(["", "## Errors", ""])
    error_lines: list[str] = []
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            errors = entry.get("errors", [])
            if isinstance(errors, list) and errors:
                error_lines.append(
                    f"- {entry.get('name', 'unknown')}: " + "; ".join(str(item) for item in errors)
                )
    lines.extend(error_lines or ["- No entry recorded a setup or run error."])
    lines.extend(
        [
            "",
            "## Latency",
            "",
            "| Entry | Configuration | N | min (ms) | p50 (ms) | p95 (ms) | max (ms) |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            latency = entry.get("latency_ms", {})
            if not isinstance(latency, dict):
                continue
            for configuration in ("strictr", "baseline"):
                values = latency.get(configuration, {})
                if not isinstance(values, dict):
                    continue
                sample_count = latency.get(f"{configuration}_n", result.get("runs", ""))
                lines.append(
                    f"| {entry.get('name', 'unknown')} | {configuration} | "
                    f"{sample_count} | {values.get('min', '')} | "
                    f"{values.get('p50', '')} | {values.get('p95', '')} | "
                    f"{values.get('max', '')} |"
                )
    lines.extend(
        [
            "",
            "## Tier latency",
            "",
            "| Entry | Configuration | Tier | min (ms) | p50 (ms) | p95 (ms) | max (ms) |",
            "|---|---|---|---:|---:|---:|---:|",
        ]
    )
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            latency = entry.get("latency_ms", {})
            if not isinstance(latency, dict):
                continue
            for configuration, key in (
                ("strictr", "strictr_tiers"),
                ("baseline", "baseline_tiers"),
            ):
                tiers = latency.get(key, {})
                if not isinstance(tiers, dict):
                    continue
                for tier_name, values in tiers.items():
                    if not isinstance(values, dict):
                        continue
                    lines.append(
                        f"| {entry.get('name', 'unknown')} | {configuration} | "
                        f"{tier_name} | {values.get('min', '')} | "
                        f"{values.get('p50', '')} | {values.get('p95', '')} | "
                        f"{values.get('max', '')} |"
                    )
    lines.extend(
        [
            "",
            "## Probe timing",
            "",
            "| Entry | Setup probe (ms) |",
            "|---|---:|",
        ]
    )
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            latency = entry.get("latency_ms", {})
            if isinstance(latency, dict):
                lines.append(f"| {entry.get('name', 'unknown')} | {latency.get('probe_ms', '')} |")
    lines.extend(
        [
            "",
            "Cold means a fresh project copy per run; project-local caches are cold",
            "and OS/interpreter caches are warm. Setup and dependency installation are",
            "excluded. The raw baseline does not probe tool versions per run; Strictr's",
            "wall clock includes its internal tool probes. The comparison is not a",
            "like-for-like tool-work comparison and is not a speed claim.",
            "",
            "## Method",
            "",
            "- Each run uses a fresh copy of the pinned source.",
            "- Strictr and the raw baseline run in the same project environment.",
            "- Tool versions come from each repository's lockfile, requirements file,",
            "  or pre-commit configuration and are verified before measurement.",
            "- Strictr runs with `--no-tests`; third-party tests are never executed.",
            "- Raw findings and Strictr findings are compared as multisets.",
            "- False passes and false positives are counted separately from parity.",
            "- Tier durations and setup version-probe time are recorded separately.",
            "",
            "## Limitations",
            "",
        ]
    )
    limitations = result.get("limitations", [])
    if isinstance(limitations, list):
        lines.extend(f"- {item}" for item in limitations)
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "Parity and false-pass results are the primary evidence. Latency is",
            "gateway overhead, not a speed claim. Errors are setup, corpus, or",
            "timeout failures and exit 2; they are not parity results. These",
            "numbers are limited to the measured corpus, platform, and tool versions.",
            "`docs/product/evaluation.md` targets remain hypotheses, not release",
            "claims.",
            "",
        ]
    )
    return "\n".join(lines)


def write_outputs(result: dict[str, Any], out_dir: Path) -> None:
    """Write report.json and report.md into *out_dir*."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(
        json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (out_dir / "report.md").write_text(render_report(result), encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments, evaluate, write outputs, and return the exit code."""
    parser = argparse.ArgumentParser(prog="evaluate_repos")
    parser.add_argument("--corpus", default=str(DEFAULT_CORPUS))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--runs", type=_positive_int, default=10)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args(argv)
    global _OFFLINE
    _OFFLINE = bool(args.offline)
    corpus = Path(args.corpus)
    out_dir = Path(args.out)
    if not corpus.is_absolute():
        corpus = Path.cwd() / corpus
    if not out_dir.is_absolute():
        out_dir = Path.cwd() / out_dir
    try:
        entries = load_repo_manifest(corpus)
        if not entries:
            raise EvaluationError("empty corpus")
        result = evaluate(entries, args.runs)
        write_outputs(result, out_dir)
    except EvaluationError as error:
        print(f"evaluate_repos: {error}", file=sys.stderr)
        return 2
    summary = result.get("summary", {})
    if not isinstance(summary, dict):
        return 1
    if summary.get("errors", 0):
        return 2
    return 0 if summary.get("ok") else 1


def _seeded_result(entry: RepoEntry, source: Path, env: EnvInfo) -> dict[str, Any] | None:
    if entry.seed is None:
        return None
    seed = entry.seed
    with tempfile.TemporaryDirectory(prefix="strictr-seed-") as temp:
        strictr_copy = Path(temp) / "strictr"
        baseline_copy = Path(temp) / "baseline"
        _copy(source, strictr_copy)
        _copy(source, baseline_copy)
        apply_seed(entry, strictr_copy)
        apply_seed(entry, baseline_copy)
        baseline = run_baseline(entry, baseline_copy, env)
        strictr = run_strictr(entry, strictr_copy, env)
    if baseline.failing_tier != seed.expected_tier:
        raise EvaluationError(
            f"{entry.name}: seed failed at {baseline.failing_tier}, expected {seed.expected_tier}"
        )
    if len(baseline.findings) != seed.expected_total:
        raise EvaluationError(
            f"{entry.name}: seed produced {len(baseline.findings)} findings, "
            f"expected {seed.expected_total}"
        )
    false_pass = strictr.status == "pass" or strictr.exit_code == 0
    tier = strictr.tiers.get(seed.expected_tier)
    findings = normalize_strictr(strictr.tiers, seed.expected_tier, source) if tier else ()
    expected = _sorted_limited(baseline.findings)
    parity = diff_findings(expected, findings)
    meta = tier.get("meta", {}) if tier else {}
    truncation = compare_truncation(
        baseline.findings,
        findings,
        meta if isinstance(meta, dict) else {},
    )
    mismatches: list[str] = []
    if false_pass:
        mismatches.append("Strictr passed a seeded fault")
    if strictr.status != "fail":
        mismatches.append(f"seeded status {strictr.status}")
    return {
        "seed": seed.path,
        "expected_tier": seed.expected_tier,
        "baseline_tier": baseline.failing_tier,
        "strictr_status": strictr.status,
        "false_pass": false_pass,
        "missing": parity["missing"],
        "extra": parity["extra"],
        "severity": parity["severity"],
        "message": parity["message"],
        "duplicate": parity["duplicate"],
        "truncation": truncation,
        "mismatches": mismatches,
    }


def _parse_entry(raw: Any, index: int, manifest_dir: Path) -> RepoEntry:
    data = _as_dict(raw, f"entries[{index}]")
    _check_keys(data, _ENTRY_FIELDS, f"entries[{index}]")
    name = _as_str(data.get("name"), "name")
    if not _NAME_RE.match(name):
        raise EvaluationError(f"invalid entry name: {name!r}")
    kind = _as_str(data.get("kind"), "kind")
    if kind not in {"git", "local"}:
        raise EvaluationError(f"{name}: invalid kind {kind!r}")
    license_id = _as_str(data.get("license"), "license")
    if license_id not in _ALLOWED_LICENSES:
        raise EvaluationError(f"{name}: unsupported license {license_id!r}")
    python = _as_str(data.get("python"), "python")
    if python != "3.12":
        raise EvaluationError(f"{name}: unsupported Python {python!r}")
    platforms = tuple(
        _as_str(item, "platforms") for item in _as_list(data.get("platforms"), "platforms")
    )
    if not platforms or any(item not in _ALLOWED_PLATFORMS for item in platforms):
        raise EvaluationError(f"{name}: invalid platforms {list(platforms)}")
    paths = tuple(_relative_string(item, "paths") for item in _as_list(data.get("paths"), "paths"))
    if not paths:
        raise EvaluationError(f"{name}: empty paths")
    type_checker = _as_str(data.get("type_checker"), "type_checker")
    if type_checker != "mypy":
        raise EvaluationError(f"{name}: unsupported type checker {type_checker!r}")
    tools_data = _as_dict(data.get("tools"), "tools")
    _check_keys(tools_data, {"mypy", "ruff"}, "tools")
    tools = {
        "ruff": _as_str(tools_data.get("ruff"), "tools.ruff"),
        "mypy": _as_str(tools_data.get("mypy"), "tools.mypy"),
    }
    tools_source = _as_str(data.get("tools_source"), "tools_source")
    install = _as_str(data.get("install"), "install")
    if install not in _ALLOWED_INSTALLS:
        raise EvaluationError(f"{name}: invalid install mode {install!r}")
    groups_raw = data.get("groups")
    groups = (
        tuple(_as_str(item, "groups") for item in _as_list(groups_raw, "groups"))
        if groups_raw is not None
        else ()
    )
    if groups and install not in {"editable", "lockfile"}:
        raise EvaluationError(f"{name}: groups require editable or lockfile")
    requirements_raw = data.get("requirements")
    requirements = (
        _as_str(requirements_raw, "requirements") if requirements_raw is not None else None
    )
    if install == "requirements":
        requirements = requirements or "requirements.txt"
    elif requirements is not None:
        raise EvaluationError(f"{name}: requirements only valid for requirements mode")
    seed = (
        _parse_seed(data.get("seed"), paths, manifest_dir) if data.get("seed") is not None else None
    )
    archive_raw = data.get("archive_sha256")
    archive_sha256 = _as_str(archive_raw, "archive_sha256") if archive_raw is not None else None
    if archive_sha256 is not None and not re.match(r"^[0-9a-f]{64}$", archive_sha256):
        raise EvaluationError(f"{name}: invalid archive_sha256")
    local_path: Path | None = None
    url: str | None = None
    commit: str | None = None
    if kind == "local":
        path_value = _as_str(data.get("path"), "path")
        local_path = Path(path_value)
        if not local_path.is_absolute():
            local_path = REPO_ROOT / local_path
        local_path = local_path.resolve()
        if not local_path.is_dir():
            raise EvaluationError(f"{name}: local path is not a directory")
        for declared in paths:
            if not (local_path / declared).exists():
                raise EvaluationError(f"{name}: missing path {declared!r}")
        if data.get("url") is not None or data.get("commit") is not None:
            raise EvaluationError(f"{name}: local entry must not have url/commit")
    else:
        if data.get("path") is not None:
            raise EvaluationError(f"{name}: git entry must not have path")
        url = _as_str(data.get("url"), "url")
        commit = _as_str(data.get("commit"), "commit")
        if not url.startswith("https://"):
            raise EvaluationError(f"{name}: url must be https")
        if not _SHA_RE.match(commit):
            raise EvaluationError(f"{name}: commit must be a full 40-hex SHA")
    return RepoEntry(
        name=name,
        kind=kind,
        license=license_id,
        python=python,
        platforms=platforms,
        paths=paths,
        type_checker=type_checker,
        tools=tools,
        tools_source=tools_source,
        install=install,
        groups=groups,
        requirements=requirements,
        seed=seed,
        path=local_path,
        url=url,
        commit=commit,
        archive_sha256=archive_sha256,
    )


def _parse_seed(raw: Any, paths: tuple[str, ...], manifest_dir: Path) -> Seed:
    data = _as_dict(raw, "seed")
    _check_keys(data, _SEED_FIELDS, "seed")
    path = _relative_string(data.get("path"), "seed.path")
    if not path.endswith(".py"):
        raise EvaluationError("seed.path must end with .py")
    seed_path = Path(path)
    if not any(seed_path == Path(prefix) or Path(prefix) in seed_path.parents for prefix in paths):
        raise EvaluationError(f"seed.path {path!r} is not under a declared path")
    content_file = _relative_string(data.get("content_file"), "seed.content_file")
    content_path = (manifest_dir / content_file).resolve()
    if not content_path.is_file():
        raise EvaluationError(f"seed content file missing: {content_file!r}")
    try:
        content = content_path.read_text(encoding="utf-8")
    except OSError as error:
        raise EvaluationError(f"cannot read seed content: {error}") from error
    try:
        ast.parse(content)
    except SyntaxError as error:
        raise EvaluationError(f"seed content does not parse: {error}") from error
    expected_tier = _as_str(data.get("expected_tier"), "seed.expected_tier")
    if expected_tier not in _ALLOWED_TIERS:
        raise EvaluationError(f"invalid seed expected_tier {expected_tier!r}")
    compare = _as_str(data.get("compare"), "seed.compare")
    if _TIER_COMPARE[expected_tier] != compare:
        raise EvaluationError("seed compare does not match expected_tier")
    expected_total = _as_int(data.get("expected_total"), "seed.expected_total")
    if expected_total < 1:
        raise EvaluationError("seed.expected_total must be at least 1")
    return Seed(
        path=path,
        content_file=content_file,
        content=content,
        expected_tier=expected_tier,
        compare=compare,
        expected_total=expected_total,
    )


def _as_dict(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise EvaluationError(f"{field} must be an object")
    return value


def _as_list(value: Any, field: str) -> list[Any]:
    if not isinstance(value, list):
        raise EvaluationError(f"{field} must be an array")
    return value


def _as_str(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise EvaluationError(f"{field} must be a non-empty string")
    return value


def _as_int(value: Any, field: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise EvaluationError(f"{field} must be an integer")
    return value


def _check_keys(mapping: dict[str, Any], allowed: set[str] | frozenset[str], field: str) -> None:
    unknown = set(mapping) - allowed
    if unknown:
        raise EvaluationError(f"{field} has unknown fields: {sorted(unknown)}")


def _relative_string(value: Any, field: str) -> str:
    text = _as_str(value, field)
    path = Path(text)
    if path.is_absolute() or ".." in path.parts or text in {"", "."}:
        raise EvaluationError(f"{field} must be a relative path")
    return path.as_posix()


def _relative(path: Path, root: Path) -> str:
    candidate = path if path.is_absolute() else root / path
    try:
        return candidate.resolve().relative_to(root.resolve()).as_posix()
    except ValueError as error:
        raise EvaluationError(f"path outside project root: {path}") from error


def _normalize_message(message: str, root: Path | None) -> str:
    if root is None:
        return message
    return message.replace(str(root), "<root>")


def _validate_entry_paths(entry: RepoEntry, source: Path) -> None:
    for declared in entry.paths:
        if not (source / declared).exists():
            raise EvaluationError(f"{entry.name}: missing path {declared!r}")


def _latency_summary(values: Sequence[int]) -> dict[str, int]:
    if not values:
        return {"min": 0, "p50": 0, "p95": 0, "max": 0}
    return summarize_latencies(values)


def _safe_error(message: str, source: Path | None) -> str:
    prefixes = [str(REPO_ROOT), str(CACHE_ROOT)]
    if source is not None:
        prefixes.append(str(source))
    for prefix in prefixes:
        message = message.replace(prefix, "<path>")
    message = re.sub(r"[A-Za-z]:\\[^\s]+", "<path>", message)
    message = re.sub(r"/(?:mnt|home|tmp)/[^\s]+", "<path>", message)
    return message[:300]


def _display_path(value: Any) -> str:
    text = str(value)
    if re.match(r"^[A-Za-z]:[\\/]", text) or text.startswith("/"):
        return "<absolute>"
    return text


def _identity(finding: Finding) -> FindingKey:
    return (finding.path, finding.line, finding.column, finding.code, finding.severity)


def _base(finding: Finding) -> BaseKey:
    return (finding.path, finding.line, finding.column, finding.code)


def _format_key(key: FindingKey) -> str:
    path, line, column, code, severity = key
    return f"{path}:{line}:{column} {code} {severity}"


def _format_base(key: BaseKey) -> str:
    path, line, column, code = key
    return f"{path}:{line}:{column} {code}"


def _by_base(items: Iterable[Finding]) -> dict[BaseKey, list[Finding]]:
    grouped: dict[BaseKey, list[Finding]] = {}
    for item in items:
        grouped.setdefault(_base(item), []).append(item)
    return grouped


def _by_identity(items: Iterable[Finding]) -> dict[FindingKey, list[Finding]]:
    grouped: dict[FindingKey, list[Finding]] = {}
    for item in items:
        grouped.setdefault(_identity(item), []).append(item)
    return grouped


def _syntax_findings(source: Path, paths: tuple[str, ...]) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    for path in _iter_py_files(source, paths):
        try:
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as error:
            findings.append(
                Finding(
                    path=_relative(path, source),
                    line=error.lineno or 1,
                    column=error.offset or 1,
                    code="syntax-error",
                    severity="error",
                    message=error.msg,
                )
            )
    return tuple(findings)


def _iter_py_files(source: Path, paths: tuple[str, ...]) -> Iterator[Path]:
    seen: set[Path] = set()
    for declared in paths:
        target = source / declared
        if target.is_file():
            candidates = [target] if target.suffix == ".py" else []
        elif target.is_dir():
            candidates = sorted(target.rglob("*.py"))
        else:
            raise EvaluationError(f"missing path: {declared}")
        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved not in seen:
                seen.add(resolved)
                yield candidate


def _copy(source: Path, destination: Path) -> None:
    try:
        shutil.copytree(source, destination, ignore=_IGNORE)
    except (OSError, shutil.Error) as error:
        raise EvaluationError(f"copy failed: {error}") from error


def _git(path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["git", "-C", str(path), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise EvaluationError(f"git failed: {error}") from error


def _git_checked(path: Path, *args: str) -> str:
    result = _git(path, *args)
    if result.returncode != 0:
        raise EvaluationError(f"git {' '.join(args)} failed: {result.stderr[:300]}")
    return result.stdout.strip()


def _git_optional(path: Path | None, *args: str) -> str:
    if path is None:
        return "unknown"
    try:
        result = _git(path, *args)
    except EvaluationError:
        return "unknown"
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def _run_timed(
    command: Sequence[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    timeout: float,
) -> CommandResult:
    started = time.perf_counter()
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise EvaluationError(f"timeout: {' '.join(command[:3])}") from error
    except OSError as error:
        raise EvaluationError(f"cannot run {' '.join(command[:3])}: {error}") from error
    return CommandResult(
        command=tuple(command),
        returncode=result.returncode,
        stdout=result.stdout,
        stderr=result.stderr,
        duration_ms=int((time.perf_counter() - started) * 1000),
    )


def _run_checked(
    command: Sequence[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    timeout: float,
) -> CommandResult:
    result = _run_timed(command, cwd=cwd, env=env, timeout=timeout)
    if result.returncode != 0:
        raise EvaluationError(f"command failed ({result.returncode}): {' '.join(command[:4])}")
    return result


def _tool_env(env: EnvInfo) -> dict[str, str]:
    result = os.environ.copy()
    bin_dir = env.root / ("Scripts" if sys.platform == "win32" else "bin")
    result["PATH"] = str(bin_dir) + os.pathsep + result.get("PATH", "")
    return result


def _download(entry: RepoEntry) -> bytes:
    if entry.url is None or entry.commit is None:
        raise EvaluationError(f"{entry.name}: incomplete git entry")
    url = entry.url.rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]
    request = urllib.request.Request(
        f"{url}/archive/{entry.commit}.tar.gz",
        headers={"User-Agent": "strictr-eval"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data = bytes(response.read())
    except OSError as error:
        raise EvaluationError(f"{entry.name}: download failed: {error}") from error
    if entry.archive_sha256 is not None:
        digest = hashlib.sha256(data).hexdigest()
        if digest != entry.archive_sha256:
            raise EvaluationError(f"{entry.name}: archive hash mismatch")
    return data


def _parse_version(text: str, pattern: str) -> str:
    match = re.search(pattern, text)
    if match is None:
        raise EvaluationError(f"cannot parse version from {text!r}")
    return match.group(1)


def _venv_python(venv: Path) -> Path:
    if sys.platform == "win32":
        return venv / "Scripts/python.exe"
    return venv / "bin/python"


def _venv_ruff(venv: Path) -> Path:
    if sys.platform == "win32":
        return venv / "Scripts/ruff.exe"
    return venv / "bin/ruff"


def _env_key(entry: RepoEntry, source: Path) -> str:
    material = "|".join(
        [
            entry.name,
            sys.platform,
            str(source),
            entry.tools["ruff"],
            entry.tools["mypy"],
            entry.install,
            ",".join(entry.groups),
            entry.requirements or "",
        ]
    )
    digest = hashlib.sha256(material.encode()).hexdigest()[:12]
    return f"{entry.name}-{digest}"


def _group_args(groups: tuple[str, ...]) -> list[str]:
    args: list[str] = []
    for group in groups:
        args.extend(["--group", group])
    return args


def _total_ms(commands: Sequence[CommandResult]) -> int:
    return sum(item.duration_ms for item in commands)


def _repo_commit() -> str:
    return _git_optional(REPO_ROOT, "rev-parse", "--short", "HEAD")


def _positive_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError("runs must be an integer") from error
    if value < 1:
        raise argparse.ArgumentTypeError("runs must be at least 1")
    return value


def _unique(items: Sequence[str]) -> list[str]:
    return list(dict.fromkeys(items))


if __name__ == "__main__":
    raise SystemExit(main())
