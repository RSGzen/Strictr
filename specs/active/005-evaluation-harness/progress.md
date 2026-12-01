# Progress: Evaluation harness and first parity baseline

- Phase: 2 Stub & Test (freeze candidate)
- Spec: 005
- Branch: test/005-evaluation-harness
- Last gate: Phase 1 passed at `7bca602` (2026-12-01)
- Frozen tests: candidate at `caf5326`; awaiting owner freeze
- Next command: owner freeze review of `tests/unit/test_eval_harness.py` and
  `tests/acceptance/test_eval_run.py`; Phase 3 starts only after the freeze
- Spec changes: none since revision 1.0
- Open items: Phase 3 implementation not started. Phase 4 still owes the
  subprocess failure-mode tests (missing tool, timeout, stale corpus) and the
  full 20-run report.

## Phase log

- 2026-12-01: Drafted `spec.md` (v0.1), `blueprint.md`, and this file. No
  product code, tests, fixtures, or configuration changed.
- 2026-12-01: Phase 1 approved by the owner. Resolved corpus scope, output
  location, cold definition, verdict behavior, and baseline policy. Updated the
  `README.md` and `AGENTS.md` status lines with owner approval. Phase 1 commit
  `7bca602`.
- 2026-12-01: Phase 2 wrote `scripts/__init__.py`, the `scripts/evaluate.py`
  stubs, `tests/fixtures/eval/corpus.json`, the `eval-small` fixture, and the
  unit and acceptance tests. `uv run pytest tests/unit/test_eval_harness.py
  tests/acceptance/test_eval_run.py -q` -> 48 failed: 47 unit failures raised
  `NotImplementedError`, and the acceptance test failed on the stub `main`'s
  `NotImplementedError` traceback. No import or collection errors. `uv run ruff
  format --check .` -> 111 files already formatted; `uv run ruff check .` ->
  pass; `uv run mypy` -> pass over 31 files; the existing suite excluding the
  new tests -> 371 passed, 8 skipped; collect-only -> 427 tests; the AC map
  covers AC-1 through AC-6. Phase 2 test freeze candidate at `caf5326`;
  awaiting owner review and approval.
