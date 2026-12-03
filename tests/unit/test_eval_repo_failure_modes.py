from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
repos = importlib.import_module("scripts.evaluate_repos")

pytestmark = pytest.mark.spec("006")


def _entry(**overrides: object) -> object:
    values: dict[str, object] = {
        "name": "local",
        "kind": "local",
        "license": "MIT",
        "python": "3.12",
        "platforms": ("linux", "win32"),
        "paths": ("src",),
        "type_checker": "mypy",
        "tools": {"ruff": "0.17.5", "mypy": "2.4.1"},
        "tools_source": "uv.lock",
        "install": "none",
        "groups": (),
        "requirements": None,
        "seed": None,
        "path": None,
        "url": None,
        "commit": None,
    }
    values.update(overrides)
    return repos.RepoEntry(**values)


def _seed() -> object:
    return repos.Seed(
        path="src/demo/_eval_fault.py",
        content_file="seeds/ruff_f401.py",
        content="import os\n",
        expected_tier="tier1-ruff",
        compare="ruff",
        expected_total=1,
    )


def _result(ok: bool) -> dict[str, object]:
    return {
        "schema_version": "1",
        "spec": "006",
        "commit": "abc1234",
        "generated_at": "2026-12-02T00:00:00+00:00",
        "command": "python scripts/evaluate_repos.py --runs 1",
        "platform": "linux",
        "environment": {
            "python": "3.12.14",
            "platform": "linux",
            "machine": "x86_64",
            "cpu_count": 16,
        },
        "runs": 1,
        "entries": [],
        "summary": {
            "entries": 0,
            "false_passes": 0,
            "false_positives": 0,
            "parity_differences": 0,
            "truncation_differences": 0,
            "ok": ok,
        },
        "limitations": [],
    }


@pytest.mark.ac("AC-2")
def test_acquire_offline_cache_miss(tmp_path: Path) -> None:
    entry = _entry(
        kind="git",
        url="https://github.com/example/repo",
        commit="a" * 40,
    )
    with pytest.raises(repos.EvaluationError):
        repos.acquire(entry, tmp_path / "cache", offline=True)


@pytest.mark.ac("AC-3")
def test_prepare_env_rejects_platform_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    entry = _entry(path=source, platforms=("linux",))
    monkeypatch.setattr(sys, "platform", "darwin")
    with pytest.raises(repos.EvaluationError):
        repos.prepare_env(entry, source, tmp_path / "cache")


@pytest.mark.ac("AC-5")
def test_apply_seed_rejects_existing_file(tmp_path: Path) -> None:
    source = tmp_path / "source"
    fault = source / "src/demo/_eval_fault.py"
    fault.parent.mkdir(parents=True)
    fault.write_text("existing\n", encoding="utf-8")
    entry = _entry(path=source, seed=_seed())
    with pytest.raises(repos.EvaluationError):
        repos.apply_seed(entry, source)


@pytest.mark.ac("AC-5")
def test_apply_seed_writes_file(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "src/demo").mkdir(parents=True)
    entry = _entry(path=source, seed=_seed())
    repos.apply_seed(entry, source)
    assert (source / "src/demo/_eval_fault.py").read_text(encoding="utf-8") == ("import os\n")


@pytest.mark.ac("AC-8")
def test_main_returns_two_on_manifest_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = tmp_path / "bad.json"
    manifest.write_text("{not json", encoding="utf-8")
    code = repos.main(["--corpus", str(manifest), "--out", str(tmp_path / "out"), "--runs", "1"])
    assert code == 2
    assert capsys.readouterr().err


@pytest.mark.ac("AC-8")
def test_main_returns_two_on_empty_corpus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(repos, "load_repo_manifest", lambda path: ())
    code = repos.main(["--corpus", str(tmp_path / "empty.json"), "--out", str(tmp_path / "out")])
    assert code == 2


@pytest.mark.ac("AC-8")
def test_main_returns_one_on_mismatch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(repos, "load_repo_manifest", lambda path: (object(),))
    monkeypatch.setattr(repos, "evaluate", lambda entries, runs: _result(ok=False))
    monkeypatch.setattr(repos, "write_outputs", lambda result, out: None)
    code = repos.main(["--corpus", str(tmp_path / "corpus.json"), "--out", str(tmp_path / "out")])
    assert code == 1


