# Changelog

All notable changes to this project are documented here.

The format is based on Keep a Changelog, and the project follows Semantic
Versioning once a public release exists.

## [Unreleased]

### Changed

- Spec `003-check-command` is implemented, merged, and archived; the
  `strictr check` command and its tests remain in the repository.
- Spec `004-verification-hardening` is implemented, merged, and archived. Human
  output now includes the skipped-file count, tier error evidence, and
  truncation notices; discovery-error `scope.targets` are root-relative, sorted,
  de-duplicated, and POSIX-separated. Discovery failures still return a valid
  error envelope.
- Spec `005-evaluation-harness` is implemented, merged, and archived. The manual
  evaluation harness and first parity/cold-latency report are in place; no
  product behavior changed.
- Spec `006-real-repository-parity` is implemented, merged, and archived.
  `strictr check --no-tests` records Tier 2 as `skipped` with
  `disabled_by_user`; the default remains the full test suite.
- Spec `007-agent-loop-benchmark` is implemented and the evaluation report is
  published. The measured grid resolved 48/50 raw and 50/50 compact; compact
  feedback was larger than raw in every family; two hidden-only T08 failures
  were task false passes, not tool false passes. No token-reduction claim is
  supported on this corpus.
- Architecture is approved; spec 002 is archived, while
  `docs/architecture/` and `docs/adr/` remain living documents.
- Product discovery is approved; spec 001 is archived and its durable documents
  remain in `docs/product/`.

### Added

- `strictr check` command with Tier 0 syntax parsing, ruff, mypy or pyright, and
  the full pytest suite, plus human/JSON output, fail-closed envelopes, and exit
  codes (`003-check-command`).
- Hardening coverage for nested-cwd scope, in-root symlinks, non-UTF8 paths,
  type-checker and pytest configuration parity, real redaction and truncation,
  traceability entry failures, and discovery-error targets
  (`004-verification-hardening`). Pyright coverage uses a test double and does
  not claim real pyright parity.
- The agent-loop evaluation harness and first repair/token report
  (`007-agent-loop-benchmark`). `scripts/evaluate_agent_loop.py` validates the
  ten-task corpus, runs the probe/pilot/measured grid, and publishes
  `docs/product/evaluations/007-agent-loop.md`.
- A manual evaluation harness and first parity/cold-latency report
  (`005-evaluation-harness`). `scripts/evaluate.py` runs six committed fixtures,
  compares Strictr with raw ruff/mypy/pytest, checks false passes and false
  positives, and records p50/p95 latency in
  `docs/product/evaluations/005-parity-latency-baseline.md`. Failure-mode tests
  cover missing tools, timeouts, stale corpora, empty or non-UTF-8 manifests, and
  exit-1 parity mismatches. The report shows static and pytest parity separately
  and is refreshed from the final harness code.
- Repository-mode evaluation harness (`006-real-repository-parity`).
  `scripts/evaluate_repos.py` runs seven pinned entries on Linux, verifies each
  repository's own ruff/mypy versions, compares clean and seeded runs, checks
  false passes and false positives, handles the 20-diagnostic cap, and writes a
  committed report. The first report in
  `docs/product/evaluations/006-real-repository-parity.md` records zero parity
  differences, zero false passes, zero false positives, and correct truncation
  for a 25-finding seed. Click and Flask are Linux-clean only; the Windows subset
  is a follow-up.
- ADR 0008 (tools may import pure core types), ADR 0009 (v0.1 execution
  refinements for pyright, pytest `xunit1`, Tier 0 budget, and timeout scope),
  and ADR 0010 (owner-approved one-time size exception for spec 003).
- SDD workflow replaced role handoffs with a single-agent phase model:
  specify/plan, stub/test, implement, integrate, and audit, with human gates,
  frozen tests, `progress.md` state, and 60%/70% context thresholds.
- Removed the separate `handoff.md`; `progress.md` is the only session-state
  file and the blueprint owns task briefs.
- Architecture: modular verification pipeline, verification contract v1, and
  ADRs 0002–0007 for execution, statuses, type-checker selection, pytest
  integration, and local trust/timeouts.
- SDD bootstrap: `AGENTS.md`, engineering constitution, system overview, ADR
  0001, spec and blueprint templates.
- Traceability checker with unit tests and AC collection report.
- CI for format, lint, strict types, tests on Linux and Windows, and
  traceability.
- Pull request template, commit-msg hook, repository setup checklist, and
  testing guide.
- Product discovery: `docs/product/vision.md` and
  `docs/product/evaluation.md`, with locked users, scope, non-goals, evaluation
  metrics, conditional targets, and kill criteria.
