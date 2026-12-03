# Progress: Agent-loop verification benchmark

- Phase: 3 Implement & Reconcile (WU-1 complete)
- Spec: 007
- Branch: test/007-agent-loop-benchmark
- Last gate: WU-1 implementation at `ccc6342`; full local gate 556 passed, 9
  skipped; WU-1 frozen tests 53 passed, 1 skipped (Windows symlink); format,
  lint, and strict types clean
- Frozen tests: `tests/unit/test_agent_loop_manifest.py`,
  `tests/unit/test_agent_loop_validation.py`, and
  `tests/acceptance/test_agent_loop_validate.py` at `35174e6`
- Next command: start WU-2 Phase 2 and run
  `uv run pytest tests/unit/test_agent_loop_loop.py -q` after its frozen tests
  exist
- Spec changes: 1.1 records the ADR impact check; 1.2 adds the task-tree hash
  check
- Blueprint changes: `ArmResult.findings`; WU-1 verification now defers the real
  `--validate-corpus` command to WU-4
- Open items: WU-2 loop, edit parser, raw/Strictr verifiers, and fake model;
  WU-3 OpenRouter client and canary; WU-4 real ten-task corpus; added files
  under protected directories are deferred to Phase 4 failure-mode coverage. The
  owner supplies `OPENROUTER_API_KEY` in `.env` when WU-3 is ready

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
