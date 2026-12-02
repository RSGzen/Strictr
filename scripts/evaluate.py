"""Offline evaluation harness for Strictr.

The harness runs the public ``strictr check --json`` CLI and the raw tool chain
over a committed fixture corpus. It measures parity, false passes, and cold
wall-clock latency, then writes a machine-readable result and a Markdown report.
It is repository tooling and must not import product modules.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

type StaticKey = tuple[str, int, int, str, str]

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS = REPO_ROOT / "tests" / "fixtures" / "eval" / "corpus.json"
DEFAULT_OUT = REPO_ROOT / "build" / "eval" / "005"
SUBPROCESS_TIMEOUT = 300.0
TIER_ORDER = ("tier0", "tier1-ruff", "tier1-types", "tier2-pytest")
TIER_STATUSES = frozenset({"pass", "fail", "skipped", "error"})
OVERALL_STATUSES = frozenset({"pass", "fail", "partial", "error"})
EXPECTED_VALUES = frozenset({"pass", *TIER_ORDER})
COMPARE_VALUES = frozenset({"none", "ruff", "mypy", "pytest"})
EXPECTED_COMPARE = {
    "tier1-ruff": "ruff",
    "tier1-types": "mypy",
    "tier2-pytest": "pytest",
}
EXIT_CODES = {"pass": 0, "fail": 1, "partial": 2, "error": 2}
VERSION_RE = re.compile(r"\d+(?:\.\d+)+")
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LIMITATIONS = [
    "Fixture corpus only; no real repositories.",
    "Covers syntax, lint, type, and test failures; no boundary/empty-input or security faults.",
    "Tool crash, timeout, and missing-tool behavior are covered by the product test "
    "suite, not this corpus.",
    "No mutation corpus, agent loop, or token counting.",
    "Strictr caps diagnostics at 20; this corpus stays below the cap.",
    "Diagnostic message text is not compared, only finding identity and severity.",
    "Wall-clock timing only; no external timer, tier-level breakdown, or confidence intervals.",
    "One machine and OS per report.",
    "A setup error aborts before a report is written.",
]


class EvaluationError(RuntimeError):
    """Raised when the evaluation cannot produce trustworthy evidence."""


@dataclass(frozen=True, slots=True)
class CorpusEntry:
    """One fixture and its expected outcome."""

    name: str
    path: Path
    expected: str
    compare: str


@dataclass(frozen=True, slots=True)
class CommandResult:
    """One captured subprocess result."""

    command: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str
    duration_ms: int


@dataclass(frozen=True, slots=True)
class StrictrResult:
    """The Strictr envelope fields the harness needs."""

    status: str
    exit_code: int
    files_checked: int
    tiers: dict[str, dict[str, Any]]
    duration_ms: int


@dataclass(frozen=True, slots=True)
class BaselineResult:
    """The raw tool-chain outcome and normalized evidence."""

    failing_tier: str | None
    commands: tuple[CommandResult, ...]
    static_keys: tuple[StaticKey, ...]
    failing_tests: frozenset[str]
    duration_ms: int


def load_corpus(path: Path) -> tuple[CorpusEntry, ...]:
    """Load and validate the corpus manifest."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise EvaluationError(f"cannot read the corpus manifest: {error}") from error
    except UnicodeDecodeError as error:
        raise EvaluationError(f"invalid corpus manifest encoding: {error}") from error
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise EvaluationError(f"invalid corpus manifest: {error}") from error

    if not isinstance(payload, list):
        raise EvaluationError("corpus manifest must be a JSON array")
    if not payload:
        raise EvaluationError("corpus manifest must contain at least one fixture")

    entries: list[CorpusEntry] = []
    seen: set[str] = set()
    for raw in payload:
        if not isinstance(raw, dict):
            raise EvaluationError("corpus entry must be an object")

        name = raw.get("name")
        raw_path = raw.get("path")
        expected = raw.get("expected")
        compare = raw.get("compare")

        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            raise EvaluationError(f"corpus entry name must be a slug: {name!r}")
        if name in seen:
            raise EvaluationError(f"duplicate corpus name: {name}")
        if not isinstance(raw_path, str) or not raw_path:
            raise EvaluationError(f"corpus entry {name} has an empty or missing path")
        if not isinstance(expected, str) or expected not in EXPECTED_VALUES:
            raise EvaluationError(f"corpus entry {name} has an invalid expected value")
        if not isinstance(compare, str) or compare not in COMPARE_VALUES:
            raise EvaluationError(f"corpus entry {name} has an invalid compare value")
        if EXPECTED_COMPARE.get(expected, "none") != compare:
            raise EvaluationError(f"corpus entry {name} has a mismatched expected/compare pair")

        fixture = Path(raw_path)
        if not fixture.is_absolute():
            fixture = REPO_ROOT / fixture
        fixture = fixture.resolve()
        if not fixture.is_dir():
            raise EvaluationError(f"corpus entry {name} does not point to a directory")

        seen.add(name)
        entries.append(CorpusEntry(name=name, path=fixture, expected=expected, compare=compare))

    return tuple(entries)


