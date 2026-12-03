# Blueprint: Real-repository differential parity

- Spec: `specs/archive/006-real-repository-parity/spec.md`
- Status: done; merged as PR #18 at `39c5820` and archived (2026-12-03)
- Owner: Ge Rui Sen

## Approach

Two work units, in order:

1. **Static-only check.** Add `strictr check --no-tests`. It is a small,
   additive product change that reuses the contract's existing
   `disabled_by_user` skip. This is required because `PytestTier` always runs
   the full suite from the repository root; command targets do not narrow it.
   Without the flag, a real-repository static evaluation would execute arbitrary
   third-party test suites.
2. **Real-repository parity.** Add a separate repository-mode harness that
   loads a pinned manifest, prepares one environment per repository, runs clean
   and seeded comparisons, and writes a committed Markdown report. The existing
   `005` fixture harness and its frozen tests remain unchanged.

Work order:

0. Phase 1 spike complete: raw tools selected the seven-entry corpus and the
   per-repository tool versions. Results are below and in `progress.md`.
1. Add the `--no-tests` flag, context field, tier skip, tests, and docs.
2. Add the repository manifest, seeds, harness stubs, and frozen tests.
3. Implement acquisition, cache, environment preparation, and preflight.
4. Implement clean and seeded execution, normalization, multiset parity, and
   truncation comparison.
5. Implement latency aggregation, result JSON, Markdown rendering, and exit
   codes.
6. Run the full evaluation, commit the report, update docs, and run the gate.
7. Phase 5 read-only audit.

The primary risk is environment setup, not the comparison logic. The spike
found that full dev/typing dependencies and per-repository tool versions are
required; runtime-only installs produce false mypy findings. If a repository
cannot be built reproducibly on Python 3.12, drop it; do not weaken the
environment.

## Phase 1 spike results

The spike ran on 2026-12-02 on Windows (Python 3.12) and Linux/WSL Ubuntu 26.04
(Python 3.12), using raw ruff/mypy only. It selected the corpus and changed three
design rules.

| Candidate | Result | Decision |
|---|---|---|
| Strictr self | ruff 0, mypy 0 on Windows and Linux | include, local |
| Click `08b803c` | Linux clean; Windows has 7 mypy findings | include, Linux only |
| Flask `49943b5` | Linux clean; Windows has 3 mypy findings | include, Linux only |
| HTTPX `e347fb5` | clean on Windows and Linux with full requirements and `mypy httpx tests` | include |
| Starlette `3b1f01e` | clean on Windows and Linux | include |
| Poetry `3cc663a` | clean on Windows and Linux | include |
| pytest `9.2.0` and HEAD | ruff clean; full mypy has 3 findings | reject |
| Typer | ruff clean; Windows mypy has 3 findings | reject |
| Black | ruff is not used by the project and reports findings; mypy misses blackd deps | reject |
| pydantic-settings | mypy misses optional cloud-provider stubs | reject |
| sympy | GitHub reports `NOASSERTION`; mypy cost is high | reject |
| pydantic, pandas, scikit-learn | large or heavy setup | defer |

Design rules learned:

- **Full raw run, not CI status.** Several projects run mypy only on changed
  files through pre-commit, so their latest commit can have latent full-run
  findings. Every entry is verified with a full raw ruff/mypy run on the
  declared paths.
- **Per-repository tool versions.** Click's `uv.lock` pins mypy 1.20.0 and ruff
  0.15.9; HTTPX's `requirements.txt` pins mypy 1.17.1 and ruff 0.12.11. A global
  tool version is not parity.
- **Platform matters.** Click and Flask are Linux-clean but have Windows-only
  mypy findings. The first report is Linux; the Windows-clean subset is HTTPX,
  Starlette, Poetry, and Strictr.
- **Test paths are allowed with `--no-tests`.** HTTPX's CI checks `httpx` and
  `tests`; Poetry checks `src` and `tests`. Static analysis of test files is
  fine because pytest is never invoked.
- **Install the full dev/typing environment.** Runtime-only installs leave
  missing stubs and optional imports. Use the repository's lockfile,
  requirements file, or dependency groups.

The spike used `uv sync --frozen` for lockfile projects, `uv pip install -r
requirements.txt` for HTTPX, and `uv pip install -e . --group test --group
typing` for Poetry. It recorded setup time, ruff/mypy time, finding counts,
Python/tool versions, layout, license, file/LOC counts, and blockers in
`progress.md`. Parity is measured after WU-1 and the harness exist.

## Modules and boundaries

