---
id: "006"
title: "Real-repository differential parity"
status: done
owner: "Ge Rui Sen"
created: 2026-12-02
updated: 2026-12-03
branch: "feat/006-real-repository-parity"
---

# Real-repository differential parity

## Context

Spec `005-evaluation-harness` built a manual harness and measured parity on six
committed fixtures. Its report explicitly limits the result to that corpus: no
real repositories, no real tool configuration, no dependencies, no scale, and no
truncation. The product's parity claim is about existing Python repositories with
their existing configuration, so fixture evidence is not sufficient.

Industry practice for analyzer and wrapper evaluation is differential testing on
pinned real repositories. `mypy_primer`, Ruff ecosystem checks, and the Pylint
primer run a tool on a fixed checkout with the project's own configuration and
compare normalized diagnostics. The closest agent benchmarks measure repair
outcomes, not tool fidelity, so they are not a substitute. Spec `006` adds the
real-repository static layer (Tier 0, ruff, mypy) and reports the evidence. The
agent-loop benchmark is spec `007`; real-suite Tier 2 parity is a later,
containerized spec.

A prerequisite surfaced during drafting. `PytestTier` always runs the full
pytest suite from the repository root; command targets do not narrow it. Any
real repository with tests would therefore execute its suite under Strictr, even
when the evaluation only wants static tiers. That is slow, flaky, and arbitrary
third-party code execution. This spec adds an explicit `--no-tests` skip so a
static-only check is possible and honest. The contract already treats a
user-disabled check as `skipped` with `skipped_reason: "disabled_by_user"` and a
deliberate reduction of scope. The default remains full tests.

Phase 1 ran a spike on candidate repositories. Three findings changed the
corpus design:

- A full raw ruff/mypy run is not always clean at a project's latest commit,
  even when CI is green. Several projects run mypy only on changed files through
  pre-commit, so latent full-run findings remain. The corpus uses commits
  verified clean by a full raw run on the report platform, not CI status alone.
- Tool versions must come from each repository's own lockfile, pre-commit
  config, or requirements file. A single global ruff/mypy version is not parity.
- Some repositories have platform-specific mypy results. Click and Flask are
  clean on Linux but have findings on Windows; pytest has latent full-run
  findings on both. The first report runs on Linux. HTTPX, Starlette, Poetry,
  and Strictr are also clean on Windows and form a future Windows subset.

## Goals

- Add an additive `strictr check --no-tests` flag that never probes or invokes
  pytest, records the Tier 2 skip with `disabled_by_user`, and does not turn a
  passing static run into `partial`.
- Extend the manual evaluation tooling with a real-repository mode that loads a
  committed manifest of pinned repositories and evaluates them alongside the
  existing fixtures.
- Run Strictr and the raw baseline in the same project environment: same Python,
  repository-pinned tool versions, configuration, and paths.
- Use each repository's own pinned ruff and mypy versions, sourced from its
  lockfile, pre-commit config, or requirements file.
- Allow test paths in the static scope because `--no-tests` prevents execution;
  the harness must never invoke pytest.
- Compare normalized static findings as multisets, including messages and
  duplicate findings, and handle the 20-diagnostic cap explicitly.
- Use a clean baseline plus seeded ruff and mypy faults to test false positives
  and detection/parity on real code and configuration.
- Record cold latency, version-probe behaviour, platform, and provenance; keep
  claims limited to the measured corpus.

## Non-goals

- No pytest execution on third-party repositories. `--no-tests` is a full skip,
  not test selection. Tier 2 real-suite parity and full-check latency are a
  later, containerized spec.
- No mutation corpus, agent loop, model calls, or token counting. The agent loop
  is spec `007`.
- No Windows real-repository report in this slice. The first report is Linux; a
  Windows subset is a follow-up.
- No mypy plugin case in the initial corpus. Per-file-ignore configuration
  provides the config-diversity case; a plugin case is a follow-up.
- No 1,000-file or 100k-LOC repository in the initial corpus. Poetry is the
  large entry by file count and dependency complexity; a larger repository is a
  later corpus expansion.