def preflight() -> dict[str, str]:
    """Verify the required tools and return their versions."""
    ruff = shutil.which("ruff")
    if ruff is None:
        raise EvaluationError("ruff is not available on PATH")

    commands = {
        "strictr": (sys.executable, "-m", "strictr", "--version"),
        "ruff": (ruff, "--version"),
        "mypy": (sys.executable, "-m", "mypy", "--version"),
        "pytest": (sys.executable, "-m", "pytest", "--version"),
    }
    versions: dict[str, str] = {}
    for name, command in commands.items():
        result = _run(command, cwd=REPO_ROOT)
        if result.returncode != 0:
            raise EvaluationError(f"{name} is not available")
        versions[name] = _parse_version(result.stdout)
    return versions


def copy_fixture(source: Path, destination: Path) -> None:
    """Copy a fixture to a fresh directory, omitting project caches."""
    try:
        shutil.copytree(
            source,
            destination,
            ignore=shutil.ignore_patterns(
                "__pycache__",
                ".pytest_cache",
                ".mypy_cache",
                ".ruff_cache",
            ),
        )
    except OSError as error:
        raise EvaluationError(f"cannot copy fixture {source.name}: {error}") from error


def parse_strictr_output(stdout: str, exit_code: int) -> StrictrResult:
    """Parse and validate one Strictr JSON envelope."""
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as error:
        raise EvaluationError(f"invalid Strictr JSON: {error}") from error
    if not isinstance(payload, dict):
        raise EvaluationError("invalid Strictr output: expected an object")

    status = payload.get("status")
    scope = payload.get("scope")
    tiers = payload.get("tiers")
    if not isinstance(status, str) or status not in OVERALL_STATUSES:
        raise EvaluationError("invalid Strictr output: status is missing or unknown")
    if not isinstance(scope, dict):
        raise EvaluationError("invalid Strictr output: scope is missing")
    files_checked = scope.get("files_checked")
    if isinstance(files_checked, bool) or not isinstance(files_checked, int) or files_checked < 0:
        raise EvaluationError("invalid Strictr output: files_checked is missing or invalid")
    if not isinstance(tiers, list):
        raise EvaluationError("invalid Strictr output: tiers is missing")

    tier_map: dict[str, dict[str, Any]] = {}
    for tier in tiers:
        if not isinstance(tier, dict):
            raise EvaluationError("invalid Strictr output: tier is not an object")
        tier_id = tier.get("id")
        tier_status = tier.get("status")
        if not isinstance(tier_id, str) or not tier_id:
            raise EvaluationError("invalid Strictr output: tier has no id")
        if not isinstance(tier_status, str) or tier_status not in TIER_STATUSES:
            raise EvaluationError(f"invalid Strictr output: tier {tier_id} has an invalid status")
        tier_map[tier_id] = tier

    missing_tiers = [tier_id for tier_id in TIER_ORDER if tier_id not in tier_map]
    if missing_tiers:
        raise EvaluationError(f"invalid Strictr output: missing tiers {missing_tiers}")

    duration_ms = 0
    timings = payload.get("timings")
    if isinstance(timings, dict):
        total_ms = timings.get("total_ms")
        if isinstance(total_ms, int) and not isinstance(total_ms, bool) and total_ms >= 0:
            duration_ms = total_ms

    return StrictrResult(
        status=status,
        exit_code=exit_code,
        files_checked=files_checked,
        tiers=tier_map,
        duration_ms=duration_ms,
    )


def run_strictr(project: Path) -> StrictrResult:
    """Run the public Strictr CLI from *project* and parse the envelope."""
    command = (sys.executable, "-m", "strictr", "check", "--json")
    result = _run(command, cwd=project)
    parsed = parse_strictr_output(result.stdout, result.returncode)
    return replace(parsed, duration_ms=result.duration_ms)