| Module | Responsibility | Change |
|---|---|---|
| `src/strictr/cli.py` | Add `--no-tests`; pass the run-tests choice | Modified |
| `src/strictr/app.py` | Thread the run-tests choice into `CheckContext` | Modified |
| `src/strictr/core/models.py` | Add `CheckContext.run_tests: bool = True` | Modified |
| `src/strictr/tiers/pytest_tier.py` | Skip without probing pytest when disabled | Modified |
| `src/strictr/core/pipeline.py` | No change; `disabled_by_user` is already optional | Unchanged |
| `tests/unit/test_static_only.py` | Context, tier, pipeline, and JSON coverage | New |
| `tests/acceptance/test_no_tests.py` | End-to-end CLI and sentinel-test coverage | New |
| `scripts/evaluate_repos.py` | Repository-mode harness | New |
| `tests/fixtures/eval/repos.json` | Pinned repository manifest | New |
| `tests/fixtures/eval/seeds/` | Committed seed content files | New |
| `tests/unit/test_eval_repos.py` | Manifest, normalization, parity, truncation, report | New |
| `tests/unit/test_eval_repo_failure_modes.py` | Acquisition, environment, timeout, stale corpus | New |
| `tests/acceptance/test_eval_repo_smoke.py` | Local git fixture, `--runs 1`, no network | New |
| `docs/product/evaluations/006-real-repository-parity.md` | Measured report | New |
| `docs/product/evaluation.md` | Corpus, metrics, current status, references | Modified |
| `docs/architecture/verification-contract.md` | Document the explicit test skip | Modified |
| `README.md` | Usage and current status | Modified at approval |
| `CHANGELOG.md` | Record the slice | Modified |
| `AGENTS.md` | Current-phase line, with explicit owner approval | Modified only with approval |
| `tests/fixtures/eval/corpus.json`, `scripts/evaluate.py` | `005` fixture mode | Unchanged |

The repository harness must not import `strictr` modules. It invokes Strictr
only through the public CLI. It may import pure helpers from
`scripts/evaluate.py`; it must not change the fixture harness's behaviour.

## WU-1: static-only check

### CLI and context

```text
strictr check [--json] [--type-checker {mypy,pyright,none}] [--no-tests]
              [--timeout SECONDS] [targets ...]
```

- `--no-tests` sets `run_tests=False`.
- `run_check(..., run_tests: bool = True)` passes the value into every
  `CheckContext` it constructs, including the discovery-error path.
- `CheckContext.run_tests: bool = True`. The default preserves existing
  behaviour.
- `PytestTier.run` begins with:

  ```python
  if not context.run_tests:
      return self._skip(started, "disabled_by_user", {"disabled": True})
  ```

  It must not probe `pytest --version`, import pytest, or launch pytest.
- The tier result is `skipped`, `skipped_reason: "disabled_by_user"`. The
  pipeline already treats that reason as an optional skip, so a clean static
  run is `pass`, not `partial`.
- The scope ledger's test counts stay zero; the tier's `meta` records
  `{"disabled": true}`.
- Human output shows `tests: skipped (disabled_by_user)`. No special-case
  rendering is required if the existing status renderer already prints the
  reason; add a test to lock it.

### Contract and docs

The contract already says a user-disabled check is a deliberate scope
reduction. Add one sentence under "Tier requirements":

> Tests may be explicitly disabled with `--no-tests`; the tier is recorded as
> `skipped` with `disabled_by_user` and does not by itself make the result
> `partial`.

No schema version or field changes.

### Tests

- Unit: `run_check(run_tests=False)` sets the context; `PytestTier` returns
  `disabled_by_user` without calling the runner; `run_pipeline` yields `pass`
  when Tier 0-1 pass; `disabled_by_user` is not `partial`.
- Unit: output/JSON includes the skipped tier and reason; human output includes
  the skip.
- Acceptance: a sentinel test writes a marker file when executed. Run
  `strictr check --no-tests` and assert the marker is absent, the status is
  `pass`, and exit is 0. Run without the flag and assert the marker exists and
  the failing test is reported.
- Acceptance: `--no-tests` with a static failure returns 1; with a missing
  required type checker returns 2; with `--type-checker none` and clean static
  tiers returns 0.

## WU-2: repository manifest

### Harness CLI

```text
python scripts/evaluate_repos.py [--corpus PATH] [--out DIR] [--runs N] [--offline]
```

- Default corpus: `tests/fixtures/eval/repos.json`.
- Default output: `build/eval/006/`.
- Default runs: `10`; the final measurement uses at least `5`. A smoke run may
  use `1` and is labeled as a limitation.
- `--offline`: use only cached sources and environments; fail if missing.
- Exit `0`: no parity, truncation, false-positive, false-negative, or status
  mismatch.
