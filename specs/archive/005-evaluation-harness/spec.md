---
id: "005"
title: "Evaluation harness and first parity baseline"
status: done
owner: "Ge Rui Sen"
created: 2026-12-01
updated: 2026-12-02
branch: "test/005-evaluation-harness"
---

# Evaluation harness and first parity baseline

## Context

Specs `003-check-command` and `004-verification-hardening` delivered and hardened
the v0.1 `strictr check` command. The feature set is complete, but
`docs/product/evaluation.md` still records that no measurements have been run,
and `003` deferred "performance measurements against the evaluation plan" to a
later spec. The product's success and kill criteria depend on evidence for
parity, false passes, and cold latency. Release, optimization, MCP, and later
features would otherwise rest on unmeasured claims.

This spec builds the smallest executable evaluation slice: an offline harness
that runs the public CLI and the raw tool chain over a small committed corpus,
compares findings, checks for false passes, measures cold latency, and writes a
report. It does not add product behavior and it does not make a release
decision.

## Goals

- Provide one manual command that evaluates a committed corpus and writes both a
  machine-readable result and a Markdown report.
- Compare Strictr with the raw tools on equivalent fresh copies of the same
  fixtures: ruff, mypy, and pytest findings, plus the failing tier.
- Detect false passes on the fault fixtures and false positives on the clean
  fixtures.
- Record cold wall-clock latency for Strictr and the raw fail-fast chain, with
  p50 and p95 over at least 20 runs by default.
- Produce the first report in the format defined by
  `docs/product/evaluation.md`, with explicit limitations and no claims beyond
  the measured corpus.
- Leave `src/`, the CLI, the verification contract, and the v1 schema unchanged.

## Non-goals

- No mutation testing, fault-injection tool, or new development dependency.
- No agent-loop, token, repair-efficiency, or model benchmark; no LLM calls.
- No real-repository corpus, no medium or large fixture (100 or 1,000 files),
  and no warm, daemon, cache, or concurrency measurement.
- No CI evaluation job; the full harness is run manually, as
  `docs/repo-setup.md` already requires for benchmark and evaluation jobs. Only
  the small acceptance tests run in the normal test suite.
- No product fix for a defect the evaluation finds. A parity defect or false
  pass is recorded in the report and becomes a follow-up spec; it is not fixed
  by changing product code in `005`.
- No new CLI flag, contract field, schema version, status, or exit code in
  `strictr`.
- No SARIF, MCP, SDK, test selection, sandbox, telemetry, or coverage gate.
- No release, version bump, or publish step.
- No architecture or ADR change. `README.md` and `AGENTS.md` get only their
  current-phase status lines updated; `AGENTS.md` requires explicit owner
  approval.

## Scenarios

1. The owner runs `uv run python scripts/evaluate.py --runs 20`. The harness
   loads the corpus manifest, preflights Strictr and the baseline tools, and
   evaluates every fixture on fresh temporary copies.
2. The `ruff-error` fixture fails at `tier1-ruff`. Strictr's normalized ruff
   findings match raw `ruff check --output-format=json`; the report records no
   difference and no false pass.
3. The `type-error` fixture passes ruff and fails `tier1-types`. Strictr's
   normalized mypy findings match raw mypy JSON; pytest is skipped with
   `earlier_tier_failed`.
4. The `test-failure` fixture fails `tier2-pytest`. Strictr's failing test node
   IDs match the raw pytest JUnit XML; the report records no missing test.
5. The `clean` and `eval-small` fixtures pass every tier. The report records no
   diagnostics and the measured cold latency for both configurations.
6. A simulated Strictr `pass` on a fault fixture is recorded as a false pass and
   the harness exits 1; a simulated `fail` on a clean fixture is recorded as a
   false positive.
7. A required tool is missing or a fixture no longer fails at its declared tier.
   The harness exits 2 with a message on stderr and does not write a report that
   claims a pass.

## Acceptance criteria

- **AC-1:** WHEN the harness starts, it SHALL load
  `tests/fixtures/eval/corpus.json`, validate each entry's `name`, `path`,
  `expected`, and `compare` fields, preflight Strictr and the required baseline
  tools, and copy each fixture into a fresh temporary directory for each
  Strictr and baseline run. For each measured run it SHALL invoke Strictr only
  as `python -m strictr check --json` from the copy; the preflight may use
  `--version`. It SHALL write only inside the requested output directory and
  temporary directories. IF the manifest is
  invalid, a required tool is unavailable, Strictr emits invalid JSON, a
  subprocess times out, or a fixture does not fail at its declared tier, THEN
  the harness SHALL exit 2 with an actionable message and SHALL NOT write a
  report that claims a pass.
- **AC-2:** WHEN a corpus entry declares `compare: "ruff"` or
  `compare: "mypy"`, the harness SHALL normalize Strictr's diagnostics for that
  tier and the raw tool output to root-relative POSIX
  `(path, line, column, code, severity)` keys and SHALL record missing, extra,
  and severity-differing findings. Any difference SHALL make the run exit 1.
- **AC-3:** WHEN a corpus entry declares `compare: "pytest"`, the harness SHALL
  run raw pytest with a JUnit XML file outside the fixture, independently
  extract failing test node IDs, and compare them with Strictr's
  `tier2-pytest` diagnostic `test` values. A missing or extra failing test ID
  SHALL make the run exit 1.