def run_baseline(entry: CorpusEntry, project: Path, junit_path: Path) -> BaselineResult:
    """Run the fail-fast raw tool chain for *entry*."""
    started = time.perf_counter()
    commands: list[CommandResult] = []
    static_keys: tuple[StaticKey, ...] = ()
    failing_tests: frozenset[str] = frozenset()

    if not _syntax_ok(project):
        if entry.expected != "tier0":
            raise EvaluationError(
                f"stale corpus: {entry.name} fails at tier0, expected {entry.expected}"
            )
        return BaselineResult(
            failing_tier="tier0",
            commands=(),
            static_keys=(),
            failing_tests=frozenset(),
            duration_ms=_elapsed_ms(started),
        )
    if entry.expected == "tier0":
        raise EvaluationError(f"stale corpus: {entry.name} tier0 did not fail")

    ruff = shutil.which("ruff")
    if ruff is None:
        raise EvaluationError("ruff is not available on PATH")
    ruff_result = _run(
        (ruff, "check", "--output-format=json", "--no-fix", "--", "."),
        cwd=project,
    )
    commands.append(ruff_result)
    if ruff_result.returncode == 1:
        if entry.compare == "ruff":
            static_keys = normalize_ruff(ruff_result.stdout, project)
        if entry.expected != "tier1-ruff":
            raise EvaluationError(
                f"stale corpus: {entry.name} fails at tier1-ruff, expected {entry.expected}"
            )
        return BaselineResult(
            failing_tier="tier1-ruff",
            commands=tuple(commands),
            static_keys=static_keys,
            failing_tests=frozenset(),
            duration_ms=_elapsed_ms(started),
        )
    if ruff_result.returncode != 0:
        raise EvaluationError(
            f"ruff failed for {entry.name} with exit code {ruff_result.returncode}"
        )
    if entry.expected == "tier1-ruff":
        raise EvaluationError(f"stale corpus: {entry.name} tier1-ruff did not fail")

    mypy_result = _run(
        (sys.executable, "-m", "mypy", "--output=json", "--", "."),
        cwd=project,
    )
    commands.append(mypy_result)
    if mypy_result.returncode == 1:
        if entry.compare == "mypy":
            static_keys = normalize_mypy(mypy_result.stdout, project)
        if entry.expected != "tier1-types":
            raise EvaluationError(
                f"stale corpus: {entry.name} fails at tier1-types, expected {entry.expected}"
            )
        return BaselineResult(
            failing_tier="tier1-types",
            commands=tuple(commands),
            static_keys=static_keys,
            failing_tests=frozenset(),
            duration_ms=_elapsed_ms(started),
        )
    if mypy_result.returncode != 0:
        raise EvaluationError(
            f"mypy failed for {entry.name} with exit code {mypy_result.returncode}"
        )
    if entry.expected == "tier1-types":
        raise EvaluationError(f"stale corpus: {entry.name} tier1-types did not fail")

    pytest_result = _run(
        (
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-o",
            "junit_family=xunit1",
            f"--junitxml={junit_path}",
        ),
        cwd=project,
    )
    commands.append(pytest_result)
    if pytest_result.returncode == 1:
        if entry.compare == "pytest":
            failing_tests = normalize_pytest_junit(junit_path, project)
        if entry.expected != "tier2-pytest":
            raise EvaluationError(
                f"stale corpus: {entry.name} fails at tier2-pytest, expected {entry.expected}"
            )
        return BaselineResult(
            failing_tier="tier2-pytest",
            commands=tuple(commands),
            static_keys=static_keys,
            failing_tests=failing_tests,
            duration_ms=_elapsed_ms(started),
        )
    if pytest_result.returncode not in (0, 5):
        raise EvaluationError(
            f"pytest failed for {entry.name} with exit code {pytest_result.returncode}"
        )
    if entry.expected == "tier2-pytest":
        raise EvaluationError(f"stale corpus: {entry.name} tier2-pytest did not fail")

    return BaselineResult(
        failing_tier=None,
        commands=tuple(commands),
        static_keys=static_keys,
        failing_tests=failing_tests,
        duration_ms=_elapsed_ms(started),
    )