- Exit `1`: at least one recorded difference; the report is still written.
- Exit `2`: setup failure (invalid or empty manifest, acquisition failure,
  environment failure, tool-version mismatch, stale corpus); no report claims a
  pass.

### Manifest

```json
{
  "schema_version": "1",
  "spec": "006",
  "title": "Real-repository differential parity",
  "entries": [
    {
      "name": "strictr-self",
      "kind": "local",
      "path": ".",
      "license": "MIT",
      "python": "3.12",
      "platforms": ["linux", "win32"],
      "paths": ["src", "scripts"],
      "type_checker": "mypy",
      "tools": {"ruff": "0.17.5", "mypy": "2.4.1"},
      "tools_source": "uv.lock",
      "install": "lockfile",
      "seed": {
        "path": "src/strictr/_eval_fault.py",
        "content_file": "seeds/ruff_f401.py",
        "expected_tier": "tier1-ruff",
        "compare": "ruff",
        "expected_total": 1
      }
    }
  ]
}
```

Rules:

- `name`: unique slug.
- `kind`: `"local"` or `"git"`.
- `path`: required for `local`; repository-relative or absolute directory.
  The local entry must be a clean git worktree; record the commit and reject a
  dirty tree as a setup error.
- `url` and `commit`: required for `git`; `commit` is exactly 40 hex characters.
  Branches, tags, and short SHAs are rejected. `url` is the repository URL; the
  harness resolves a GitHub archive URL for the pinned commit and records the
  resolved URL. Non-GitHub sources are out of scope for this slice.
- `archive_sha256`: optional 64-hex digest of the downloaded archive. When
  present, the harness verifies it before extracting. The commit SHA remains the
  primary source pin.
- `license`: recognized SPDX identifier. `unknown`, `NOASSERTION`, and missing
  values are rejected.
- `python`: exactly `"3.12"` in this slice.
- `platforms`: non-empty subset of `["linux", "win32"]`. The harness rejects an
  entry whose platforms do not include the current platform. The first report
  runs on Linux.
- `paths`: non-empty repository-relative paths. No absolute paths, no `..`, no
  missing paths. Paths MAY include test files; every Strictr run uses
  `--no-tests`, and the harness must never invoke pytest.
- `type_checker`: `"mypy"` only. `pyright` parity is a later spec.
- `tools`: exact `ruff` and `mypy` versions. The harness installs and verifies
  them.
- `tools_source`: short string naming where the versions came from, such as
  `uv.lock`, `requirements`, `pre-commit`, or `pyproject`. Recorded in the
  report.
- `install`: `"lockfile"` (`uv sync --frozen`), `"requirements"`
  (`uv pip install -r`), `"editable"` (`uv pip install -e .`), or `"none"`.
- `groups`: optional non-empty list of dependency groups for `lockfile` or
  `editable`.
- `requirements`: optional path for `requirements`; default
  `requirements.txt`.
- `seed`: optional. `path` is a new `.py` file under a declared path and must
  not already exist. `content_file` is a UTF-8 file under
  `tests/fixtures/eval/seeds/`, relative to the manifest, whose content parses
  with `ast.parse`. `expected_tier` is `tier1-ruff` or `tier1-types`; `compare`
  matches it. `expected_total` is at least 1; a value above 20 exercises
  truncation.
- Unknown fields are rejected.

The initial corpus is fixed by the spike:

| Entry | Source | Platforms | Paths | Ruff / mypy | Install |
|---|---|---|---|---|---|
| `strictr-self` | local worktree | linux, win32 | `src`, `scripts` | 0.17.5 / 2.4.1 | lockfile |
| `strictr-truncation` | local worktree | linux, win32 | `src`, `scripts` | 0.17.5 / 2.4.1 | lockfile |
| `click` | `pallets/click` @ `08b803cf32ceb2ae6a772c62d5da42757a897d44` | linux | `src`, `tests/typing` | 0.15.9 / 1.20.0 | lockfile |
| `flask` | `pallets/flask` @ `49943b5a94413a530761350f04e896f76e8d620e` | linux | `src`, `tests/type_check` | 0.16.0 / 2.3.0 | lockfile |
| `httpx` | `encode/httpx` @ `e347fb5e93b91f7cf63a575f595f33db8d90fe20` | linux, win32 | `httpx`, `tests` | 0.12.11 / 1.17.1 | requirements |
| `starlette` | `encode/starlette` @ `3b1f01ec1e1900837158b08651377a41d25e9817` | linux, win32 | `starlette` | 0.17.2 / 2.4.0 | lockfile |
| `poetry` | `python-poetry/poetry` @ `3cc663a738522c90dc2b50fcadc74e39ada4b73a` | linux, win32 | `src`, `tests` | 0.17.5 / 2.4.1 | editable, groups `test`, `typing` |

