from __future__ import annotations

import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
repos = importlib.import_module("scripts.evaluate_repos")

pytestmark = pytest.mark.spec("006")


def _git(project: Path, *args: str) -> None:
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=Strictr Test",
            "-c",
            "user.email=strictr@example.invalid",
            *args,
        ],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def _project(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    (project / "src/demo").mkdir(parents=True)
    (project / "src/demo/__init__.py").write_text("VALUE = 1\n", encoding="utf-8")
    (project / "tests").mkdir()
    (project / "tests/test_sentinel.py").write_text(
        "from pathlib import Path\n\n\n"
        "def test_sentinel() -> None:\n"
        "    Path('sentinel.txt').write_text('ran', encoding='utf-8')\n"
        "    assert False\n",
        encoding="utf-8",
    )
    (project / "pyproject.toml").write_text(
        '[project]\n'
        'name = "demo"\n'
        'version = "0.1.0"\n'
        'requires-python = ">=3.12"\n'
        "\n"
        "[tool.ruff]\n"
        "[tool.ruff.lint]\n"
        'select = ["E", "F"]\n'
        "\n"
        "[tool.mypy]\n"
        'files = ["src"]\n'
        "strict = true\n"
        "\n"
        "[tool.pytest.ini_options]\n"
        'testpaths = ["tests"]\n',
        encoding="utf-8",
    )
    _git(project, "init")
    _git(project, "add", "-A")
    _git(project, "commit", "-m", "fixture")
    return project


def _manifest(tmp_path: Path, project: Path) -> Path:
    seeds = tmp_path / "seeds"
    seeds.mkdir()
    (seeds / "ruff_f401.py").write_text("import os\n", encoding="utf-8")
    manifest = tmp_path / "repos.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": "1",
                "spec": "006",
                "title": "smoke corpus",
                "entries": [
                    {
                        "name": "local",
                        "kind": "local",
                        "path": str(project),
                        "license": "MIT",
                        "python": "3.12",
                        "platforms": ["linux", "win32"],
                        "paths": ["src"],
                        "type_checker": "mypy",
                        "tools": {"ruff": "0.17.5", "mypy": "2.4.1"},
                        "tools_source": "test",
                        "install": "none",
                        "seed": {
                            "path": "src/demo/_eval_fault.py",
                            "content_file": "seeds/ruff_f401.py",
                            "expected_tier": "tier1-ruff",
                            "compare": "ruff",
                            "expected_total": 1,
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return manifest


@pytest.mark.ac("AC-3")
@pytest.mark.ac("AC-4")
@pytest.mark.ac("AC-5")
@pytest.mark.ac("AC-8")
def test_repository_harness_smoke(tmp_path: Path) -> None:
    project = _project(tmp_path)
    manifest = _manifest(tmp_path, project)
    out = tmp_path / "out"

    code = repos.main(
        ["--corpus", str(manifest), "--out", str(out), "--runs", "1"]
    )

    assert code == 0
    assert not (project / "sentinel.txt").exists()
    assert (out / "report.json").is_file()
    assert (out / "report.md").is_file()
    payload = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert payload["summary"]["ok"] is True
    entry = payload["entries"][0]
    assert entry["clean"]["strictr_status"] == "pass"
    assert entry["clean"]["tier2"] == {
        "status": "skipped",
        "reason": "disabled_by_user",
    }
    assert entry["seeded"]["false_pass"] is False
    assert entry["seeded"]["missing"] == []
    assert entry["seeded"]["extra"] == []
    assert entry["seeded"]["truncation"]["raw_count"] == 1
    report = (out / "report.md").read_text(encoding="utf-8")
    assert "Clean results" in report
    assert "Seeded parity" in report
    assert "Latency" in report