def normalize_strictr_static(result: StrictrResult, tier: str) -> tuple[StaticKey, ...]:
    """Return Strictr's static keys for *tier*."""
    tier_result = result.tiers.get(tier)
    if tier_result is None:
        raise EvaluationError(f"Strictr output has no {tier} tier")
    diagnostics = tier_result.get("diagnostics")
    if not isinstance(diagnostics, list):
        raise EvaluationError(f"Strictr {tier} diagnostics are missing")

    keys: list[StaticKey] = []
    for item in diagnostics:
        if not isinstance(item, dict):
            raise EvaluationError(f"Strictr {tier} diagnostic is not an object")
        try:
            path = item["path"]
            line = item["line"]
            column = item["column"]
            code = item["code"]
            severity = item["severity"]
        except KeyError as error:
            raise EvaluationError(
                f"Strictr {tier} diagnostic is missing {error.args[0]}"
            ) from error
        if not isinstance(path, str) or not isinstance(code, str) or not isinstance(severity, str):
            raise EvaluationError(f"Strictr {tier} diagnostic has an invalid string field")
        try:
            line = _position(item["line"])
            column = _position(item["column"])
        except EvaluationError as error:
            raise EvaluationError(f"Strictr {tier} diagnostic has an invalid position") from error
        keys.append((path, line, column, code, severity))
    return tuple(sorted(keys))


def normalize_ruff(stdout: str, root: Path) -> tuple[StaticKey, ...]:
    """Normalize raw ruff JSON to static keys."""
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as error:
        raise EvaluationError(f"invalid ruff JSON: {error}") from error
    if not isinstance(payload, list):
        raise EvaluationError("invalid ruff JSON: expected an array")

    keys: list[StaticKey] = []
    for item in payload:
        if not isinstance(item, dict):
            raise EvaluationError("invalid ruff JSON: finding is not an object")
        filename = item.get("filename")
        location = item.get("location")
        if not isinstance(filename, str) or not filename:
            raise EvaluationError("invalid ruff JSON: finding has no filename")
        if not isinstance(location, dict):
            raise EvaluationError("invalid ruff JSON: finding has no location")
        try:
            line = _position(location.get("row"))
            column = _position(location.get("column"))
        except EvaluationError as error:
            raise EvaluationError("invalid ruff JSON: finding has an invalid position") from error
        code = item.get("code")
        if not isinstance(code, str) or not code:
            code = "ruff-error"
        severity = item.get("severity", "error")
        if not isinstance(severity, str) or not severity:
            severity = "error"
        keys.append((_relative_posix(Path(filename), root), line, column, code, severity))
    return tuple(sorted(keys))


def normalize_mypy(stdout: str, root: Path) -> tuple[StaticKey, ...]:
    """Normalize raw mypy JSON Lines to static keys."""
    keys: list[StaticKey] = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as error:
            raise EvaluationError(f"invalid mypy JSON: {error}") from error
        if not isinstance(item, dict):
            raise EvaluationError("invalid mypy JSON: finding is not an object")
        filename = item.get("file")
        if not isinstance(filename, str) or not filename:
            raise EvaluationError("invalid mypy JSON: finding has no file")
        try:
            line_number = _position(item.get("line"))
            column = _position(item.get("column"))
        except EvaluationError as error:
            raise EvaluationError("invalid mypy JSON: finding has an invalid position") from error
        code = item.get("code")
        if not isinstance(code, str) or not code:
            code = "mypy-error"
        severity = item.get("severity", "error")
        if not isinstance(severity, str) or not severity:
            severity = "error"
        keys.append((_relative_posix(Path(filename), root), line_number, column, code, severity))
    return tuple(sorted(keys))


def normalize_pytest_junit(xml_path: Path, root: Path) -> frozenset[str]:
    """Return failing test node IDs from a JUnit XML file."""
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

            path = _relative_posix(Path(file_value), root)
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
    return frozenset(tests)


def diff_keys(expected: Iterable[StaticKey], actual: Iterable[StaticKey]) -> dict[str, list[str]]:
    """Return missing, extra, and severity-different static keys."""
    expected_by_identity: dict[tuple[str, int, int, str], str] = {}
    actual_by_identity: dict[tuple[str, int, int, str], str] = {}
    for path, line, column, code, severity in expected:
        expected_by_identity[(path, line, column, code)] = severity
    for path, line, column, code, severity in actual:
        actual_by_identity[(path, line, column, code)] = severity

    missing = [
        _format_static_key(*identity, expected_by_identity[identity])
        for identity in sorted(set(expected_by_identity) - set(actual_by_identity))
    ]
    extra = [
        _format_static_key(*identity, actual_by_identity[identity])
        for identity in sorted(set(actual_by_identity) - set(expected_by_identity))
    ]
    severity_changes = [
        f"{_format_static_key(*identity, expected_by_identity[identity])}"
        f" -> {actual_by_identity[identity]}"
        for identity in sorted(set(expected_by_identity) & set(actual_by_identity))
        if expected_by_identity[identity] != actual_by_identity[identity]
    ]
    return {"missing": missing, "extra": extra, "severity": severity_changes}


