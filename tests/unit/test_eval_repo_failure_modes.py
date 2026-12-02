from __future__ import annotations

import importlib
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
    assert (source / "src/demo/_eval_fault.py").read_text(encoding="utf-8") == (
        "import os\n"
    )


@pytest.mark.ac("AC-8")
def test_main_returns_two_on_manifest_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = tmp_path / "bad.json"
    manifest.write_text("{not json", encoding="utf-8")
    code = repos.main(
        ["--corpus", str(manifest), "--out", str(tmp_path / "out"), "--runs", "1"]
    )
    assert code == 2
    assert capsys.readouterr().err


@pytest.mark.ac("AC-8")
def test_main_returns_two_on_empty_corpus(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(repos, "load_repo_manifest", lambda path: ())
    code = repos.main(
        ["--corpus", str(tmp_path / "empty.json"), "--out", str(tmp_path / "out")]
    )
    assert code == 2


@pytest.mark.ac("AC-8")
def test_main_returns_one_on_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(repos, "load_repo_manifest", lambda path: (object(),))
    monkeypatch.setattr(repos, "evaluate", lambda entries, runs: _result(ok=False))
    monkeypatch.setattr(repos, "write_outputs", lambda result, out: None)
    code = repos.main(
        ["--corpus", str(tmp_path / "corpus.json"), "--out", str(tmp_path / "out")]
    )
    assert code == 1


@pytest.mark.ac("AC-8")
def test_main_returns_zero_when_ok(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(repos, "load_repo_manifest", lambda path: (object(),))
    monkeypatch.setattr(repos, "evaluate", lambda entries, runs: _result(ok=True))
    monkeypatch.setattr(repos, "write_outputs", lambda result, out: None)
    code = repos.main(
        ["--corpus", str(tmp_path / "corpus.json"), "--out", str(tmp_path / "out")]
    )
    assert code == 0
