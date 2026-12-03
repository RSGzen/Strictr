# Progress: Agent-loop verification benchmark

- Phase: 2 Stub & Test (WU-1 frozen)
- Spec: 007
- Branch: test/007-agent-loop-benchmark
- Last gate: Phase 2 WU-1 tests frozen at `35174e6`; 53 failing and 1 skipped
  (Windows symlink), all failures `NotImplementedError`; format, lint, and strict
  types clean
- Frozen tests: `tests/unit/test_agent_loop_manifest.py`,
  `tests/unit/test_agent_loop_validation.py`, and
  `tests/acceptance/test_agent_loop_validate.py` at `35174e6`
- Next command: `uv run pytest tests/unit/test_agent_loop_manifest.py
  tests/unit/test_agent_loop_validation.py
  tests/acceptance/test_agent_loop_validate.py -q`
- Spec changes: 1.1 records the ADR impact check; 1.2 adds the task-tree hash
  check
- Open items: implement WU-1 until the frozen tests pass; then WU-2 loop and
  edit parser. The real ten-task corpus is authored in WU-4. The model slug,
  provider tag, and price are revalidated before the measured run; the owner
  supplies `OPENROUTER_API_KEY` in `.env` only after the deterministic harness
  and offline tests are built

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