def _add_unique(message: str, seen: set[str], messages: list[str]) -> None:
    if message not in seen:
        seen.add(message)
        messages.append(message)


def _pytest_parity(
    entry: CorpusEntry, strictr: StrictrResult, baseline: BaselineResult
) -> dict[str, list[str]]:
    if entry.compare != "pytest":
        return {"missing": [], "extra": []}
    pytest_tier = strictr.tiers.get("tier2-pytest", {})
    diagnostics = pytest_tier.get("diagnostics", [])
    actual: set[str] = set()
    if isinstance(diagnostics, list):
        for diagnostic in diagnostics:
            if isinstance(diagnostic, dict) and isinstance(diagnostic.get("test"), str):
                actual.add(diagnostic["test"])
    expected = set(baseline.failing_tests)
    return {"missing": sorted(expected - actual), "extra": sorted(actual - expected)}


def _is_false_pass(entry: CorpusEntry, result: StrictrResult) -> bool:
    return entry.expected != "pass" and (result.status == "pass" or result.exit_code == 0)


def _is_false_positive(entry: CorpusEntry, result: StrictrResult) -> bool:
    return entry.expected == "pass" and result.status == "fail"


def classify(
    entry: CorpusEntry, strictr: StrictrResult, baseline: BaselineResult
) -> tuple[str, ...]:
    """Return human-readable mismatches for one fixture."""
    problems: list[str] = []
    expected_exit = EXIT_CODES.get(strictr.status)
    if expected_exit is None:
        problems.append(f"unknown Strictr status: {strictr.status}")
    elif strictr.exit_code != expected_exit:
        problems.append(f"exit code {strictr.exit_code} does not match status {strictr.status}")

    if entry.expected == "pass":
        if strictr.status == "fail":
            problems.append("false positive: expected pass, got fail")
        elif strictr.status != "pass":
            problems.append(f"expected pass, got {strictr.status}")
        elif _has_diagnostics(strictr):
            problems.append("diagnostics on a passing fixture")
        if baseline.failing_tier is not None:
            problems.append(
                f"baseline reported a failing tier for a passing fixture: {baseline.failing_tier}"
            )
    else:
        expected_tier = entry.expected
        if strictr.status == "pass":
            problems.append(f"false pass: expected {expected_tier} to fail, got pass")
        elif strictr.status != "fail":
            problems.append(f"expected fail at {expected_tier}, got {strictr.status}")

        if expected_tier in TIER_ORDER:
            expected_index = TIER_ORDER.index(expected_tier)
            for index, tier_id in enumerate(TIER_ORDER):
                tier = strictr.tiers.get(tier_id, {})
                tier_status = tier.get("status")
                if index < expected_index:
                    if tier_status != "pass":
                        problems.append(
                            f"tier {tier_id} must pass before {expected_tier}; got {tier_status}"
                        )
                elif index == expected_index:
                    if tier_status != "fail":
                        problems.append(f"expected {expected_tier} to fail; got {tier_status}")
                elif (
                    tier_status != "skipped" or tier.get("skipped_reason") != "earlier_tier_failed"
                ):
                    problems.append(
                        f"tier {tier_id} must be skipped with earlier_tier_failed; "
                        f"got {tier_status}"
                    )

        if baseline.failing_tier != expected_tier:
            problems.append(f"baseline expected {expected_tier}; got {baseline.failing_tier}")

        if entry.compare == "pytest":
            pytest_parity = _pytest_parity(entry, strictr, baseline)
            for test in pytest_parity["missing"]:
                problems.append(f"missing pytest test: {test}")
            for test in pytest_parity["extra"]:
                problems.append(f"extra pytest test: {test}")

    return tuple(problems)


def summarize_latencies(values: Sequence[int]) -> dict[str, int]:
    """Return min, p50, p95, and max for *values*."""
    if not values:
        raise EvaluationError("latency summary requires at least one value")
    ordered = sorted(values)
    count = len(ordered)

    def nearest_rank(percent: float) -> int:
        index = max(math.ceil(percent * count) - 1, 0)
        return ordered[min(index, count - 1)]

    return {
        "min": ordered[0],
        "p50": nearest_rank(0.50),
        "p95": nearest_rank(0.95),
        "max": ordered[-1],
    }


