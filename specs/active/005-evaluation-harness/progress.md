# Progress: Evaluation harness and first parity baseline

- Phase: 4 Integrate & Verify (T-2..T-5 complete; T-6 audit next)
- Spec: 005
- Branch: test/005-evaluation-harness
- Last gate: Phase 2 tests frozen at `caf5326` (owner approved 2026-12-01)
- Frozen tests: `tests/unit/test_eval_harness.py` and
  `tests/acceptance/test_eval_run.py` at `caf5326`
- Next command: T-6 read-only audit: full gate, collect-only, traceability, and
  diff review against the spec, blueprint, contract, and constitution
- Spec changes: none since revision 1.0
- Open items: T-6 audit and PR readiness; merge is the owner's decision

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
  0 false positives, 0 mismatches. The report is committed at `4b61aef` as
  `docs/product/evaluations/005-parity-latency-baseline.md`, and
  `docs/product/evaluation.md` and `CHANGELOG.md` are updated. Full gate: format
  112 files, lint pass, mypy pass over 31 files, 419 passed / 8 skipped.
