# Progress: Agent-loop verification benchmark

- Phase: 2 Stub & Test (WU-2 frozen; WU-1 implemented)
- Spec: 007
- Branch: test/007-agent-loop-benchmark
- Last gate: WU-2 Phase 2 tests frozen at `06bdf7b`; 57 failing and all
  `NotImplementedError`; WU-1 frozen tests still 53 passed and 1 skipped;
  format, lint, and strict types clean
- Frozen tests: WU-1 at `35174e6`; WU-2 at `06bdf7b`:
  `tests/unit/test_agent_loop_loop.py`,
  `tests/acceptance/test_agent_loop_offline_run.py`, and
  `tests/acceptance/test_agent_loop_verifiers.py`
- Next command: `uv run pytest tests/unit/test_agent_loop_loop.py
  tests/acceptance/test_agent_loop_offline_run.py
  tests/acceptance/test_agent_loop_verifiers.py -q`
- Spec changes: 1.1 records the ADR impact check; 1.2 adds the task-tree hash
  check
- Blueprint changes: WU-2 public contracts, outcome/termination vocabulary,
  loop-owned feedback cap, verifier acceptance tests, and WU-1 verification
  deferring the real `--validate-corpus` command to WU-4
- Open items: implement WU-2 until the frozen tests pass; then WU-3 OpenRouter
  client and canary; WU-4 real ten-task corpus; added files under protected
  directories are deferred to Phase 4 failure-mode coverage. The owner supplies
  `OPENROUTER_API_KEY` in `.env` when WU-3 is ready

## Phase log

- 2026-12-03: Phase 1 research completed across model/provider, corpus,
  loop/methodology, and token accounting. Decisions frozen: DeepSeek V4.1 Flash
  1017 on DeepInfra fp8, 10 synthetic tasks, 5 runs, 8 turns, cache-neutral raw
  baseline, visible plus hidden tests, provider usage plus paired probe, and a
  bespoke stdlib full-file repair loop. Budget: $15 key limit, $12 internal stop,
  $0.50 per run.
- 2026-12-03: Drafted `spec.md`, `blueprint.md`, and `progress.md`. No product
  code, tests, fixtures, or dependencies changed.
- 2026-12-03: Phase 1 artifacts committed at `d3b4b6f`. Phase 2 has not started;
  the next session writes the annotated stubs, schemas, and failing AC-tagged
  tests.
- 2026-12-03: Phase 2 WU-1 stubs and failing tests committed at `35174e6`.
  Coverage: AC-1 manifest validation, AC-2 task acceptance, AC-7 oracle
  grading, and AC-11 offline tests. No behavior implemented. The task-tree hash
  check was added as spec revision 1.2.
- 2026-12-04: Phase 3 WU-1 implemented at `ccc6342`. The loader rejects stale
  hashes, unsafe paths, symlinks, and malformed manifests; task acceptance
  covers determinism, reference, hidden tests, cheat, mutants, and protected
  files; the oracle restores protected files and grades visible plus hidden
  checks. Full gate green. No model calls or product code changed.
- 2026-12-04: Phase 2 WU-2 stubs and failing tests frozen at `06bdf7b`.
  Contracts added for edit/give-up/format results, turn and run records, prompt
  building, atomic writes, feedback capping, and the agent loop. Real-tool
  verifier acceptance tests use temporary projects. No behavior implemented.
