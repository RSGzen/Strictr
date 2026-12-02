# Blueprint: Evaluation harness and first parity baseline

- Spec: `specs/archive/005-evaluation-harness/spec.md`
- Status: done; merged as PR #16 at `54e9946` and archived (2026-12-02)
- Owner: Ge Rui Sen

## Approach

Build a small, manually run harness rather than a product feature. The harness
lives in `scripts/` as repository tooling, uses only the standard library, and
invokes Strictr through the public CLI. That keeps the measurement independent
of the implementation it measures.

Work order:

1. Add the corpus manifest and the 10-file `eval-small` fixture.
2. Write the pure harness tests first: corpus validation, normalization, parity,
   classification, latency statistics, and report rendering.
3. Write one acceptance test that runs the harness against a three-fixture smoke
   corpus with `--runs 1`.
4. Implement the harness until the frozen tests pass.
5. Run the full 20-run evaluation, commit the Markdown report, update
   `docs/product/evaluation.md` and `CHANGELOG.md`, and run the full gate.

The harness is deliberately not a CI job. It is run by the owner, and a
non-zero result is evidence about the product, not a red repository gate. The
existing test suite remains the gate.

## Modules and boundaries

| Module | Responsibility | Change |
|---|---|---|
| `scripts/__init__.py` | Package marker so tests can import the harness module | New |
| `scripts/evaluate.py` | Corpus loading, preflight, fresh-copy execution, normalization, parity, classification, latency, report rendering, CLI | New |
| `tests/fixtures/eval/corpus.json` | Declarative fixture list: name, path, expected tier, comparison | New |
| `tests/fixtures/projects/eval-small/` | Ten-Python-file clean fixture (nine modules and one test file) for latency and pass evidence | New |
| `tests/unit/test_eval_harness.py` | Pure-function and exit-mapping coverage | New |
| `tests/unit/test_eval_failure_modes.py` | Setup-failure coverage: missing tool, timeout, stale corpus, normalization | New |
| `tests/acceptance/test_eval_run.py` | End-to-end smoke run through the harness CLI | New |
| `tests/acceptance/test_eval_mismatch.py` | Exit-1 parity mismatch and exit-2 stale corpus through the CLI | New |
| `docs/product/evaluations/005-parity-latency-baseline.md` | Measured report committed as evidence | New |
| `docs/product/evaluation.md` | Link the first measurement from the current-status section | Modified |
| `CHANGELOG.md` | Record the evaluation slice | Modified |
| `README.md` | Current-status line: spec 005 is in progress | Modified at Phase 1 approval |
| `AGENTS.md` | Current-phase line | Modified only with explicit owner approval |
| `src/strictr/` | Product code | Unchanged |

`tests/conftest.py` and `pyproject.toml` do not change: the new fixture lives
under `tests/fixtures/projects/`, which is already ignored by pytest collection
and ruff, and the markers already exist.

The harness must not import `strictr` or its submodules. It runs
`sys.executable -m strictr check --json` and treats the JSON as the public
contract. This is what makes the parity result meaningful.

## Contracts

### Harness CLI

```text
python scripts/evaluate.py [--corpus PATH] [--out DIR] [--runs N]
```

- Default corpus: `tests/fixtures/eval/corpus.json`.
- Default output: `build/eval/005/`.
- Default runs: `20`; `--runs` must be at least 1.
- Exit `0`: evaluation completed with no parity or status mismatch.
- Exit `1`: at least one false pass, false positive, parity difference, or
  status mismatch was recorded; the report is still written.
- Exit `2`: setup failure (invalid manifest, missing tool, invalid Strictr JSON,
  timeout, or stale corpus); no report claims a pass.

### Corpus manifest

A JSON array of objects:

```json
{
  "name": "ruff-error",
  "path": "tests/fixtures/projects/ruff-error",
  "expected": "tier1-ruff",
  "compare": "ruff"
}
```

- `name`: unique, non-empty slug used in the report.
- `path`: repository-relative or absolute directory containing the fixture.
- `expected`: `pass` or one of `tier0`, `tier1-ruff`, `tier1-types`,
  `tier2-pytest`.