- **AC-4:** WHEN a corpus entry declares `expected: "pass"`, the harness SHALL
  record a Strictr `fail` as a false positive and a Strictr `partial`, `error`,
  or diagnostic on a passing fixture as a mismatch. WHEN an entry declares an
  expected failing tier, a Strictr `pass` or exit 0 SHALL be a false pass, and a
  wrong failing tier, a later tier that is not skipped with
  `earlier_tier_failed`, a `partial`/`error` status, or a status and exit code
  that disagree with the v1 mapping SHALL be a mismatch. False passes, false
  positives, and mismatches SHALL be recorded per fixture and SHALL make the run
  exit 1.
- **AC-5:** WHEN the harness runs with `--runs N` (default 20), it SHALL measure
  wall-clock milliseconds for each Strictr run and each fail-fast raw baseline
  chain run on fresh copies and SHALL report min, p50, p95, and max for each
  fixture and configuration. It SHALL record the Python version, platform,
  machine, CPU count, tool versions, fixture names, run count, and normalized
  harness command. It SHALL
  define cold as "fresh project copy per run; project-local caches are cold" and
  SHALL make no warm-cache claim.
- **AC-6:** The harness SHALL write `report.json` and `report.md` to the output
  directory (`build/eval/005/` by default) and SHALL exit 0 when the evaluation
  completes with no parity or status mismatch, 1 when at least one mismatch is
  recorded, and 2 on a setup failure. The Markdown report SHALL include the
  commit, normalized command, environment, corpus and expected outcomes, parity
  results, false-pass and false-positive results, latency table, cold-run
  method, limitations, and an interpretation that labels
  `docs/product/evaluation.md` targets as hypotheses and limits claims to the
  measured corpus. The Markdown and JSON SHALL contain no absolute paths,
  secrets, or raw tool logs; the JSON SHALL carry `schema_version: "1"`.

## Constraints

- Python 3.12 or newer; the harness runs on Windows and Linux.
- No new runtime or development dependency. The harness uses the standard
  library and the tools already required by the project.
- The harness lives in `scripts/evaluate.py` as repository tooling, not in the
  installed package, and does not import `strictr` modules.
- The harness invokes Strictr only through the public CLI; it does not import
  product modules. Baseline commands mirror the tier commands: `ruff check
  --output-format=json --no-fix -- .`, `python -m mypy --output=json -- .`, and
  `python -m pytest -q -o junit_family=xunit1 --junitxml=<temp>`.
- The corpus uses the existing `clean`, `syntax-error`, `ruff-error`,
  `type-error`, and `test-failure` fixtures plus one new `eval-small` fixture
  with 10 Python files and 3 tests. No medium or large fixture is added.
- The manifest lives at `tests/fixtures/eval/corpus.json`; the new fixture lives
  under `tests/fixtures/projects/eval-small` so the existing pytest and ruff
  exclusions apply.
- Each subprocess is bounded by a 300-second timeout. A timeout or non-tool
  failure is a setup error (exit 2), never a pass.
- Fixtures are trusted, committed test data. The harness runs them locally with
  no sandbox claim and no network access.
- Source fixtures are never modified; every run works on a fresh copy. The raw
  JSON result stays in `build/` (git-ignored); only the Markdown report is
  committed.
- The full repository gate remains `uv run ruff format --check .`,
  `uv run ruff check .`, `uv run mypy`, and `uv run pytest -q`.
- If the evaluation finds a parity defect, false pass, or false positive, record
  it and stop. Do not change `src/` in `005`.

## Open questions

- [x] Corpus scope: the existing fault fixtures plus the 10-file `eval-small`
      fixture; medium, large, real-repository, mutation, and agent-loop corpora
      are deferred to later specs — approved by owner, 2026-12-01.
- [x] Output location: commit only
      `docs/product/evaluations/005-parity-latency-baseline.md`; keep
      `report.json` in git-ignored `build/eval/005/` — approved by owner,
      2026-12-01.
- [x] Cold definition: fresh project copy per run, project-local caches cold,
      OS and interpreter caches warm; version probes excluded from the baseline
      chain — approved by owner, 2026-12-01.
- [x] Verdict behavior: exit 1 on a real difference and record it in
      `progress.md` and the report, even when the finding belongs to the product
      rather than the harness — approved by owner, 2026-12-01.
- [x] Baseline policy: the same fail-fast tier order as Strictr so the
      comparison is policy-for-policy; the definition is reported — approved by
      owner, 2026-12-01.

## Revision log

| Date | Version | Change | Author |
|---|---|---|---|
| 2026-12-01 | 0.1 | Initial draft for the post-`004` evaluation slice | Ge Rui Sen |
| 2026-12-01 | 1.0 | Phase 1 approved; corpus, output, cold, verdict, and baseline decisions resolved | Ge Rui Sen |
| 2026-12-02 | 1.1 | Clarified that the small acceptance tests run in CI; no AC or scope change | Ge Rui Sen |
| 2026-12-02 | 1.2 | Archived after PR #16 merged at `54e9946`; recorded the final audit and report | Ge Rui Sen |
