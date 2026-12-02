# Progress: Evaluation harness and first parity baseline

- Phase: Complete (merged and archived)
- Spec: 005
- Branch: docs/005-archive (archive PR); feature branch merged at `54e9946`
  and deleted
- PR: #16 https://github.com/RSGzen/Strictr/pull/16 (merged)
- Archive branch: docs/005-archive; archive PR pending owner review
- Last gate: full local gate at `e254252` passed; archive branch gate: 438
  passed / 8 skipped, 446 collected, 67 spec-005 tests
- Frozen tests: `tests/unit/test_eval_harness.py` and
  `tests/acceptance/test_eval_run.py` at `caf5326`; unchanged
- Next command: none. Merge the archive PR to finish closeout.
- Spec changes: revision 1.2 archives the spec after PR #16; no AC or behavior
  change
- Open items: no active spec. Non-blocking final-audit follow-ups: guard
  `Path.resolve()`/`is_dir()` against `ValueError` for embedded-NUL manifest
  paths, add a defense-in-depth empty-corpus guard in `evaluate()`, and
  aggregate parity differences across runs in the report fields. Deferred
  evaluation scope (real repositories, mutation, agent loop, medium/large)
  belongs to future specs.

## Phase log

- 2026-12-01: Drafted the spec, blueprint, and progress. No product code, tests,
  fixtures, or configuration changed.
- 2026-12-01: Phase 1 approved. Resolved corpus scope, output location, cold
  definition, verdict behavior, and baseline policy. Phase 1 commit `7bca602`.
- 2026-12-01: Phase 2 froze 48 AC-tagged tests at `caf5326`; all failed for the
  expected `NotImplementedError` reason. Format, lint, and strict types passed.
- 2026-12-01: Implemented the harness at `718ddcb`; 47 unit tests and the
  acceptance test passed. The first 20-run evaluation was green.
- 2026-12-01: Two read-only audits added failure-mode and exit-code coverage and
  refreshed the report. Final audited candidate `4aea16b`.
- 2026-12-02: The final pre-archive audit found a fail-open empty corpus,
  non-UTF-8 manifests exiting 1, exit-0 false passes not counted, run-0-only
  checks, and missing pytest parity reporting. Fixed at `7774a2b`: empty,
  non-UTF-8, and non-slug manifests are rejected; all tiers are required; every
  run is classified and parity-checked; exit-0 false passes are counted; stale
  reports are cleared; writes are atomic; the report has separate static and
  pytest parity sections. The 20-run report was refreshed from `7774a2b`.
- 2026-12-02: PR #16 merged as `54e9946` (squash). Moved the spec to
  `specs/archive/005-evaluation-harness/`, set status `done`, filled the
  retrospective, updated README/AGENTS/CHANGELOG/evaluation, deleted the local
  feature branch, and published `docs/005-archive`. No active spec remains after
  the archive PR merges.
