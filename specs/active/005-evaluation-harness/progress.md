# Progress: Evaluation harness and first parity baseline

- Phase: 2 Stub & Test
- Spec: 005
- Branch: test/005-evaluation-harness
- Last gate: Phase 1 approved 2026-12-01 (commit recorded below)
- Frozen tests: none yet
- Next command: `uv run pytest tests/unit/test_eval_harness.py tests/acceptance/test_eval_run.py -q`
- Spec changes: revision 1.0 resolves the five open questions; no scope change
- Open items: write the Phase 2 contracts, corpus, and frozen tests; the freeze
  is pending owner review. No product code changes.

## Phase log

- 2026-12-01: Drafted `spec.md` (v0.1), `blueprint.md`, and this file. No
  product code, tests, fixtures, or configuration changed.
- 2026-12-01: Phase 1 approved by the owner. Resolved corpus scope, output
  location, cold definition, verdict behavior, and baseline policy. Updated the
  `README.md` and `AGENTS.md` status lines with owner approval. Phase 2 starts
  with the stubs, corpus, and frozen tests.