@pytest.mark.ac("AC-8")
def test_main_returns_zero_when_ok(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(repos, "load_repo_manifest", lambda path: (object(),))
    monkeypatch.setattr(repos, "evaluate", lambda entries, runs: _result(ok=True))
    monkeypatch.setattr(repos, "write_outputs", lambda result, out: None)
    code = repos.main(["--corpus", str(tmp_path / "corpus.json"), "--out", str(tmp_path / "out")])
    assert code == 0


def _env_info() -> object:
    return repos.EnvInfo(
        python="python",
        ruff="ruff",
        mypy="2.4.1",
        strictr="0.0.0",
        root=Path(".").resolve(),
        ruff_version="0.17.5",
        python_version="3.12.0",
        probe_ms=7,
    )


def _tiers() -> dict[str, dict[str, object]]:
    return {
        "tier0": {"id": "tier0", "status": "pass", "diagnostics": [], "duration_ms": 1},
        "tier1-ruff": {
            "id": "tier1-ruff",
            "status": "pass",
            "diagnostics": [],
            "duration_ms": 2,
        },
        "tier1-types": {
            "id": "tier1-types",
            "status": "pass",
            "diagnostics": [],
            "duration_ms": 3,
        },
        "tier2-pytest": {
            "id": "tier2-pytest",
            "status": "skipped",
            "skipped_reason": "disabled_by_user",
            "diagnostics": [],
            "duration_ms": 0,
        },
    }


def _strictr(
    status: str = "pass",
    exit_code: int = 0,
    tiers: dict[str, dict[str, object]] | None = None,
) -> object:
    return repos.StrictrResult(status, exit_code, tiers or _tiers(), 10)


def _baseline_clean() -> object:
    return repos.BaselineResult(
        None,
        (),
        (
            repos.CommandResult(("ruff",), 0, "", "", 2),
            repos.CommandResult(("mypy",), 0, "", "", 3),
        ),
        5,
    )


def _baseline_failure(
    tier: str = "tier1-ruff",
    findings: tuple[object, ...] | None = None,
) -> object:
    return repos.BaselineResult(
        tier,
        findings if findings is not None else (_fault(),),
        (repos.CommandResult(("ruff",), 1, "", "", 2),),
        2,
    )


def _fault() -> object:
    return repos.Finding(
        path="src/demo/_eval_fault.py",
        line=1,
        column=1,
        code="F401",
        severity="error",
        message="unused",
    )


def _source(tmp_path: Path) -> Path:
    source = tmp_path / "source"
    (source / "src/demo").mkdir(parents=True)
    return source


def _patch_eval(
    monkeypatch: pytest.MonkeyPatch,
    source: Path,
    strictr: object,
    baseline: object,
) -> None:
    monkeypatch.setattr(repos, "acquire", lambda entry, cache, offline: source)
    monkeypatch.setattr(repos, "prepare_env", lambda entry, source, cache: _env_info())
    monkeypatch.setattr(repos, "_copy", lambda src, dest: None)
    monkeypatch.setattr(repos, "run_strictr", strictr)
    monkeypatch.setattr(repos, "run_baseline", baseline)


@pytest.mark.ac("AC-4")
def test_clean_baseline_findings_are_recorded_as_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _source(tmp_path)
    entry = _entry(path=source, seed=None)
    _patch_eval(
        monkeypatch,
        source,
        lambda entry, source, env: _strictr(),
        lambda entry, source, env: _baseline_failure(),
    )
    result = repos.evaluate((entry,), 1)
    assert result["summary"]["errors"] == 1
    assert result["summary"]["ok"] is False
    assert result["entries"][0]["errors"]


@pytest.mark.ac("AC-4")
def test_clean_false_positive_is_counted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = _source(tmp_path)
    entry = _entry(path=source, seed=None)
    _patch_eval(
        monkeypatch,
        source,
        lambda entry, source, env: _strictr(status="fail", exit_code=1),
        lambda entry, source, env: _baseline_clean(),
    )
    result = repos.evaluate((entry,), 1)
    assert result["summary"]["false_positives"] == 1
    assert result["summary"]["errors"] == 0
    assert result["summary"]["ok"] is False


@pytest.mark.ac("AC-5")
def test_seeded_false_pass_is_counted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = _source(tmp_path)
    entry = _entry(path=source, seed=_seed())

    def baseline(entry: object, source: Path, env: object) -> object:
        if (source / "src/demo/_eval_fault.py").exists():
            return _baseline_failure()
        return _baseline_clean()

    _patch_eval(
        monkeypatch,
        source,
        lambda entry, source, env: _strictr(),
        baseline,
    )
    result = repos.evaluate((entry,), 1)
    assert result["summary"]["false_passes"] == 1
    assert result["summary"]["errors"] == 0
    assert result["summary"]["ok"] is False


@pytest.mark.ac("AC-5")
def test_seed_wrong_tier_is_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = _source(tmp_path)
    entry = _entry(path=source, seed=_seed())

    def baseline(entry: object, source: Path, env: object) -> object:
        if (source / "src/demo/_eval_fault.py").exists():
            return _baseline_failure(tier="tier1-types")
        return _baseline_clean()

    _patch_eval(
        monkeypatch,
        source,
        lambda entry, source, env: _strictr(),
        baseline,
    )
    result = repos.evaluate((entry,), 1)
    assert result["summary"]["errors"] == 1
    assert result["summary"]["ok"] is False


@pytest.mark.ac("AC-6")
def test_seed_count_mismatch_is_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = _source(tmp_path)
    entry = _entry(path=source, seed=_seed())

    def baseline(entry: object, source: Path, env: object) -> object:
        if (source / "src/demo/_eval_fault.py").exists():
            return _baseline_failure(findings=())
        return _baseline_clean()

    _patch_eval(
        monkeypatch,
        source,
        lambda entry, source, env: _strictr(),
        baseline,
    )
    result = repos.evaluate((entry,), 1)
    assert result["summary"]["errors"] == 1
    assert result["summary"]["ok"] is False


@pytest.mark.ac("AC-7")
def test_timeout_is_recorded_as_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = _source(tmp_path)
    entry = _entry(path=source, seed=None)

    def timeout(entry: object, source: Path, env: object) -> object:
        raise repos.EvaluationError("timeout")

    _patch_eval(
        monkeypatch,
        source,
        timeout,
        lambda entry, source, env: _baseline_clean(),
    )
    result = repos.evaluate((entry,), 1)
    assert result["summary"]["errors"] == 1
    assert result["summary"]["ok"] is False
    assert "timeout" in result["entries"][0]["errors"][0]


@pytest.mark.ac("AC-7")
def test_evaluate_records_tier_and_probe_latency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _source(tmp_path)
    entry = _entry(path=source, seed=None)
    _patch_eval(
        monkeypatch,
        source,
        lambda entry, source, env: _strictr(),
        lambda entry, source, env: _baseline_clean(),
    )
    result = repos.evaluate((entry,), 1)
    latency = result["entries"][0]["latency_ms"]
    assert latency["strictr_tiers"]["tier1-ruff"]["p50"] == 2
    assert latency["baseline_tiers"]["tier1-ruff"]["p50"] == 2
    assert latency["strictr_n"] == 1
    assert latency["baseline_n"] == 1
    assert latency["probe_ms"] == 7


@pytest.mark.ac("AC-8")
def test_main_returns_two_when_evaluation_has_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = _result(ok=False)
    result["summary"]["errors"] = 1
    monkeypatch.setattr(repos, "load_repo_manifest", lambda path: (object(),))
    monkeypatch.setattr(repos, "evaluate", lambda entries, runs: result)
    monkeypatch.setattr(repos, "write_outputs", lambda result, out: None)
    code = repos.main(["--corpus", str(tmp_path / "corpus.json"), "--out", str(tmp_path / "out")])
    assert code == 2


@pytest.mark.ac("AC-3")
def test_acquire_rejects_dirty_local_worktree(tmp_path: Path) -> None:
    source = _source(tmp_path)
    subprocess.run(
        ["git", "init"],
        cwd=source,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    (source / "dirty.txt").write_text("dirty\n", encoding="utf-8")
    entry = _entry(path=source)
    with pytest.raises(repos.EvaluationError):
        repos.acquire(entry, tmp_path / "cache", offline=True)


@pytest.mark.ac("AC-3")
def test_offline_prepare_env_requires_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _source(tmp_path)
    entry = _entry(path=source)
    monkeypatch.setattr(repos, "_OFFLINE", True)
    with pytest.raises(repos.EvaluationError):
        repos.prepare_env(entry, source, tmp_path / "cache")


@pytest.mark.ac("AC-3")
def test_prepare_env_rejects_tool_version_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _source(tmp_path)
    entry = _entry(path=source)
    key = repos._env_key(entry, source)
    venv = tmp_path / "cache/venvs" / key
    python = repos._venv_python(venv)
    ruff = repos._venv_ruff(venv)
    python.parent.mkdir(parents=True)
    python.write_text("", encoding="utf-8")
    ruff.write_text("", encoding="utf-8")
    monkeypatch.setattr(repos, "_OFFLINE", True)

    def fake_run(
        command: tuple[str, ...], *, cwd: Path, env: object = None, timeout: float
    ) -> object:
        text = "Python 3.12.0"
        joined = " ".join(str(part) for part in command)
        if "strictr" in joined:
            text = "strictr 0.0.0"
        elif "mypy" in joined:
            text = "mypy 9.9.9"
        elif "ruff" in joined:
            text = "ruff 9.9.9"
        return repos.CommandResult(tuple(command), 0, text, "", 1)

    monkeypatch.setattr(repos, "_run_checked", fake_run)
    with pytest.raises(repos.EvaluationError):
        repos.prepare_env(entry, source, tmp_path / "cache")


@pytest.mark.ac("AC-6")
def test_compare_truncation_detects_sorted_first_20_mismatch() -> None:
    expected = [_fault_at(line) for line in range(25, 0, -1)]
    actual = [_fault_at(line) for line in range(6, 26)]
    result = repos.compare_truncation(
        expected, actual, {"truncated": True, "total_diagnostics": 25}
    )
    assert result["mismatches"]


@pytest.mark.ac("AC-6")
def test_seeded_truncation_uses_sorted_first_20(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _source(tmp_path)
    seed = repos.Seed(
        path="src/demo/_eval_fault.py",
        content_file="seeds/ruff_f401_25.py",
        content="import os\n",
        expected_tier="tier1-ruff",
        compare="ruff",
        expected_total=25,
    )
    entry = _entry(path=source, seed=seed)
    findings = tuple(_fault_at(line) for line in range(25, 0, -1))
    diagnostics = [
        {
            "path": item.path,
            "line": item.line,
            "column": item.column,
            "code": item.code,
            "severity": item.severity,
            "message": item.message,
        }
        for item in sorted(findings, key=lambda item: item.line)[:20]
    ]

    def baseline(entry: object, source: Path, env: object) -> object:
        return repos.BaselineResult("tier1-ruff", findings, (), 1)

    def strictr(entry: object, source: Path, env: object) -> object:
        return repos.StrictrResult(
            "fail",
            1,
            {
                "tier1-ruff": {
                    "id": "tier1-ruff",
                    "status": "fail",
                    "diagnostics": diagnostics,
                    "meta": {"truncated": True, "total_diagnostics": 25},
                }
            },
            1,
        )

    _patch_eval(monkeypatch, source, strictr, baseline)
    seeded = repos._seeded_result(entry, source, _env_info())
    assert seeded["missing"] == []
    assert seeded["extra"] == []
    assert seeded["truncation"]["mismatches"] == []


@pytest.mark.ac("AC-3")
def test_copy_failure_is_evaluation_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("copy failed")

    monkeypatch.setattr(repos.shutil, "copytree", fail)
    with pytest.raises(repos.EvaluationError):
        repos._copy(tmp_path, tmp_path / "dest")


@pytest.mark.ac("AC-2")
def test_acquire_bad_archive_is_evaluation_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = _entry(
        kind="git",
        url="https://github.com/example/repo",
        commit="a" * 40,
    )
    monkeypatch.setattr(repos, "_download", lambda entry: b"not a tarball")
    with pytest.raises(repos.EvaluationError):
        repos.acquire(entry, tmp_path / "cache", offline=False)


def _fault_at(line: int) -> object:
    return repos.Finding(
        path="src/demo/f.py",
        line=line,
        column=1,
        code="F401",
        severity="error",
        message="unused",
    )