def render_report(result: dict[str, Any]) -> str:
    """Render the Markdown report from a result mapping."""
    lines: list[str] = [
        "# Evaluation 005: Parity and cold-latency baseline",
        "",
        f"- Date: {result.get('generated_at', 'unknown')}",
        f"- Commit: {result.get('commit', 'unknown')}",
        f"- Command: {result.get('command', 'unknown')}",
        f"- Runs: {result.get('runs', 'unknown')}",
        "",
        "## Environment",
        "",
    ]
    environment = result.get("environment", {})
    if isinstance(environment, dict):
        lines.extend(
            [
                f"- Python: {environment.get('python', 'unknown')}",
                f"- Platform: {environment.get('platform', 'unknown')}",
                f"- Machine: {environment.get('machine', 'unknown')}",
                f"- CPU count: {environment.get('cpu_count', 'unknown')}",
            ]
        )
        tools = environment.get("tools", {})
        if isinstance(tools, dict):
            for name, version in tools.items():
                lines.append(f"- {name}: {version}")
    lines.extend(
        [
            "",
            "## Corpus and outcomes",
            "",
            "| Fixture | Files | Expected | Strictr | Baseline | Result |",
            "|---|---:|---|---|---|---|",
        ]
    )
    corpus = result.get("corpus", [])
    corpus_items = corpus if isinstance(corpus, list) else []
    for item in corpus_items:
        if not isinstance(item, dict):
            continue
        mismatches = item.get("mismatches", [])
        outcome = "ok" if not mismatches else "mismatch"
        lines.append(
            f"| {item.get('name', 'unknown')} | {item.get('files_checked', '?')} | "
            f"{item.get('expected', '?')} | {item.get('strictr_status', '?')} | "
            f"{item.get('baseline_failing_tier') or 'pass'} | {outcome} |"
        )

    lines.extend(["", "## Parity (static)", ""])
    parity_lines: list[str] = []
    for item in corpus_items:
        if not isinstance(item, dict):
            continue
        parity = item.get("parity", {})
        if not isinstance(parity, dict):
            continue
        for kind in ("missing", "extra", "severity"):
            values = parity.get(kind, [])
            if isinstance(values, list):
                for value in values:
                    parity_lines.append(f"- {item.get('name', 'unknown')} {kind}: {value}")
    lines.extend(parity_lines if parity_lines else ["- No static parity differences recorded."])

    lines.extend(["", "## Pytest parity", ""])
    pytest_lines: list[str] = []
    for item in corpus_items:
        if not isinstance(item, dict):
            continue
        pytest_parity = item.get("pytest_parity", {})
        if not isinstance(pytest_parity, dict):
            continue
        for kind in ("missing", "extra"):
            values = pytest_parity.get(kind, [])
            if isinstance(values, list):
                for value in values:
                    pytest_lines.append(f"- {item.get('name', 'unknown')} {kind}: {value}")
    lines.extend(pytest_lines if pytest_lines else ["- No pytest parity differences recorded."])

    lines.extend(["", "## False passes, false positives, and mismatches", ""])
    summary = result.get("summary", {})
    if isinstance(summary, dict):
        lines.append(f"- False passes: {summary.get('false_passes', 0)}")
        lines.append(f"- False positives: {summary.get('false_positives', 0)}")
    mismatch_lines: list[str] = []
    for item in corpus_items:
        if not isinstance(item, dict):
            continue
        mismatches = item.get("mismatches", [])
        if isinstance(mismatches, list):
            for mismatch in mismatches:
                mismatch_lines.append(f"- {item.get('name', 'unknown')}: {mismatch}")
    lines.extend(
        mismatch_lines if mismatch_lines else ["- No false passes or false positives recorded."]
    )

    lines.extend(
        [
            "",
            "## Latency",
            "",
            "| Fixture | Configuration | min (ms) | p50 (ms) | p95 (ms) | max (ms) |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for item in corpus_items:
        if not isinstance(item, dict):
            continue
        latency = item.get("latency_ms", {})
        if not isinstance(latency, dict):
            continue
        for configuration in ("strictr", "baseline"):
            stats = latency.get(configuration, {})
            if isinstance(stats, dict):
                lines.append(
                    f"| {item.get('name', 'unknown')} | {configuration} | "
                    f"{stats.get('min', '?')} | {stats.get('p50', '?')} | "
                    f"{stats.get('p95', '?')} | {stats.get('max', '?')} |"
                )

    lines.extend(
        [
            "",
            "## Method",
            "",
            "- Each run uses a fresh project copy; project-local caches are cold.",
            "- The baseline chain uses the same fail-fast tier order and commands as Strictr.",
            "- Tool version probes are excluded from the baseline chain but included in "
            "Strictr's wall clock.",
            "- The report makes no warm-cache claim.",
            "",
            "## Limitations",
            "",
        ]
    )
    limitations = result.get("limitations", [])
    if isinstance(limitations, list) and limitations:
        for limitation in limitations:
            lines.append(f"- {limitation}")
    else:
        lines.append("- No limitations recorded.")

    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- The results are limited to this corpus, machine, OS, and tool set.",
            "- `docs/product/evaluation.md` targets are hypotheses, not release claims.",
            "- This report is evidence, not a release gate.",
        ]
    )
    return "\n".join(lines) + "\n"