All entries use Python 3.12. Click/Flask are Linux-only because they have
Windows-only mypy findings in the spike. Seed assignment:

- Strictr self, Click, HTTPX: `seeds/ruff_f401.py` (`import os`).
- Poetry: `seeds/ruff_f401_future.py`, which keeps the required
  `from __future__ import annotations` import and adds one unused import.
- Flask, Starlette: `seeds/mypy_assignment.py`
  (`value: int = "not an int"`).
- Strictr truncation: `seeds/ruff_f401_25.py`, 25 unused imports,
  `expected_total: 25`.

The clean configuration of every entry is also evaluated.

### Acquisition and cache

- Cache root: `build/eval/cache/006/` (git-ignored).
- Source cache key: `(name, commit)`. For `git`, download the archive to a
  temporary file, verify the optional SHA-256, extract into the cache, and write
  a complete marker. For `local`, copy the worktree into the cache and record
  the commit and clean status.
- Every measured run gets a fresh copy from the cache. Ignore `.git`, `.venv`,
  `build`, `dist`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`,
  and `node_modules`.
- `--offline` never downloads; a cache miss is exit 2.
- Record whether the source came from the cache, and the resolved URL and SHA.

### Environment

- Environment cache key: `(name, commit, python, ruff, mypy, install, groups,
  requirements)`, stored under `build/eval/cache/006/venv/`.
- Create with `uv venv --python 3.12 <venv>`.
- `lockfile`: `UV_PROJECT_ENVIRONMENT=<venv> uv sync --frozen` in the cached
  source; add `--group <name>` for each declared group.
- `requirements`: `uv pip install --python <venv-python> -r <requirements>` from
  the cached source, so `-e .` resolves to the repository.
- `editable`: `uv pip install --python <venv-python> -e <cached-source> --group
  <name>` for each declared group.
- `none`: no repository dependencies.
- Then install Strictr from the working tree with
  `uv pip install --python <venv-python> --no-deps -e <repo-root>`, and install
  `ruff==<version>` and `mypy==<version>`.
- Prepend the venv's `Scripts` or `bin` directory to `PATH`.
- Verify `python`, `ruff`, `mypy`, and Strictr versions. A mismatch is exit 2.
  Record the manifest's `tools_source`.
- Install the full dev/typing environment, not runtime dependencies alone.
  Missing stubs and optional imports produce false mypy findings; the spike
  found this with HTTPX and pydantic-settings.
- The same venv is used for Strictr and the baseline. The venv is shared across
  runs; source copies and project-local caches are not.
- Record setup time separately; it is excluded from latency.

## Execution

### Clean run

For each run:

1. Copy the cached source into a temporary directory.
2. Run Strictr from the copy root:

   ```text
   <venv-python> -m strictr check --json --no-tests --type-checker mypy <paths>
   ```

3. Copy the cached source into a second temporary directory.
4. Run the raw baseline from that copy:
   - Tier 0: `ast.parse` every `.py` under `paths`.
   - Ruff: `<venv>/ruff check --output-format=json --no-fix -- <paths>`.
   - Mypy: `<venv-python> -m mypy --output=json -- <paths>`.
   - Do not run pytest.
5. Require zero baseline findings, Strictr `pass`, exit 0, no Tier 0-1
   diagnostics, and Tier 2 `skipped` with `disabled_by_user`. CI status or a
   changed-files-only mypy run is not a substitute; the full raw run must be
   zero. Paths may include tests; they are statically checked, never executed.
6. Record wall-clock for both sides and Tier 1 durations from the envelope and
   baseline commands.

### Seeded run

1. Copy the cached source into two fresh temporary directories.
2. Write the seed file into both copies at the declared path. Validate that the
   parent exists and the file does not.
3. Run Strictr with `--no-tests` on one copy.
4. Run the raw fail-fast chain on the other copy:
   Tier 0, ruff, mypy. Stop at the declared failing tier.
5. Require the raw chain to fail exactly at `expected_tier`; an earlier failure
   or a pass is a stale corpus (exit 2).
6. Require the raw finding count to equal `expected_total`; otherwise exit 2.
7. Compare the failing tier's findings.
8. Strictr `pass` or exit 0 is a false pass (exit 1). The later tier is
   `skipped` with `earlier_tier_failed`.

The seed is written to both sides; source fixtures are never modified.

### Timeouts and errors

- Setup subprocesses: 600 seconds.
- Measurement subprocesses: 300 seconds.
- A timeout, invalid JSON, missing tool, or non-tool failure is an error. It is
  never treated as "no findings" or a pass.
- A timed-out measured run is recorded as an error and kept in the report; it is
  not silently dropped.

## Normalization and parity

### Finding model

```python
@dataclass(frozen=True, slots=True)
class Finding:
    path: str
    line: int
    column: int
    code: str
    severity: str
    message: str