- `compare`: `none`, `ruff`, `mypy`, or `pytest`; it must match the expected
  tier (`tier1-ruff` -> `ruff`, `tier1-types` -> `mypy`, `tier2-pytest` ->
  `pytest`, otherwise `none`).
- Duplicate names, unknown values, missing paths, and mismatched
  expected/compare pairs are manifest errors (exit 2).

Corpus entries for this slice:

| Name | Expected | Compare |
|---|---|---|
| `clean` | `pass` | `none` |
| `eval-small` | `pass` | `none` |
| `syntax-error` | `tier0` | `none` |
| `ruff-error` | `tier1-ruff` | `ruff` |
| `type-error` | `tier1-types` | `mypy` |
| `test-failure` | `tier2-pytest` | `pytest` |

### Execution

Each Strictr run and each baseline run gets its own fresh copy. The copy
ignores `__pycache__`, `.pytest_cache`, `.mypy_cache`, and `.ruff_cache` so the
project-local caches start cold. Strictr and the baseline never share a copy.

### Baseline chain

The baseline mirrors Strictr's fail-fast tier order and commands, including
`--no-fix` for ruff and `--output=json` for mypy:

1. `tier0`: a standard-library `ast.parse` pass over the copied `.py` files.
2. `tier1-ruff`: `ruff check --output-format=json --no-fix -- .`.
3. `tier1-types`: `sys.executable -m mypy --output=json -- .`.
4. `tier2-pytest`: `sys.executable -m pytest -q -o junit_family=xunit1
   --junitxml=<temp>`.

The chain stops at the declared expected tier. For `pass`, it runs all four and
requires every step to pass. If the chain does not fail at the declared tier,
or an earlier tier fails unexpectedly, the corpus is stale and the harness exits
2. Tool version probes are not timed in the baseline chain; Strictr's own
probes remain part of its wall-clock time. The report states this.

### Normalization

Static keys are root-relative POSIX tuples:

```text
(path, line, column, code, severity)
```

- Ruff: `filename` may be absolute; normalize to the copy root. A missing
  `code` becomes `ruff-error`; severity defaults to `error`.
- Mypy: `file` may be relative; normalize to the copy root. A null `code`
  becomes `mypy-error`.
- Strictr: read the matching tier's `diagnostics` from the envelope and use the
  same tuple shape.

The parity diff reports `missing` (identity present in the raw tool but absent
from Strictr), `extra` (identity present in Strictr but absent from the raw
tool), and `severity` (same path/line/column/code but a different severity). The
identity is the first four fields.

Pytest failing test IDs are extracted independently from the JUnit XML:
`path::[class::]name`, using `file`, `classname`, and `name`. A failing
`testcase` without a usable `file` is a setup error, not a guessed node ID.
Strictr's `tier2-pytest` diagnostic `test` values are compared as a set.

### Result JSON

The result is internal to the harness and versioned independently of the
product contract:

```json
{
  "schema_version": "1",
  "spec": "005",
  "commit": "abc1234",
  "generated_at": "2026-12-01T00:00:00+00:00",
  "command": "python scripts/evaluate.py --runs 20",
  "environment": {
    "python": "3.12.14",
    "platform": "win32",
    "machine": "AMD64",
    "cpu_count": 16,
    "tools": {"strictr": "0.0.0", "ruff": "0.15.17", "mypy": "2.4.1", "pytest": "9.2.0"}
  },
  "runs": 20,
  "corpus": [
    {
      "name": "ruff-error",
      "files_checked": 1,
      "expected": "tier1-ruff",
      "strictr_status": "fail",
      "strictr_exit": 1,
      "baseline_failing_tier": "tier1-ruff",
      "mismatches": [],
      "parity": {"missing": [], "extra": [], "severity": []},
      "latency_ms": {
        "strictr": {"min": 60, "p50": 70, "p95": 90, "max": 95},
        "baseline": {"min": 40, "p50": 45, "p95": 60, "max": 65}
      }
    }
  ],
  "summary": {
    "fixtures": 6,
    "false_passes": 0,
    "false_positives": 0,
    "mismatches": 0,
    "parity_differences": 0,
    "ok": true
  },
  "limitations": []
}
```

- No absolute paths, raw stdout/stderr, or diagnostic messages are serialized.
- The normalized command omits absolute `--corpus` and `--out` values; it records
  `--corpus <custom>` or `--out <custom>` when overridden.