def evaluate(corpus: tuple[CorpusEntry, ...], runs: int) -> dict[str, Any]:
    """Evaluate *corpus* and return the result mapping."""
    if runs < 1:
        raise EvaluationError("runs must be at least 1")
    versions = preflight()
    environment = {
        "python": platform.python_version(),
        "platform": sys.platform,
        "machine": platform.machine() or "unknown",
        "cpu_count": os.cpu_count() or 0,
        "tools": versions,
    }

    fixture_results: list[dict[str, Any]] = []
    false_passes = 0
    false_positives = 0
    mismatch_count = 0
    parity_count = 0

    for entry in corpus:
        strictr_durations: list[int] = []
        baseline_durations: list[int] = []
        first_strictr: StrictrResult | None = None
        first_baseline: BaselineResult | None = None
        first_status: str | None = None
        first_exit: int | None = None
        mismatches: list[str] = []
        seen_mismatches: set[str] = set()
        parity: dict[str, list[str]] = {"missing": [], "extra": [], "severity": []}
        pytest_parity: dict[str, list[str]] = {"missing": [], "extra": []}
        false_pass = False
        false_positive = False

        for index in range(runs):
            with tempfile.TemporaryDirectory(prefix="strictr-eval-") as directory:
                root = Path(directory)
                strictr_project = root / "strictr"
                baseline_project = root / "baseline"
                copy_fixture(entry.path, strictr_project)
                copy_fixture(entry.path, baseline_project)

                strictr = run_strictr(strictr_project)
                baseline = run_baseline(entry, baseline_project, root / "junit.xml")
                strictr_durations.append(strictr.duration_ms)
                baseline_durations.append(baseline.duration_ms)

                if index == 0:
                    first_strictr = strictr
                    first_baseline = baseline
                    first_status = strictr.status
                    first_exit = strictr.exit_code
                elif first_status is not None and (
                    strictr.status != first_status or strictr.exit_code != first_exit
                ):
                    _add_unique("nondeterministic Strictr status", seen_mismatches, mismatches)

                for problem in classify(entry, strictr, baseline):
                    _add_unique(problem, seen_mismatches, mismatches)

                if entry.compare in ("ruff", "mypy"):
                    tier_id = "tier1-ruff" if entry.compare == "ruff" else "tier1-types"
                    current_parity = diff_keys(
                        baseline.static_keys,
                        normalize_strictr_static(strictr, tier_id),
                    )
                    for kind in ("missing", "extra", "severity"):
                        for key in current_parity[kind]:
                            _add_unique(f"{kind} parity: {key}", seen_mismatches, mismatches)
                    if any(current_parity.values()) and not any(parity.values()):
                        parity = current_parity

                if entry.compare == "pytest":
                    current_pytest = _pytest_parity(entry, strictr, baseline)
                    if any(current_pytest.values()) and not any(pytest_parity.values()):
                        pytest_parity = current_pytest

                if _is_false_pass(entry, strictr):
                    false_pass = True
                if _is_false_positive(entry, strictr):
                    false_positive = True

        if first_strictr is None or first_baseline is None:
            raise EvaluationError(f"no runs completed for {entry.name}")

        if false_pass:
            false_passes += 1
        if false_positive:
            false_positives += 1
        if mismatches:
            mismatch_count += 1
        if any(parity.values()) or any(pytest_parity.values()):
            parity_count += 1

        fixture_results.append(
            {
                "name": entry.name,
                "files_checked": first_strictr.files_checked,
                "expected": entry.expected,
                "strictr_status": first_strictr.status,
                "strictr_exit": first_strictr.exit_code,
                "baseline_failing_tier": first_baseline.failing_tier,
                "mismatches": mismatches,
                "parity": parity,
                "pytest_parity": pytest_parity,
                "latency_ms": {
                    "strictr": summarize_latencies(strictr_durations),
                    "baseline": summarize_latencies(baseline_durations),
                },
            }
        )

    summary = {
        "fixtures": len(corpus),
        "false_passes": false_passes,
        "false_positives": false_positives,
        "mismatches": mismatch_count,
        "parity_differences": parity_count,
        "ok": mismatch_count == 0,
    }
    return {
        "schema_version": "1",
        "spec": "005",
        "commit": _git_commit(),
        "generated_at": datetime.now(UTC).isoformat(),
        "command": f"python scripts/evaluate.py --runs {runs}",
        "environment": environment,
        "runs": runs,
        "corpus": fixture_results,
        "summary": summary,
        "limitations": list(LIMITATIONS),
    }