```

### Rules

- Paths become root-relative POSIX. A finding outside the copy root is a setup
  error.
- Ruff: parse the JSON array. Use `location.row`, `location.column`, `code`
  (fallback `"ruff-error"`), `message`, severity `"error"`.
- Mypy: parse one JSON object per line. Use `file`, `line`, `column`, `code`
  (fallback `"mypy-error"`), `message`, `severity`.
- Strictr: find the tier by `id` and read its `diagnostics`. Use `path`, `line`,
  `column`, `code`, `severity`, `message`.
- Normalize the root path inside messages to `<root>` before comparison. Do not
  serialize messages.
- Identity key: `(path, line, column, code, severity)`. Compare as
  `collections.Counter`, not a set, so duplicate findings are represented.
- For matched identities, compare normalized messages. Record message
  differences by key and count only. A capped or redacted message is recorded
  separately; an unexplained difference is a parity failure.
- Report `missing`, `extra`, `severity`, `message`, and `duplicate`
  differences separately.

### Truncation

- Sort raw findings by `(path, line, column, code, message)`.
- If the raw count is greater than 20:
  - Compare the first 20 with the tier's diagnostics as a multiset.
  - Require `meta.truncated is True`.
  - Require `meta.total_diagnostics == raw_count`.
  - Require `raw_count == expected_total`.
- If the raw count is 20 or fewer:
  - Require no diagnostic-count truncation. A `truncated` flag is acceptable
    only for a message-level cap; a `total_diagnostics` value greater than the
    emitted count is a mismatch.
- A mismatch is a parity failure (exit 1).

## Result JSON

The repository harness has its own result contract, independent of the product
schema:

```json
{
  "schema_version": "1",
  "spec": "006",
  "commit": "abc1234",
  "generated_at": "2026-12-02T00:00:00+00:00",
  "command": "python scripts/evaluate_repos.py --runs 10",
  "platform": "linux",
  "environment": {"python": "3.12.14", "platform": "linux", "machine": "x86_64", "cpu_count": 16},
  "runs": 10,
  "entries": [
    {
      "name": "strictr-self",
      "kind": "local",
      "url": null,
      "commit": "abc1234",
      "license": "MIT",
      "python": "3.12",
      "platforms": ["linux", "win32"],
      "paths": ["src", "scripts"],
      "tools": {"ruff": "0.17.5", "mypy": "2.4.1"},
      "tools_source": "uv.lock",
      "install": "lockfile",
      "cache_used": true,
      "clean": {
        "strictr_status": "pass",
        "strictr_exit": 0,
        "tier2": {"status": "skipped", "reason": "disabled_by_user"},
        "baseline": "pass",
        "false_positive": false,
        "mismatches": []
      },
      "seeded": {
        "seed": "src/strictr/_eval_fault.py",
        "expected_tier": "tier1-ruff",
        "baseline_tier": "tier1-ruff",
        "strictr_status": "fail",
        "false_pass": false,
        "missing": [],
        "extra": [],
        "severity": [],
        "message": [],
        "duplicate": [],
        "truncation": {"raw_count": 1, "emitted_count": 1, "truncated": false, "total_diagnostics": null}
      },
      "latency_ms": {
        "strictr": {"min": 0, "p50": 0, "p95": 0, "max": 0},
        "baseline": {"min": 0, "p50": 0, "p95": 0, "max": 0}
      }
    }
  ],
  "summary": {"entries": 1, "false_passes": 0, "false_positives": 0, "parity_differences": 0, "truncation_differences": 0, "ok": true},
  "limitations": []
}
```

- No absolute paths, raw stdout/stderr, raw messages, secrets, or third-party
  source are serialized.
- The command omits absolute `--corpus` and `--out` values, recording
  `<custom>` instead.
- Parity keys are formatted as `path:line:column code severity`.
- `summary.ok` is true only when every mismatch list is empty and
  `summary.errors` is zero.
- Each entry also records `seed`, `cache_used`, `errors`, and `latency_ms` with
  `strictr_tiers`, `baseline_tiers`, and separately measured `probe_ms`.

## Report

`report.md` contains:

1. Title, date, commit, command, run count, and whether a spike preceded the
   final run.
2. Environment: Python, platform, machine, CPU count, `uv`, Strictr, and tool
   versions.
3. Corpus: entry, kind, URL/SHA or local commit, license, Python, platforms,
   size class, paths, tool versions and their source, install mode, seed, cache
   status.
4. Clean results: baseline, Strictr status/exit, Tier 2 skip, false positives,
   mismatches.
5. Seeded parity: expected tier, baseline tier, missing/extra/severity/message/
   duplicate differences, false passes, truncation.
6. Errors: setup, corpus, and timeout errors per entry.
7. Latency: entry, configuration, N, min/p50/p95/max, Tier 1 breakdown, probe
   timing, cold definition.
8. Method: clean and seeded runs, fresh copies, environment, `--no-tests`,
   offline measurement, timeout policy.
9. Limitations: initial corpus; Linux-first; Click/Flask not Windows-clean;
   static only; no Tier 2; no mutation, agent loop, or tokens; Python 3.12 bias;
   no plugin or 100k-LOC repo; seed representativeness; no sandbox claim.
10. Interpretation: what the result does and does not prove; all
    `docs/product/evaluation.md` targets remain hypotheses; claims are limited
    to the measured corpus.

Only the Markdown report is committed. `report.json` and caches stay in
`build/eval/006/`.

## Failure modes

| Failure | Behavior | Test |
|---|---|---|
| Invalid manifest, duplicate name, unknown field, mutable ref, missing/unknown license, absolute/`..` path, missing path, unsupported Python, unsupported platform, invalid install mode, invalid seed | Exit 2, actionable message | `test_load_repo_manifest_rejects_*` |
| Empty corpus | Exit 2; no report claims a pass | `test_main_returns_two_on_empty_corpus` |
| Fetch, hash, or cache miss under `--offline` | Exit 2; no pass report | `test_acquire_*` |
| Venv, install, tool version, or type-checker failure | Exit 2 | `test_prepare_env_*` |
| Tier 2 is not `skipped` with `disabled_by_user` on a clean run | Exit 1 mismatch; no third-party tests | `test_clean_requires_no_tests_skip` |
| Declared paths include tests but the harness invokes pytest | Test fails; no third-party execution | `test_clean_never_invokes_pytest` |
| Clean raw baseline has findings | Exit 2 stale corpus | `test_clean_requires_zero_baseline` |
| Strictr false positive on clean entry | Exit 1 | `test_clean_false_positive` |
| Seed does not fail at expected tier, or earlier tier fails | Exit 2 stale corpus | `test_seed_requires_declared_tier` |
| Seed raw count differs from `expected_total` | Exit 2 | `test_seed_count_mismatch` |
| Strictr pass on seeded fault | False pass, exit 1 | `test_seeded_false_pass` |
| Missing/extra/severity/message/duplicate difference | Exit 1 | `test_parity_*` |
| Truncation flag or total wrong | Exit 1 | `test_truncation_*` |
| Timeout, invalid JSON, missing tool | Error, not pass; exit 1 or 2 | `test_timeout_*`, `test_invalid_json_*` |
| Absolute path, raw message, or secret in report | Test fails | `test_report_has_no_absolute_paths_or_messages` |
| `--no-tests` probes or invokes pytest | Test fails | `test_no_tests_does_not_probe_pytest`, `test_no_tests_sentinel` |
| `--no-tests` makes a passing static run `partial` | Test fails | `test_no_tests_keeps_pass_status` |

## Security and trust boundaries

- The corpus is public, pinned, permissively licensed open-source code. Running
  mypy can execute plugins from installed dependencies; this is trusted pinned
  code, not a sandbox. The report states the local-execution boundary.
- `--no-tests` ensures third-party tests are not executed. Declared paths may
  include test files; they are statically analyzed but never run. The harness
  verifies Tier 2 is skipped and never invokes pytest.
- The harness uses argument lists, never a shell. Setup and measurement
  subprocesses have timeouts.
- Nothing is downloaded during measurement; `--offline` is supported.
- Third-party source is never committed. Seeds are the only injected code and
  are small, reviewed strings.
- The report excludes raw messages, raw logs, absolute paths, and secrets.
- The harness does not import product internals.

## Test plan

| AC | Layer | Test module | Command |
|---|---|---|---|
| AC-1 | unit, acceptance | `tests/unit/test_static_only.py`, `tests/acceptance/test_no_tests.py` | `uv run pytest tests/unit/test_static_only.py tests/acceptance/test_no_tests.py -q` |
| AC-2 | unit, acceptance | `tests/unit/test_eval_repos.py`, `tests/unit/test_eval_repo_failure_modes.py`, `tests/acceptance/test_eval_repo_smoke.py` | `uv run pytest tests/unit/test_eval_repos.py tests/unit/test_eval_repo_failure_modes.py tests/acceptance/test_eval_repo_smoke.py -q` |
| AC-3 | unit, acceptance | same | same |
| AC-4 | unit, acceptance | same | same |
| AC-5 | unit, acceptance | same | same |
| AC-6 | unit | `tests/unit/test_eval_repos.py` | `uv run pytest tests/unit/test_eval_repos.py -q` |
| AC-7 | unit | `tests/unit/test_eval_repos.py` | `uv run pytest tests/unit/test_eval_repos.py -q` |
| AC-8 | unit, acceptance | `tests/unit/test_eval_repos.py`, `tests/unit/test_eval_repo_failure_modes.py`, `tests/acceptance/test_eval_repo_smoke.py` | `uv run pytest tests/unit/test_eval_repos.py tests/unit/test_eval_repo_failure_modes.py tests/acceptance/test_eval_repo_smoke.py -q` |

Every new test module declares `pytestmark = pytest.mark.spec("006")`; every AC
test carries `@pytest.mark.ac("AC-n")`.

The acceptance test creates a tiny local git repository in `tmp_path` with a
package, `pyproject.toml`, ruff/mypy config, and a test file. It runs the
repository harness with `--runs 1` and a local entry, no network. It also runs
the `--no-tests` sentinel test. The real pinned corpus is a manual run, not CI.

## Tasks

- [x] T-1 (Phase 2): Add the `--no-tests` CLI and context plumbing (parsed and
  stored, not yet honored) and the frozen unit/acceptance tests — verify:
  `uv run pytest tests/unit/test_static_only.py tests/acceptance/test_no_tests.py -q`
  (expected: the disabled-path tests fail because pytest still runs, not because
  of an import error); `uv run mypy`; `uv run ruff check .` — AC: AC-1.
- [x] T-2 (Phase 3): Implement the `PytestTier` skip and make the frozen tests
  pass — verify: same command; `uv run mypy`; `uv run ruff check .` — AC: AC-1.
- [x] T-3 (Phase 2): Add `scripts/evaluate_repos.py` stubs,
  `tests/fixtures/eval/repos.json`, seeds, and the frozen unit/acceptance tests —
  verify:
  `uv run pytest tests/unit/test_eval_repos.py tests/unit/test_eval_repo_failure_modes.py tests/acceptance/test_eval_repo_smoke.py -q`
  (expected: `NotImplementedError`, not import errors); `uv run mypy`;
  `uv run ruff check .` — AC: AC-2..AC-8.
- [x] T-4 (Phase 3): Implement manifest validation, acquisition, cache,
  environment preparation, and preflight — verify:
  `uv run pytest tests/unit/test_eval_repos.py tests/unit/test_eval_repo_failure_modes.py -q`
  — AC: AC-2, AC-3.
- [x] T-5 (Phase 3): Implement clean and seeded execution, normalization,
  multiset parity, and truncation — verify: same unit command — AC: AC-4..AC-6.
- [x] T-6 (Phase 3/4): Implement latency, result JSON, report rendering, and exit
  codes; run the acceptance smoke test — verify:
  `uv run pytest tests/unit/test_eval_repos.py tests/acceptance/test_eval_repo_smoke.py -q`
  — AC: AC-7, AC-8.
- [x] T-7 (Phase 4): Use the spike-selected corpus, run the full evaluation on
  Linux, commit `docs/product/evaluations/006-real-repository-parity.md`, update
  `docs/product/evaluation.md`, the contract, README, CHANGELOG, and run the
  full gate — verify: `uv run ruff format --check .`, `uv run ruff check .`,
  `uv run mypy`, `uv run pytest -q` — AC: AC-4..AC-8.
- [x] T-8 (Phase 5): Read-only audit, collect-only, traceability, and PR
  readiness — verify: full gate plus `uv run pytest --collect-only -q` and the
  traceability command from `docs/repo-setup.md` — AC: AC-1..AC-8.

## Public functions for Phase 2 stubs

`scripts/evaluate_repos.py` exports these names; tests load the module as
`scripts.evaluate_repos` after adding the repository root to `sys.path`.

```python
type FindingKey = tuple[str, int, int, str, str]