- Parity keys are formatted as `path:line:column code severity`.
- Mismatch strings use fixed reason codes and tier/status names; they never
  include raw tool output.
- `summary.ok` is true only when every mismatch and parity list is empty.
- `commit` is the short `git rev-parse --short HEAD` value, or `unknown` when
  git is unavailable.

### Report

`report.md` is rendered from the result and contains:

1. Title, date, commit, command, and run count.
2. Environment: Python, platform, machine, CPU count, and tool versions.
3. Corpus table: fixture, files checked, expected outcome, Strictr status,
   baseline failing tier, result.
4. Parity table and the missing, extra, and severity lists.
5. False passes and false positives (explicitly zero when none).
6. Cold latency table: fixture, configuration, min, p50, p95, max.
7. Method: fresh copy per run, fail-fast chain, version-probe exclusion, no
   warm-cache claim.
8. Limitations: fixture corpus only, covering syntax, lint, type, and test
   failures; no boundary/empty-input or security faults; tool crash, timeout,
   and missing-tool behavior are covered by the product test suite rather than
   this corpus; no real repositories, mutation corpus, agent loop, token count,
   or medium/large fixture; Strictr's 20-diagnostic cap; diagnostic message text
   is not compared, only finding
   identity and severity; total wall-clock timing only, without an external
   timer, tier-level breakdown, or confidence intervals; one machine and OS per
   report; a setup error aborts before a report is written, and the console
   message is the record.
9. Interpretation: what the numbers do and do not prove; all
   `docs/product/evaluation.md` targets are hypotheses, not release claims; the
   report is evidence, not a release gate.

## Failure modes

| Failure | Behavior | Test |
|---|---|---|
| A required tool is missing or unavailable | Exit 2 with stderr message; no report claiming a pass | `test_preflight_rejects_missing_tool`, `test_preflight_rejects_unavailable_tool` |
| Invalid manifest entry, duplicate name, missing path, or bad expected/compare pair | Exit 2 | `test_load_corpus_rejects_bad_entries`, `test_load_corpus_rejects_duplicate_names` |
| Empty manifest | Exit 2; no report claiming a pass | `test_load_corpus_rejects_empty_manifest`, `test_eval_empty_corpus_exits_two` |
| Non-UTF-8 manifest | Exit 2 | `test_load_corpus_rejects_non_utf8_manifest` |
| Non-slug fixture name | Exit 2 | `test_load_corpus_rejects_non_slug_name` |
| Fixture does not fail at its declared tier | Exit 2 as a stale corpus | `test_baseline_requires_declared_failure`, `test_eval_stale_corpus_exits_two` |
| Earlier tier fails unexpectedly | Exit 2 | `test_baseline_rejects_unexpected_earlier_failure` |
| Strictr emits invalid JSON | Exit 2 | `test_parse_strictr_output_rejects_invalid_json` |
| Strictr output omits a required tier | Exit 2 | `test_parse_strictr_output_requires_all_tiers` |
| Strictr or baseline times out | Exit 2 | `test_run_rejects_timeout`, `test_preflight_rejects_timeout` |
| Strictr passes a fault fixture | False pass recorded; exit 1 | `test_classify_detects_false_pass`, `test_main_returns_one_when_summary_not_ok` |
| Strictr exits 0 on a fault fixture | False pass recorded; exit 1 | `test_evaluate_counts_zero_exit_as_false_pass` |
| A later run regresses | Mismatch and false pass recorded; exit 1 | `test_evaluate_detects_later_false_pass` |
| Strictr fails a clean fixture | False positive recorded; exit 1 | `test_classify_detects_false_positive`, `test_main_returns_one_when_summary_not_ok` |
| Setup failure is raised | Exit 2 with a stderr message; stale reports cleared | `test_main_returns_two_on_evaluation_error`, `test_eval_stale_corpus_exits_two` |
| Strictr fails at the wrong tier | Mismatch recorded; exit 1 | `test_classify_detects_wrong_failing_tier` |
| Status and exit code disagree with the v1 mapping | Mismatch recorded; exit 1 | `test_classify_detects_status_exit_mismatch` |
| Later tier is not skipped with `earlier_tier_failed` | Mismatch recorded; exit 1 | `test_classify_requires_later_tiers_skipped` |
| Ruff/mypy key missing or extra | Parity difference recorded; exit 1 | `test_diff_keys_reports_missing_and_extra`, `test_eval_parity_mismatch_exits_one` |
| Ruff/mypy severity differs | Severity difference recorded; exit 1 | `test_diff_keys_reports_severity_only` |
| Pytest test ID missing or extra | Parity difference recorded; exit 1 | `test_classify_detects_missing_pytest_test`, `test_classify_detects_extra_pytest_test` |
| Pytest parity is reported | A dedicated report section lists missing/extra IDs | `test_report_includes_pytest_parity` |
| No tests collected | Baseline treats pytest exit 5 as a pass | `test_baseline_treats_no_tests_as_pass` |
| Absolute path or raw message reaches the report | Test fails; renderer only emits relative keys and display commands | `test_render_report_has_required_sections_and_relative_paths`, `test_eval_parity_mismatch_exits_one` |
| Latency statistics | min/p50/p95/max are recorded | `test_summarize_latencies_matches_nearest_rank` |