- No product fix for a defect the evaluation finds. Record it and stop. The only
  product change in this spec is the explicit `--no-tests` skip.
- No change to the default full-test behaviour.
- No new contract field, schema version, status, or exit code. `--no-tests`
  reuses the existing `disabled_by_user` skip.
- No CI evaluation job; the real-repository run is manual and network-dependent
  only during acquisition.
- No warm sessions, caching, daemons, concurrency, or test selection.
- No release, version bump, or publish step.
- No architecture or ADR change. `README.md`, `AGENTS.md`, `CHANGELOG.md`,
  `docs/product/evaluation.md`, and the contract prose get status and
  documentation updates only; the contract schema does not change. `AGENTS.md`
  requires explicit owner approval.

## Corpus

The Phase 1 spike verified these entries with a full raw ruff/mypy run on Linux
(Python 3.12) unless noted. They are the initial corpus; the manifest records the
exact SHAs, paths, tool versions, install mode, and platform support.

| Entry | Source | License | Paths | Ruff / mypy | Platform |
|---|---|---|---|---|---|
| `strictr-self` | local worktree, MIT | MIT | `src`, `scripts` | 0.17.5 / 2.4.1 | linux, win32 |
| `strictr-truncation` | same local worktree, 25-finding seed | MIT | `src`, `scripts` | 0.17.5 / 2.4.1 | linux, win32 |
| `click` | `pallets/click` at `08b803c` | BSD-3-Clause | `src`, `tests/typing` | 0.15.9 / 1.20.0 | linux |
| `flask` | `pallets/flask` at `49943b5` | BSD-3-Clause | `src`, `tests/type_check` | 0.16.0 / 2.3.0 | linux |
| `httpx` | `encode/httpx` at `e347fb5` | BSD-3-Clause | `httpx`, `tests` | 0.12.11 / 1.17.1 | linux, win32 |
| `starlette` | `encode/starlette` at `3b1f01e` | BSD-3-Clause | `starlette` | 0.17.2 / 2.4.0 | linux, win32 |
| `poetry` | `python-poetry/poetry` at `3cc663a` | MIT | `src`, `tests` | 0.17.5 / 2.4.1 | linux, win32 |

Sizes from the spike: Click 10,394 LOC / 17 files; Flask 7,608 LOC / 24 files;
HTTPX 7,448 LOC / 23 files; Starlette 5,890 LOC / 36 files; Poetry 21,902 LOC /
193 files. The manifest uses full 40-hex commit SHAs.

The corpus rejects pytest at 9.2.0 and HEAD (full mypy findings), Typer (Windows
mypy findings), Black (ruff and blackd mypy findings), and pydantic-settings
(missing optional provider stubs). These are recorded in `progress.md`.

Seed assignment: Strictr self, Click, and HTTPX use the simple one-finding ruff
seed; Poetry uses a future-import variant that satisfies its required-import
rule; Flask and Starlette use the one-finding mypy seed; Strictr truncation uses
the 25-finding ruff seed. The clean configuration of every entry is also
evaluated.

## Scenarios

1. The owner runs `strictr check --no-tests --json <paths>` on a repository with
   a failing test. Tier 2 is `skipped` with `disabled_by_user`; the overall
   result depends only on Tier 0-1; the failing test is never executed.
2. The owner runs
   `uv run python scripts/evaluate_repos.py --corpus tests/fixtures/eval/repos.json --runs 10`
   on Linux. The harness validates the manifest, fetches the pinned commits into
   a cache, prepares one environment per repository, and evaluates every entry.
3. `strictr-self` is clean: raw ruff and mypy report nothing, Strictr passes with
   zero Tier 0-1 diagnostics, and Tier 2 is the explicit skip.
4. `httpx` is clean: its flat layout and per-file ruff ignores are exercised;
   `tests` is statically analyzed but not executed.
5. `click` and `flask` are clean on Linux. The report does not claim Windows
   parity for them.
