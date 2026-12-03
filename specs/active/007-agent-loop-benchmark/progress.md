# Progress: Agent-loop verification benchmark

- Phase: 1 Specify & Plan (approved)
- Spec: 007
- Branch: test/007-agent-loop-benchmark
- Last gate: Phase 1 approved by the owner on 2026-12-03; artifacts committed at
  `d3b4b6f`
- Frozen tests: none yet
- Next command: `uv run pytest tests/unit/test_agent_loop_manifest.py -q` after
  the Phase 2 stubs and failing tests exist
- Spec changes: 1.1 records the ADR impact check; no new ADR required
- Open items: exact ten tasks and hidden tests are authored in Phase 2; model
  slug, provider tag, and price revalidated before the measured run; owner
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