## Security and trust boundaries

- The corpus is committed, reviewed test code, not untrusted input. Running
  pytest still executes it; the harness makes no sandbox claim.
- Every run uses a fresh copy under a temporary directory; source fixtures are
  never modified.
- Subprocesses use argument lists, never a shell, and a 300-second timeout.
- The harness sends no network requests. Baseline tools may use their own
  caches, but the project copies start cold.
- The report excludes raw tool output and diagnostic messages, so a secret in a
  failure message cannot reach the committed report. Only paths, codes, test
  IDs, counts, versions, and timings are serialized.
- The harness does not import product internals and does not change trust,
  redaction, or timeout behavior.

## Test plan

| AC | Layer | Test module | Command | Status |
|---|---|---|---|---|
| AC-1 | unit, acceptance | `tests/unit/test_eval_harness.py`, `tests/unit/test_eval_failure_modes.py`, `tests/acceptance/test_eval_run.py`, `tests/acceptance/test_eval_mismatch.py` | `uv run pytest tests/unit/test_eval_harness.py tests/unit/test_eval_failure_modes.py tests/acceptance/test_eval_run.py tests/acceptance/test_eval_mismatch.py -q` | pass |
| AC-2 | unit, acceptance | `tests/unit/test_eval_harness.py`, `tests/unit/test_eval_failure_modes.py`, `tests/acceptance/test_eval_mismatch.py` | same command | pass |
| AC-3 | unit, acceptance | `tests/unit/test_eval_harness.py`, `tests/acceptance/test_eval_run.py` | same command | pass |
| AC-4 | unit, acceptance | `tests/unit/test_eval_harness.py`, `tests/unit/test_eval_failure_modes.py`, `tests/acceptance/test_eval_run.py`, `tests/acceptance/test_eval_mismatch.py` | same command | pass |
| AC-5 | unit | `tests/unit/test_eval_harness.py` | same command | pass |
| AC-6 | unit, acceptance | `tests/unit/test_eval_harness.py`, `tests/acceptance/test_eval_run.py`, `tests/acceptance/test_eval_mismatch.py` | same command | pass |

The Phase 5 audit found the subprocess setup-failure paths and the end-to-end
exit-1 wiring untested. Phase 4 failure-mode coverage now lives in
`tests/unit/test_eval_failure_modes.py` and
`tests/acceptance/test_eval_mismatch.py`; the frozen tests at `caf5326` were not
edited.

The final pre-archive audit added empty and non-UTF-8 manifest rejection,
all-tier validation, every-run parity and false-pass checks, stale-report
clearing, and separate pytest parity reporting, with tests. The frozen tests
remain unchanged.

The acceptance smoke test writes a three-entry manifest (`clean`, `ruff-error`,
and `test-failure`) with absolute paths to the repository fixtures, runs the
harness with `--runs 1` and `--out tmp_path`, and asserts exit 0, both report
files, and the expected sections. It does not run the full corpus and does not
assert timings.

Every new test module declares `pytestmark = pytest.mark.spec("005")`, and every
AC test carries `@pytest.mark.ac("AC-n")` so `build/ac-tests.json` can prove
coverage.