6. A seeded ruff fault fails at `tier1-ruff`; raw ruff and Strictr report the
   same finding. No parity difference.
7. A seeded mypy fault fails at `tier1-types` after ruff passes; raw mypy and
   Strictr report the same finding. Pytest is not run.
8. The truncation entry produces 25 ruff findings. Raw ruff reports the full
   count; Strictr reports the first 20, `meta.truncated: true`, and the original
   count. No difference after cap normalization.
9. A raw tool reports a finding that Strictr misses, or Strictr reports an extra
   finding. The harness records the difference and exits 1; the product is not
   changed in this spec.
10. A seed does not fail at its declared tier, an earlier tier fails
    unexpectedly, a tool version differs, or the environment cannot be built.
    The harness exits 2 with an actionable message and does not write a report
    that claims a pass.

## Acceptance criteria

- **AC-1:** WHEN `strictr check --no-tests` runs, it SHALL NOT probe or invoke
  pytest, SHALL record the Tier 2 result as `skipped` with
  `skipped_reason: "disabled_by_user"`, SHALL make the overall status depend only
  on Tier 0-1, and SHALL return the existing exit-code mapping. The JSON and
  human output SHALL show that tests were not run. A failing test file SHALL NOT
  be executed. Without `--no-tests`, behaviour SHALL be unchanged.

- **AC-2:** WHEN the real-repository harness starts, it SHALL load
  `tests/fixtures/eval/repos.json`, validate each entry's `name`, `kind`,
  `license`, `python`, `platforms`, `paths`, `type_checker`, `tools`,
  `tools_source`, `install` (with its optional groups or requirements path),
  and either a local `path` or a `url` plus a full 40-hex `commit`, and SHALL
  reject duplicate names, unknown fields, mutable
  refs, missing or unknown licenses, absolute or `..` paths, missing paths,
  unsupported Python versions, unsupported platforms, invalid install modes,
  and invalid seeds with exit 2 and an actionable message. For `kind: "git"`
  entries it SHALL fetch the exact commit into a cache, verify the recorded
  archive hash when present, materialize a fresh copy for each run, and SHALL
  NOT access the network during measurement. The harness SHALL NOT commit or
  write third-party source into the repository. IF acquisition, hash
  verification, or copying fails, THEN it SHALL exit 2 and SHALL NOT write a
  report that claims a pass.

- **AC-3:** WHEN a repository entry is prepared, the harness SHALL create a
  Python 3.12 environment, install the repository's declared dependency mode
  (`lockfile`, `requirements`, `editable`, or `none`), install Strictr from the
  working tree, install the manifest-pinned `ruff` and `mypy`, and run both
  Strictr and the baseline from that environment. It SHALL record the actual
  Python, `ruff`, `mypy`, and Strictr versions and the source of the tool
  versions. IF environment creation, dependency installation, tool pinning, or
  type-checker availability fails, or an installed version differs from the
  manifest, THEN it SHALL exit 2 with an actionable message and SHALL NOT write
  a report that claims a pass. The same environment SHALL be used for both sides
  of every comparison.

- **AC-4:** WHEN an entry's clean configuration runs, the harness SHALL run raw
  `ruff` and `mypy` on the declared paths in a fresh copy and require zero
  findings. The declared paths MAY include test files; the harness SHALL pass
  `--no-tests` to Strictr and SHALL NOT invoke pytest. It SHALL run
  `strictr check --no-tests --type-checker mypy --json` on a separate fresh copy
  and require status `pass`, exit 0, zero Tier 0-1 diagnostics, and Tier 2
  `skipped` with `disabled_by_user`. IF a raw tool reports a finding, THEN the
  entry is stale and the harness SHALL exit 2; CI status or a changed-files-only
  mypy run SHALL NOT substitute for the full run. IF Strictr reports a finding,
  a non-pass status, or a Tier 2 status other than the explicit skip, THEN it
  SHALL record a false positive or mismatch and exit 1.