def write_outputs(result: dict[str, Any], out_dir: Path) -> None:
    """Write report.json and report.md to *out_dir*."""
    json_tmp = out_dir / "report.json.tmp"
    markdown_tmp = out_dir / "report.md.tmp"
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        json_tmp.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        markdown_tmp.write_text(render_report(result), encoding="utf-8")
        json_tmp.replace(out_dir / "report.json")
        markdown_tmp.replace(out_dir / "report.md")
    except OSError as error:
        raise EvaluationError(f"cannot write the report to {out_dir}: {error}") from error
    finally:
        for temporary in (json_tmp, markdown_tmp):
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)


def _clear_outputs(out_dir: Path) -> None:
    for name in ("report.json", "report.md"):
        try:
            (out_dir / name).unlink(missing_ok=True)
        except OSError as error:
            raise EvaluationError(f"cannot clear the previous report: {error}") from error


def main(argv: Sequence[str] | None = None) -> int:
    """Run the harness CLI and return its exit code."""
    parser = argparse.ArgumentParser(description="Run the Strictr evaluation corpus.")
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--runs", type=int, default=20)
    args = parser.parse_args(argv)
    if args.runs < 1:
        parser.error("--runs must be at least 1")

    try:
        _clear_outputs(args.out)
        corpus = load_corpus(args.corpus)
        result = evaluate(corpus, args.runs)
        result["command"] = _format_command(args)
        write_outputs(result, args.out)
    except EvaluationError as error:
        print(f"evaluation: {error}", file=sys.stderr)
        return 2

    summary = result.get("summary", {})
    return 0 if isinstance(summary, dict) and summary.get("ok") else 1


def _run(
    command: tuple[str, ...],
    *,
    cwd: Path,
    timeout: float = SUBPROCESS_TIMEOUT,
) -> CommandResult:
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise EvaluationError(f"command timed out: {command[0]}") from error
    except OSError as error:
        raise EvaluationError(f"command failed to start: {command[0]}") from error
    return CommandResult(
        command=command,
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
        duration_ms=_elapsed_ms(started),
    )


def _syntax_ok(project: Path) -> bool:
    for path in sorted(project.rglob("*.py")):
        try:
            ast.parse(path.read_bytes(), filename=str(path))
        except SyntaxError:
            return False
        except OSError as error:
            raise EvaluationError(f"cannot read {path.name}: {error}") from error
    return True


def _relative_posix(path: Path, root: Path) -> str:
    candidate = path if path.is_absolute() else root / path
    try:
        return candidate.resolve().relative_to(root.resolve()).as_posix()
    except ValueError as error:
        raise EvaluationError(f"path is outside the project root: {path}") from error


def _position(value: object) -> int:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 1:
        return value
    raise EvaluationError("invalid diagnostic position")


def _format_static_key(path: str, line: int, column: int, code: str, severity: str) -> str:
    return f"{path}:{line}:{column} {code} {severity}"


def _has_diagnostics(result: StrictrResult) -> bool:
    return any(tier.get("diagnostics") for tier in result.tiers.values())


def _parse_version(text: str) -> str:
    match = VERSION_RE.search(text)
    return match.group(0) if match else "unknown"


def _git_commit() -> str:
    try:
        completed = subprocess.run(
            ("git", "rev-parse", "--short", "HEAD"),
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    if completed.returncode != 0:
        return "unknown"
    return completed.stdout.strip() or "unknown"


def _format_command(args: argparse.Namespace) -> str:
    parts = ["python", "scripts/evaluate.py", "--runs", str(args.runs)]
    if args.corpus != DEFAULT_CORPUS:
        parts.extend(["--corpus", "<custom>"])
    if args.out != DEFAULT_OUT:
        parts.extend(["--out", "<custom>"])
    return " ".join(parts)


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


if __name__ == "__main__":
    raise SystemExit(main())