## Tasks

- [x] T-1: Add the corpus manifest, the `eval-small` fixture, `scripts/__init__.py`,
  annotated `scripts/evaluate.py` stubs, and the frozen unit and acceptance
  tests — verify:
  `uv run pytest tests/unit/test_eval_harness.py tests/acceptance/test_eval_run.py -q`
  (expected: `NotImplementedError`, not import errors); `uv run mypy` and
  `uv run ruff check .` pass — AC: AC-1..AC-6
- [x] T-2: Implement corpus loading, preflight, fresh-copy execution, static and
  pytest normalization, parity diffing, and status/false-pass classification —
  verify: `uv run pytest tests/unit/test_eval_harness.py -q` — AC: AC-1..AC-4
- [x] T-3: Implement latency aggregation, result JSON, Markdown rendering, and
  exit-code mapping — verify: `uv run pytest tests/unit/test_eval_harness.py -q`
  — AC: AC-5, AC-6
- [x] T-4: Run the acceptance smoke test against the real harness — verify:
  `uv run pytest tests/acceptance/test_eval_run.py -q` — AC: AC-1, AC-3, AC-4,
  AC-6
- [x] T-5: Run the full 20-run evaluation
  (`uv run python scripts/evaluate.py --runs 20`; record its exit code and any
  finding), commit `docs/product/evaluations/005-parity-latency-baseline.md`,
  update `docs/product/evaluation.md` and `CHANGELOG.md`, and run the full gate
  — verify: `uv run ruff format --check .`, `uv run ruff check .`,
  `uv run mypy`, `uv run pytest -q` — AC: AC-5, AC-6
- [x] T-6: Phase 5 read-only audit, collect-only, traceability, and PR readiness
  — verify: the full gate plus
  `uv run pytest --collect-only -q` and the traceability command from
  `docs/repo-setup.md` — AC: AC-1..AC-6

## Task briefs

| Task | Stubs/tests (Phase 2) | Implementation/docs (Phase 3/4) | Verify | ACs |
|---|---|---|---|---|
| T-1 | `tests/fixtures/eval/corpus.json`, `tests/fixtures/projects/eval-small/`, `tests/unit/test_eval_harness.py`, `tests/acceptance/test_eval_run.py`, stubs in `scripts/evaluate.py` | None in Phase 2 | `uv run pytest tests/unit/test_eval_harness.py tests/acceptance/test_eval_run.py -q` | AC-1..AC-6 |
| T-2 | None (frozen) | Corpus/preflight/run/normalize/parity/classify in `scripts/evaluate.py` | `uv run pytest tests/unit/test_eval_harness.py -q` | AC-1..AC-4 |
| T-3 | None (frozen) | Latency/report/output/exit codes in `scripts/evaluate.py` | `uv run pytest tests/unit/test_eval_harness.py -q` | AC-5, AC-6 |
| T-4 | None (frozen) | Fix only harness integration defects; no product change | `uv run pytest tests/acceptance/test_eval_run.py -q` | AC-1, AC-3, AC-4, AC-6 |
| T-5 | None | Report, `docs/product/evaluation.md`, `CHANGELOG.md`; record the evaluation exit code | Full gate; the 20-run evaluation is evidence | AC-5, AC-6 |
| T-6 | None | Closeout bookkeeping only | Full gate, collect-only, traceability | AC-1..AC-6 |

## Public functions for Phase 2 stubs

`scripts/evaluate.py` exports these names; the tests load the module as
`scripts.evaluate` after adding the repository root to `sys.path`.

