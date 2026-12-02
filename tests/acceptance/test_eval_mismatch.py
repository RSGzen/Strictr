from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("005")

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"


def run_eval(manifest: Path, out_dir: Path) -> subprocess.CompletedProcess[str]:
    """Run the harness CLI against *manifest* with one repetition."""
    return subprocess.run(
        [
            sys.executable,
            "scripts/evaluate.py",
            "--corpus",
            str(manifest),
            "--out",
            str(out_dir),
            "--runs",
            "1",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def write_manifest(path: Path, entries: list[dict[str, str]]) -> Path:
    """Write a corpus manifest and return its path."""
    path.write_text(json.dumps(entries), encoding="utf-8")
    return path


@pytest.mark.ac("AC-1")
def test_eval_empty_corpus_exits_two(tmp_path: Path) -> None:
    manifest = write_manifest(tmp_path / "corpus.json", [])
    out_dir = tmp_path / "out"

    completed = run_eval(manifest, out_dir)

    assert completed.returncode == 2
    assert "at least one fixture" in completed.stderr
    assert not (out_dir / "report.json").exists()


@pytest.mark.ac("AC-1")
def test_eval_stale_corpus_exits_two(tmp_path: Path) -> None:
    manifest = write_manifest(
        tmp_path / "corpus.json",
        [
            {
                "name": "clean",
                "path": str(FIXTURES / "clean"),
                "expected": "tier1-types",
                "compare": "mypy",
            }
        ],
    )
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "report.json").write_text("{}", encoding="utf-8")
    (out_dir / "report.md").write_text("stale", encoding="utf-8")

    completed = run_eval(manifest, out_dir)

    assert completed.returncode == 2
    assert "stale corpus" in completed.stderr
    assert not (out_dir / "report.json").exists()
    assert not (out_dir / "report.md").exists()


@pytest.mark.ac("AC-2")
@pytest.mark.ac("AC-4")
@pytest.mark.ac("AC-6")
def test_eval_parity_mismatch_exits_one(tmp_path: Path) -> None:
    fixture = tmp_path / "cap-fixture"
    fixture.mkdir()
    (fixture / "pyproject.toml").write_text(
        '[project]\nname = "cap-fixture"\nversion = "0.0.0"\n\n'
        '[tool.ruff.lint]\nselect = ["E", "F"]\n',
        encoding="utf-8",
    )
    for index in range(21):
        (fixture / f"app_{index:02d}.py").write_text("import os\n", encoding="utf-8")
    manifest = write_manifest(
        tmp_path / "corpus.json",
        [
            {
                "name": "cap-fixture",
                "path": str(fixture),
                "expected": "tier1-ruff",
                "compare": "ruff",
            }
        ],
    )
    out_dir = tmp_path / "out"

    completed = run_eval(manifest, out_dir)

    assert completed.returncode == 1, completed.stderr
    assert (out_dir / "report.json").is_file()
    result = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert result["summary"]["ok"] is False
    assert result["summary"]["parity_differences"] >= 1
    item = result["corpus"][0]
    assert item["mismatches"]
    assert item["parity"]["missing"]
    report = (out_dir / "report.md").read_text(encoding="utf-8")
    assert "Parity" in report
    assert "missing parity" in report
    assert str(tmp_path) not in report
