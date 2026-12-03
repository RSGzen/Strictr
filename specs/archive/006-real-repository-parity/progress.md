# Progress: Real-repository differential parity

- Phase: Complete (merged and archived)
- Spec: 006
- Branch: docs/006-archive (archive PR); feature branch merged at `39c5820`
  (PR #18) and deleted on origin
- PR: #18 https://github.com/RSGzen/Strictr/pull/18 (merged)
- Archive branch: docs/006-archive; archive PR pending owner review
- Last gate: archive branch at `2dedd5a`: 503 passed, 8 skipped, 511 collected,
  traceability ok
- Frozen tests: `tests/unit/test_static_only.py`,
  `tests/acceptance/test_no_tests.py`, `tests/unit/test_eval_repos.py`,
  `tests/unit/test_eval_repo_failure_modes.py`,
  `tests/acceptance/test_eval_repo_smoke.py`; semantic freeze `6b47887`,
  format-only reformat at `21cbffb`; Phase 5 test-freeze addendum at `9165e7a`;
  second-re-audit additions at `a03b80d`. The owner approved the addendum and
  the Poetry seed fixture correction on 2026-12-03.
- Next command: merge the archive PR.
- Spec changes: revision 1.2 archives the spec after PR #18; revision 1.1
  records the Phase 5 remediation.
- Open items: no active spec. Follow-ups: Windows real-repository subset,
  containerized Tier 2 real-suite parity, agent-loop benchmark, mypy plugin and
  100k-LOC corpus expansion, and the latent Strictr message-root normalization.

## Phase 5 audit and remediation

The fresh read-only audit found four blockers and several coverage gaps. The
owner approved a test-freeze addendum, confirmed the Poetry seed fixture
correction, chose exit 2 for seed count mismatches, and approved the AC-7
implementation.

Fixed:

- AC-7 now records Tier 1 durations from the Strictr envelope and baseline
  commands, separately measures setup version-probe time, and records run
  timeouts/errors in the report instead of dropping the run.
- `diff_findings` no longer flags equal duplicate counts as a difference.
- Seed count mismatches now record a stale-corpus error and exit 2, matching
  the revised AC-6.
- Error recording writes a report for setup, corpus, timeout, and run errors;
  `main` exits 2 when any error is recorded.
- Added failure-mode tests for clean baseline findings, clean false positives,
  seeded false passes, wrong seed tiers, count mismatches, timeouts, tier/probe
  latency, absolute-path report sanitization, dirty local worktrees, offline
  environment cache misses, and tool-version mismatches.
- Added AC-1 acceptance coverage for static failure, `--type-checker none`,
  human-output skip wording, and missing-checker exit 2.
- Documented `--no-tests` in the contract and README.
- Expanded report limitations and added seed path, cache status, tier latency,
  probe timing, and errors to the report.
- `--offline` now requires a cached environment and skips uv network work.
- Git entries validate declared paths after acquisition.
- A second re-audit found two remaining AC gaps; both are now fixed:
  - The seeded comparison uses the contract-sorted first 20, and
    `compare_truncation` counts first-20 parity differences in its mismatches.
  - The report states that a Windows subset is a follow-up.
- Additional hardening: acquisition copy/extraction failures become
  `EvaluationError`; raw messages normalize the source root to `<root>`;
  latency tables report actual sample counts; setup errors no longer include raw
  stderr; stale spec/blueprint status text is corrected.
- Added tests for shuffled 25-finding truncation, Windows follow-up report
  content, root-path message normalization, copy failure, and bad archive.
  The 006 suite is now 65 passing tests.

The full corpus was rerun at `a03b80d`; the report includes tier latency, probe
timing, errors, actual sample counts, and the Windows follow-up. The final
Phase 5 audit returned READY at `7b15664`; the report and docs commit is
`7b15664`. Remaining: push/PR, Linux and Windows CI, merge, and archive.

## Phase 4 verification

- Report: `docs/product/evaluations/006-real-repository-parity.md`.
- Command: `python scripts/evaluate_repos.py --runs 10` under Linux/WSL.
- Corpus: seven pinned entries; project environments use Python 3.12.
- Summary: 7 entries, 0 errors, 0 false passes, 0 false positives, 0 parity
  differences, 0 truncation differences, `ok: true`.
- Clean runs: all seven entries pass; Tier 2 is `skipped/disabled_by_user`.
- Seeded runs: all seven fail at the expected tier; missing, extra, severity,
  message, and duplicate differences are zero.
- Truncation: `strictr-truncation` reports 25 raw findings, emits 20,
  `truncated: true`, `total_diagnostics: 25`.
- Latency: recorded per entry with N=10, including Tier 0/1 durations and setup
  probe time. Strictr is slower than the raw chain on every entry. The report
  states the probe asymmetry and does not make a speed claim.
- Platform: Linux/WSL, harness Python 3.14.4, project environments Python
  3.12.16.
- Full gate at `a03b80d`: `ruff format --check` 124 files, `ruff check` clean,
  `mypy` 32 files clean, `pytest` 503 passed and 8 skipped.
- The report is generated from measured commit `a03b80d`; the docs/report commit
  follows after regeneration.

## Phase 3 verification

- `uv run pytest tests/unit/test_static_only.py tests/acceptance/test_no_tests.py -q`
  -> 7 passed.
- `uv run pytest tests/unit/test_eval_repos.py tests/unit/test_eval_repo_failure_modes.py -q`
  -> 35 passed.
- `uv run pytest tests/unit/test_eval_repos.py tests/acceptance/test_eval_repo_smoke.py -q`
  -> 28 passed.
- All 006 tests: 43 passed.
- Full suite: 481 passed, 8 skipped.
- `uv run ruff format --check .`: 123 files already formatted.
- `uv run ruff check .`: all checks passed.
- `uv run mypy`: success, 32 source files.
- The four frozen test files were reformatted at `21cbffb` with owner
  approval. The change was format-only: quote style, line wrapping, and
  redundant parentheses. No assertion, fixture, marker, or behavior changed.

Real-entry previews on Windows also passed with `--runs 1`:

- Starlette: git download, lockfile, clean pass, mypy seed, parity zero.
- HTTPX: requirements install, clean pass, ruff seed, parity zero.
- Poetry: editable plus dependency groups, clean pass, ruff seed, parity zero.
- Strictr self and truncation: clean pass; 25 raw findings, 20 emitted,
  truncation metadata correct.

The acceptance smoke and previews use `--runs 1`. The final Phase 4 report must
use at least 5 runs; the CLI accepts 1 for smoke runs and records the lower
count as a limitation.

## Phase 2 verification

- `uv run mypy`: success, 32 source files.
- `uv run ruff check .`: all checks passed.
- Existing suite excluding 006 tests: 438 passed, 8 skipped.
- Phase 2 target tests failed for the expected disabled-path and
  `NotImplementedError` reasons before implementation.
- AC map: 43 collected 006 tests; AC-1..AC-8 all have tagged tests.

## Phase 1 spike

Run on 2026-12-02 on Windows and Linux/WSL Ubuntu 26.04, raw ruff/mypy only.
Temporary clones and venvs are under `build/eval/cache/006/spike/`; nothing was
committed.

| Candidate | Result | Decision |
|---|---|---|
| Strictr self | ruff 0, mypy 0 on Windows and Linux | include, local |
| Click `08b803c` | Linux clean; Windows 7 mypy findings | include, Linux only |
| Flask `49943b5` | Linux clean; Windows 3 mypy findings | include, Linux only |
| HTTPX `e347fb5` | clean with full `requirements.txt` and `mypy httpx tests` on Windows and Linux | include |
| Starlette `3b1f01e` | clean on Windows and Linux | include |
| Poetry `3cc663a` | clean on Windows and Linux | include |
| pytest `9.2.0` / HEAD | ruff clean; full mypy 3 findings | reject |
| Typer | ruff clean; Windows mypy 3 findings | reject |
| Black | ruff not used and reports findings; mypy misses blackd deps | reject |
| pydantic-settings | mypy misses optional cloud-provider stubs | reject |
| sympy | GitHub reports `NOASSERTION` | reject |
| pydantic, pandas, scikit-learn | large or heavy setup | defer |

Measured sizes: Click 10,394 LOC / 17 files; Flask 7,608 / 24; HTTPX 7,448 / 23;
Starlette 5,890 / 36; Poetry 21,902 / 193. All entries are Python 3.12.

Tool versions came from the repositories, not one global set: Click
ruff 0.15.9 / mypy 1.20.0 (`uv.lock`); Flask 0.16.0 / 2.3.0 (`uv.lock`); HTTPX
0.12.11 / 1.17.1 (`requirements.txt`); Starlette 0.17.2 / 2.4.0 (`uv.lock`);
Poetry 0.17.5 / 2.4.1 (`pre-commit` plus `poetry.lock`); Strictr 0.17.5 / 2.4.1
(`uv.lock`). Raw ruff/mypy were zero on the declared Linux paths for every
selected entry.

Key findings:

- CI status is not enough. Pytest 9.2.0 and HEAD, and several latest commits,
  have latent full-run mypy findings because pre-commit checks only changed
  files.
- Runtime-only installs are not enough. HTTPX needed its full requirements
  including test/stub dependencies; pydantic-settings needed optional provider
  stubs.
- Platform matters. Click and Flask are Linux-clean but have Windows-only mypy
  findings. The first report is Linux; HTTPX, Starlette, Poetry, and Strictr form
  a Windows-clean subset for a follow-up.
- Test paths are safe when `--no-tests` is used. HTTPX checks `httpx tests`;
  Poetry checks `src tests`; both are statically analyzed but never executed.

## Phase log

- 2026-12-02: Drafted the spec, blueprint, and progress. No product code, tests,
  fixtures, or configuration changed. The draft includes the `--no-tests`
  prerequisite and the real-repository parity corpus.
- 2026-12-02: Owner approved including `--no-tests` in 006.
- 2026-12-02: Ran the Phase 1 spike on Windows and Linux. Selected seven entries
  (Strictr self, Strictr truncation, Click, Flask, HTTPX, Starlette, Poetry) and
  recorded the rejected candidates. Updated the spec/blueprint to use
  per-repository tool versions, full raw-run clean baselines, test paths under
  `--no-tests`, and a Linux-first report.
- 2026-12-02: Phase 1 approved; README status updated. Phase 2 added the
  `--no-tests` plumbing and stubs, the repository manifest and seeds, and 43
  frozen tests. Mypy and ruff pass; existing tests pass; the new tests fail for
  the expected disabled-path and `NotImplementedError` reasons. Frozen at
  `6b47887`.
- 2026-12-02: Phase 3 implemented the `PytestTier` skip and the repository
  harness: manifest validation, acquisition, cache, environments, clean and
  seeded execution, normalization, multiset parity, truncation, latency,
  reports, and exit codes. All 43 frozen tests pass; full suite 481 passed,
  8 skipped; mypy and ruff pass.
- 2026-12-02: Ran real-entry previews on Windows for Starlette, HTTPX, Poetry,
  and Strictr self/truncation; all passed with parity zero. Fixed a Poetry seed
  that produced two findings under its required-import rule, fixed relative
  raw-tool path normalization, and added the script entry point.
- 2026-12-02: The format gate found four frozen test files that were not
  formatted at the Phase 2 freeze. The owner approved a format-only change;
  reformatted them at `21cbffb` with no assertion or behavior change. Full gate
  passed: 123 formatted, ruff clean, mypy clean, 481 passed / 8 skipped.
- 2026-12-02: Ran the full seven-entry Linux/WSL evaluation with `--runs 10`.
  All clean runs passed; all seeded runs failed at the expected tier; zero
  parity, false-pass, false-positive, and truncation differences. The 25-finding
  seed emitted 20 with explicit truncation metadata. Added
  `docs/product/evaluations/006-real-repository-parity.md`, updated the
  evaluation plan and changelog, enhanced the report renderer, and passed the
  full gate at `1ada6dc`.
- 2026-12-03: Phase 5 audit found AC-7 coverage gaps, equal-duplicate false
  positives, an AC-6 exit-code conflict, and missing failure-mode tests. The
  owner approved the test-freeze addendum, the Poetry fixture correction, exit 2
  for seed count mismatches, and AC-7 tier/probe/timeout implementation.
  Remediation is implemented; 60 006 tests pass and the full suite passes 498.
- 2026-12-03: Reran the full seven-entry Linux/WSL corpus at `9165e7a`. Summary:
  7 entries, 0 errors, 0 false passes, 0 false positives, 0 parity and 0
  truncation differences. The report now records Tier 0/1 durations, setup probe
  time, seed paths, cache status, errors, and expanded limitations.
- 2026-12-03: A second read-only re-audit found the seeded comparison still
  used raw-order findings for the first 20, and the report still omitted the
  Windows-follow-up sentence. Fixed both, wrapped copy/archive failures as
  `EvaluationError`, normalized root paths inside messages, exposed actual
  latency sample counts, removed raw stderr from setup errors, and corrected
  stale status text. 65 006 tests pass; full suite 503 passed, 8 skipped.
- 2026-12-03: Reran the full seven-entry Linux/WSL corpus at `a03b80d`.
  Summary: 7 entries, 0 errors, 0 false passes, 0 false positives, 0 parity and
  0 truncation differences. The report includes tier latency, probe timing,
  actual sample counts, and the Windows follow-up.
- 2026-12-03: Final read-only Phase 5 audit returned READY with no blockers or
  majors. Full gate at `7b15664`: 503 passed, 8 skipped, 511 collected,
  traceability ok. Minor stale progress text corrected before push/PR.
- 2026-12-03: PR #18 merged as `39c5820`; local `main` fast-forwarded and the
  remote feature branch deleted. Created `docs/006-archive`, moved the spec to
  `specs/archive/006-real-repository-parity/`, set status `done`, recorded the
  retrospective, and updated README/AGENTS/evaluation/changelog. Archive branch
  gate at `2dedd5a`: 503 passed, 8 skipped, 511 collected, traceability ok.
  Archive PR pending owner review.