```python
type StaticKey = tuple[str, int, int, str, str]


class EvaluationError(RuntimeError): ...


@dataclass(frozen=True, slots=True)
class CorpusEntry:
    name: str
    path: Path
    expected: str
    compare: str


@dataclass(frozen=True, slots=True)
class CommandResult:
    command: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str
    duration_ms: int


@dataclass(frozen=True, slots=True)
class StrictrResult:
    status: str
    exit_code: int
    files_checked: int
    tiers: dict[str, dict[str, Any]]
    duration_ms: int


@dataclass(frozen=True, slots=True)
class BaselineResult:
    failing_tier: str | None
    commands: tuple[CommandResult, ...]
    static_keys: tuple[StaticKey, ...]
    failing_tests: frozenset[str]
    duration_ms: int


def load_corpus(path: Path) -> tuple[CorpusEntry, ...]: ...
def preflight() -> dict[str, str]: ...
def copy_fixture(source: Path, destination: Path) -> None: ...
def parse_strictr_output(stdout: str, exit_code: int) -> StrictrResult: ...
def run_strictr(project: Path) -> StrictrResult: ...
def run_baseline(entry: CorpusEntry, project: Path, junit_path: Path) -> BaselineResult: ...
def normalize_strictr_static(result: StrictrResult, tier: str) -> tuple[StaticKey, ...]: ...
def normalize_ruff(stdout: str, root: Path) -> tuple[StaticKey, ...]: ...
def normalize_mypy(stdout: str, root: Path) -> tuple[StaticKey, ...]: ...
def normalize_pytest_junit(xml_path: Path, root: Path) -> frozenset[str]: ...
def diff_keys(
    expected: Iterable[StaticKey], actual: Iterable[StaticKey]
) -> dict[str, list[str]]: ...
def classify(
    entry: CorpusEntry, strictr: StrictrResult, baseline: BaselineResult
) -> tuple[str, ...]: ...
def summarize_latencies(values: Sequence[int]) -> dict[str, int]: ...
def render_report(result: dict[str, Any]) -> str: ...
def evaluate(corpus: tuple[CorpusEntry, ...], runs: int) -> dict[str, Any]: ...
def write_outputs(result: dict[str, Any], out_dir: Path) -> None: ...
def main(argv: Sequence[str] | None = None) -> int: ...
```

The implementation may add private helpers, but it must not change these
signatures in Phase 3 without a spec/blueprint revision.

## Phase protocol

Follow `docs/sdd-workflow.md`.

- At Phase 1 approval, update the `README.md` status line and, with explicit
  owner approval, the `AGENTS.md` current-phase line. Do not touch any other
  part of those files.
- Phase 2 writes and freezes the tests at a commit. The stubs must type-check and
  lint; the tests must fail on `NotImplementedError`, not an import error.
- Phase 3 implements against the frozen tests and does not edit them.
- Phase 4 runs the acceptance test and the full evaluation, updates docs, and
  records any real finding. A product defect is not fixed in this spec.
- The 20-run evaluation is evidence, not a repository gate. Record its exit code
  in `progress.md` and the report; the full `pytest` gate is separate and must
  pass. A non-zero evaluation result is a product finding, not a harness task
  failure.
- Mark a task checkbox only after its exact verification command passes.

## Rollback

Delete the `005` branch. All changes are new files plus status, changelog, and
report documentation updates; no product code, schema, data, or persisted state
changes. If a committed report is wrong, replace it with a corrected run and
note the previous commit in the report.

## Open technical questions

Resolved at Phase 1 approval, 2026-12-01:

- [x] Corpus scope: existing fault fixtures plus one 10-file fixture; defer
      medium, large, real-repository, mutation, and agent-loop corpora.
- [x] Output location: commit only the Markdown report; keep JSON in `build/`.
- [x] Cold definition: fresh copy per run; project-local caches cold; version
      probes excluded from the baseline chain.
- [x] Verdict behavior: exit 1 on a real difference and record it.
- [x] Baseline policy: fail-fast chain with the same tier order as Strictr.

Resolved technical decisions in this blueprint:

- The harness lives in `scripts/evaluate.py` with an empty `scripts/__init__.py`
  so tests can import it; no product module imports.
- The new fixture lives under `tests/fixtures/projects/eval-small` so the
  existing pytest and ruff exclusions apply without touching configuration.
- The independent JUnit parser requires `file` and builds
  `path::[class::]name`; it does not guess a path from `classname`.

## Retrospective

What worked: freezing the contract tests, running a one-pass full-corpus check
before the 20-run measurement, and using a fresh read-only audit before merge.
What did not: the first audit found an empty-corpus false green and checks that
covered only run 0; the blueprint also named failure-mode tests before they
existed. One change: keep the failure-mode table and test node IDs in lockstep,
and probe empty and invalid inputs before declaring the harness ready.