class EvaluationError(RuntimeError): ...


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


def load_repo_manifest(path: Path) -> tuple[RepoEntry, ...]: ...
def acquire(entry: RepoEntry, cache: Path, offline: bool) -> Path: ...
def prepare_env(entry: RepoEntry, source: Path, cache: Path) -> EnvInfo: ...
def apply_seed(entry: RepoEntry, source: Path) -> None: ...
def run_strictr(entry: RepoEntry, source: Path, env: EnvInfo) -> StrictrResult: ...
def run_baseline(entry: RepoEntry, source: Path, env: EnvInfo) -> BaselineResult: ...
def normalize_ruff(stdout: str, root: Path) -> tuple[Finding, ...]: ...
def normalize_mypy(stdout: str, root: Path) -> tuple[Finding, ...]: ...
def normalize_strictr(
    result: dict[str, Any], tier: str, root: Path | None = None
) -> tuple[Finding, ...]: ...
def diff_findings(
    expected: Iterable[Finding], actual: Iterable[Finding]
) -> dict[str, list[str]]: ...
def compare_truncation(
    expected: Sequence[Finding],
    actual: Sequence[Finding],
    meta: dict[str, Any],
) -> dict[str, Any]: ...
def summarize_latencies(values: Sequence[int]) -> dict[str, int]: ...
def evaluate(entries: tuple[RepoEntry, ...], runs: int) -> dict[str, Any]: ...
def render_report(result: dict[str, Any]) -> str: ...
def write_outputs(result: dict[str, Any], out_dir: Path) -> None: ...
def main(argv: Sequence[str] | None = None) -> int: ...
```

The implementation may add private helpers but must not change these signatures
in Phase 3 without a spec or blueprint revision. The exact result types for
`run_strictr` and `run_baseline` are implementation details, but their tests
must observe status, exit code, findings, tier metadata, and duration.

## Phase protocol

Follow `docs/sdd-workflow.md`.

- Phase 1 approval updates `README.md` and, with explicit owner approval,
  `AGENTS.md`.
- Phase 2 freezes the tests at a commit. The product stubs must type-check and
  lint; the tests must fail for `NotImplementedError`, not import errors.
- Phase 3 implements against the frozen tests. Phase 3 does not edit them.
- Phase 4 runs the real-repository evaluation manually, commits the Markdown
  report, and records any finding. A non-zero evaluation result is product
  evidence, not a repository gate failure.
- The full `pytest` gate is separate and must pass.
- Phase 5 is a fresh read-only audit.

## Rollback

Delete the `006` branch. WU-1 is additive and can be reverted by removing the
flag, context field, and skip path. WU-2 is new harness, manifest, seed, and
report files; no product contract, schema, data, or persisted state changes.
If a committed report is wrong, replace it with a corrected run and note the
previous commit.

## Open technical questions

Resolved at Phase 1 approval:

- [x] Include `--no-tests` in `006` rather than a separate prerequisite spec.
- [x] Final corpus list and size: seven entries measured at Phase 4, five
      external repositories plus Strictr and a truncation variant.
- [x] Clean policy: a full raw ruff/mypy run must be zero; CI status is not
      enough.
- [x] Dependency install modes: `lockfile`, `requirements`, `editable`, `none`,
      with optional groups; full dev/typing environment.
- [x] Message-difference policy: unexplained differences fail; capped/redacted
      messages are recorded separately.
- [x] Run count: default 10; final measurement at least 5; smoke runs may use 1
      and are labeled.
- [x] Include Strictr itself as a local entry.
- [x] Result schema version and output directory: independent `schema_version:
      "1"`, `build/eval/006/`.
- [x] First report platform: Linux measured at Phase 4; the Windows subset is a
      follow-up and is recorded in the report limitations.

Resolved in this blueprint:

- The repository harness is a separate script, so the `005` fixture harness and
  its frozen tests stay unchanged.
- The manifest is a top-level object with `schema_version`, `spec`, and
  `entries`, not a bare array.
- Seeds are written as new files, not applied as patches; this is portable and
  avoids git/patch dependencies.
- The harness compares the failing tier only, not all tiers. Clean entries cover
  the all-pass case; seeded entries cover the failing tier.
- Pytest is never invoked in the repository mode; `--no-tests` is mandatory
  there.
- Declared paths may include test files; they are statically analyzed but never
  executed.
- The corpus includes both a ruff seed and a mypy seed, plus a 25-finding
  truncation seed.

## Retrospective

What worked: pinned real repositories with each project's own tool versions;
requiring a full raw ruff/mypy run instead of trusting CI; clean-plus-seeded
comparison; cap-aware multisets; tier and probe latency; and three independent
read-only audits. The audits caught equal-duplicate false positives, raw-order
truncation comparison, missing failure-mode coverage, report overclaims, and
setup errors escaping as tracebacks.

What did not: the Phase 2 freeze did not run the format check, so frozen tests
needed a format-only addendum; the Poetry seed needed a future import to produce
exactly one finding; the first truncation comparison used raw order; the report
limitations lagged the spec; and acquisition copy/archive failures were not
wrapped initially.

Lesson for later specs: run the complete local gate at test freeze, including
format; treat corpus fixtures as frozen data and record any correction; compare
all capped findings in contract order; and write setup/timeout failures into the
report as explicit errors rather than aborting without evidence.