- **AC-5:** WHEN an entry has a seed, the harness SHALL apply the seed to fresh
  copies for both sides, run the raw fail-fast chain and Strictr with
  `--no-tests`, and compare the failing tier's findings as multisets of
  root-relative POSIX `(path, line, column, code, severity)`. It SHALL compare
  normalized messages in memory and SHALL record missing, extra, duplicate,
  severity, and message differences without serializing raw message text. The
  corpus SHALL include at least one ruff seed and at least one mypy seed. IF the
  seed does not fail at its declared tier, or an earlier tier fails
  unexpectedly, THEN it SHALL exit 2 as a stale corpus. IF Strictr reports
  `pass` or exit 0 on a seeded fault, THEN it SHALL record a false pass and exit
  1. Any missing/extra/duplicate/severity difference, or an unexplained message
  difference, SHALL exit 1.

- **AC-6:** WHEN the raw baseline reports more than 20 findings for the compared
  tier, the harness SHALL sort them in contract order and compare the first 20
  with Strictr's diagnostics as a multiset. It SHALL require the tier's
  `meta.truncated` to be true and `meta.total_diagnostics` to equal the raw
  count. IF the first 20 differ, `truncated` is false, or `total_diagnostics` is
  missing or different, THEN it SHALL record a truncation or parity difference
  and exit 1. IF the raw count differs from the seed's `expected_total`, THEN it
  SHALL record a stale-corpus error, write the report, and exit 2. WHEN the raw
  count is 20 or fewer, a `truncated` flag is acceptable only as an explicit
  message-level cap; a diagnostic-count truncation (an emitted count below
  `total_diagnostics`) SHALL exit 1. A seed with `expected_total` greater than
  20 SHALL exercise the count-cap path.

- **AC-7:** WHEN the harness runs with `--runs N` (default 10; the final
  measurement MUST use at least 5; a smoke run may use 1 and is labeled as a
  limitation), it SHALL measure cold wall-clock milliseconds for each Strictr
  clean run and each raw clean chain run on fresh copies and SHALL report min,
  p50, p95, and max per entry and configuration. It SHALL record the commit, URL and SHA, license,
  platform, Python, actual tool versions and their source, paths, seed, run
  count, command, machine, CPU count, cache usage, and the cold definition. It
  SHALL measure version-probe time separately, state whether each configuration
  includes probes, and SHALL NOT present an asymmetric comparison as a product
  latency result. It SHALL record Tier 1 durations from the envelope and from
  baseline commands. A timed-out run SHALL be recorded as an error, not dropped
  from the sample.

- **AC-8:** The harness SHALL write `report.json` and `report.md` to
  `build/eval/006/` by default and SHALL exit 0 when no parity, truncation,
  false-positive, false-negative, or status mismatch is recorded, 1 when any is
  recorded, and 2 on setup failure. The Markdown report SHALL include the
  commit, command, platform, environment, corpus provenance, clean results,
  seeded parity, truncation, latency with N and the cold definition, method,
  limitations, and an interpretation that labels `docs/product/evaluation.md`
  targets as hypotheses and limits claims to the measured corpus. The report
  SHALL state that the first run is Linux and that a Windows subset is a
  follow-up. The JSON and Markdown SHALL contain no absolute paths, secrets,
  raw tool logs, raw diagnostic messages, or third-party source, and the JSON
  SHALL carry a `schema_version` field. Only the Markdown report SHALL be
  committed; JSON stays in the git-ignored `build/`.

## Constraints

- Python 3.12 or newer; the harness runs on Windows and Linux, but the first
  real-repository report is Linux.
- No new runtime or development dependency. The harness uses the standard
  library and `uv`, which the repository already requires for setup.
- The product change is limited to the additive `--no-tests` flag. It must not
  change the default, the contract schema, the status mapping, or existing
  output for runs without the flag.
- The harness lives in `scripts/` as repository tooling, does not import product
  modules, and invokes Strictr only through the public CLI. It may import pure
  helpers from `scripts/evaluate.py`; it must not change the frozen `005`
  fixture behaviour or its tests.
