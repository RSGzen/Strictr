from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("005")

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
SOURCES = ("clean", "ruff-error", "test-failure")


def entry(name: str, expected: str, compare: str) -> dict[str, str]:
    """Build one absolute-path corpus entry for *name*."""
    return {
        "name": name,
        "path": str(FIXTURES / name),
        "expected": expected,
        "compare": compare,
    }


def snapshot(fixture: Path) -> list[Path]:
    """Return the fixture's repository-relative file list."""
    return sorted(path.relative_to(ROOT) for path in fixture.rglob("*") if path.is_file())


@pytest.mark.ac("AC-1")
@pytest.mark.ac("AC-3")
@pytest.mark.ac("AC-4")
@pytest.mark.ac("AC-6")
def test_eval_smoke_run(tmp_path: Path) -> None:
    corpus = [
        entry("clean", "pass", "none"),
        entry("ruff-error", "tier1-ruff", "ruff"),
        entry("test-failure", "tier2-pytest", "pytest"),
    ]
    manifest = tmp_path / "corpus.json"
    manifest.write_text(json.dumps(corpus), encoding="utf-8")
    out_dir = tmp_path / "out"
    before = {name: snapshot(FIXTURES / name) for name in SOURCES}

    completed = subprocess.run(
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

    assert completed.returncode == 0, completed.stderr

    report_json = out_dir / "report.json"
    report_md = out_dir / "report.md"
    assert report_json.is_file()
    assert report_md.is_file()

    result = json.loads(report_json.read_text(encoding="utf-8"))
    assert result["summary"]["ok"] is True
    assert result["schema_version"] == "1"
    failure = next(item for item in result["corpus"] if item["name"] == "test-failure")
    assert failure["mismatches"] == []

    report = report_md.read_text(encoding="utf-8")
    for section in ("Parity", "False pass", "Latency", "Limitations"):
        assert section in report

    after = {name: snapshot(FIXTURES / name) for name in SOURCES}
    assert after == before
