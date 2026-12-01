# Progress: Evaluation harness and first parity baseline

- Phase: 5 Closeout & Audit (complete; PR ready for owner review and merge)
- Spec: 005
- Branch: test/005-evaluation-harness
- Last gate: Phase 2 tests frozen at `caf5326`; second Phase 5 audit passed at
  `4aea16b`; final minor gaps closed after that audit
- Frozen tests: `tests/unit/test_eval_harness.py` and
  `tests/acceptance/test_eval_run.py` at `caf5326`; unchanged since the freeze
- Next command: owner review and merge. After merge, set the spec to `done`,
  move it to `specs/archive/005-evaluation-harness/`, record the retrospective,
  and delete the branch.
- Spec changes: none since revision 1.0
- Open items: owner merge and post-merge archive/closeout.

## Phase log

- 2026-12-01: Drafted `spec.md` (v0.1), `blueprint.md`, and this file. No
  product code, tests, fixtures, or configuration changed.
- 2026-12-01: Phase 1 approved by the owner. Resolved corpus scope, output
  location, cold definition, verdict behavior, and baseline policy. Updated the
  `README.md` and `AGENTS.md` status lines with owner approval. Phase 1 commit
  `7bca602`.
- 2026-12-01: Phase 2 wrote `scripts/__init__.py`, the `scripts/evaluate.py`
  stubs, `tests/fixtures/eval/corpus.json`, the `eval-small` fixture, and the
  unit and acceptance tests. The target command failed 48 times for the expected
  `NotImplementedError` reason; format, lint, and strict types passed; the
  existing suite was 371 passed, 8 skipped; collect-only was 427 tests and the
  AC map covered AC-1 through AC-6. Test freeze candidate `caf5326`.
- 2026-12-01: Owner approved the test freeze at `caf5326` and authorized T-2
  through T-6. T-2/T-3 implemented the harness in `scripts/evaluate.py` at
  `718ddcb`; 47 unit tests and the acceptance test passed.
- 2026-12-01: T-4 acceptance smoke passed. T-5 ran the full 20-run evaluation
  at `718ddcb` with exit 0: 6 fixtures, 0 parity differences, 0 false passes,
  0 false positives, 0 mismatches. The report was committed at `4b61aef`, and
  `docs/product/evaluation.md` and `CHANGELOG.md` were updated.
- 2026-12-01: The first Phase 5 audit found that the subprocess failure-mode
  paths and the end-to-end exit-1 wiring lacked tests, and that the
  failure-mode table named stale tests. Added
  `tests/unit/test_eval_failure_modes.py` and
  `tests/acceptance/test_eval_mismatch.py`, fixed the report headings and
  latency units, refreshed the 20-run report at `4c944d5`, and updated the
  blueprint, `AGENTS.md`, and the evaluation date.
- 2026-12-01: The second Phase 5 audit at `4aea16b` reported PR ready with only
  minor bookkeeping and coverage notes. Closed them: added
  `test_preflight_rejects_unavailable_tool`, corrected the blueprint's smoke
  corpus count and module map, and refreshed this file. Final local gate: 428
  passed / 8 skipped; collect-only 436 tests; the 005 suite is 57 passed.