- The manifest lives at `tests/fixtures/eval/repos.json`; seed content lives
  under `tests/fixtures/eval/seeds/`. The manifest is committed; fetched
  repositories are not.
- Repositories are public, permissively licensed, and pinned to a full commit
  SHA. Record the license, URL, SHA, Python version, platform support, tool
  versions and their source, and paths. Do not use private code or unlicensed
  corpora.
- The initial corpus is the seven entries in the Corpus section: Strictr itself,
  a truncation variant, and five external repositories. It covers small, medium,
  and one large entry; `src` and flat layouts; per-file-ignore configuration; and
  both ruff and mypy seeds. A plugin case and a 100k-LOC repository are later
  expansions.
- Declared paths are repository-relative. They MAY include test files, because
  every Strictr run uses `--no-tests` and pytest is never invoked. The harness
  SHALL verify that Tier 2 is skipped and SHALL NOT run third-party tests.
- Setup subprocesses are bounded by 600 seconds; measurement subprocesses by 300
  seconds. A timeout or non-tool failure is an error, never a pass.
- Network access is allowed only during acquisition and environment setup.
  Measurement uses cached archives, environments, and offline runs.
- Reports contain no absolute paths, secrets, raw logs, or raw messages. The
  Markdown report is committed; `report.json` and the cache stay in `build/`.
- The full repository gate remains `uv run ruff format --check .`,
  `uv run ruff check .`, `uv run mypy`, and `uv run pytest -q`.
- If the evaluation finds a parity defect, false pass, or false positive, record
  it and stop. Do not change `src/` beyond the `--no-tests` slice.

## Open questions

- [x] Scope: include the `--no-tests` prerequisite in `006`. Approved by the
      owner on 2026-12-02; additive and default-off.
- [x] Corpus: approve the seven-entry corpus in the Corpus section. The spike
      verified the entries; the Phase 4 report measured all seven.
- [x] Clean commits: require a full raw ruff/mypy run with zero findings, not
      CI status or a changed-files-only mypy run. Confirmed by the spike.
- [x] Tool versions: use each repository's lockfile, pre-commit config, or
      requirements file; do not use one global version. Confirmed by the spike.
- [x] Dependency mode: support `lockfile`, `requirements`, `editable`, and
      `none`, with optional dependency groups. Confirmed by the spike.
- [x] Message parity: treat unexplained message differences as parity failures;
      record capped or redacted messages separately.
- [x] Run count: default 10; the final measurement uses at least 5. The
      acceptance smoke uses 1 and is labeled as a limitation.
- [x] Include Strictr itself as the first entry. Confirmed; local worktree.
- [x] Output schema: the repository harness uses its own `schema_version: "1"`
      result contract, independent of the product schema.
- [x] Report platform: Linux was the first report platform; the Windows subset
      remains a follow-up.
- [x] Corpus expansion: deferring a mypy plugin case and a 100k-LOC repository
      to a later spec.

## Revision log

| Date | Version | Change | Author |
|---|---|---|---|
| 2026-12-02 | 0.1 | Initial draft for owner review; includes the `--no-tests` prerequisite and the real-repository parity corpus | Ge Rui Sen |
| 2026-12-02 | 0.2 | Phase 1 spike results: per-repository tool versions, full-run clean baseline, test paths permitted under `--no-tests`, Linux-first corpus, and the seven-entry list | Ge Rui Sen |
| 2026-12-02 | 1.0 | Phase 4 report measured the seven-entry corpus; clarified that the 5-run minimum applies to the final measurement and smoke runs may use 1; no AC behavior change | Ge Rui Sen |
| 2026-12-03 | 1.1 | Phase 5 audit remediation: seed count mismatch is exit 2; duplicate multiset equality fixed; AC-7 tier/probe/timeout recording verified; frozen-test and Poetry fixture addendum approved | Ge Rui Sen |
| 2026-12-03 | 1.2 | Archived after PR #18 merged at `39c5820`; final audit READY and report recorded | Ge Rui Sen |
