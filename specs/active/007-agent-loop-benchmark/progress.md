# Progress: Agent-loop verification benchmark

- Phase: 2 Stub & Test (WU-4a frozen; WU-1 to WU-3 implemented)
- Spec: 007
- Branch: test/007-agent-loop-benchmark
- Last gate: WU-4a tests frozen at `63489c2`; 12 failing (11
  `NotImplementedError` plus one missing-findings assertion); WU-1/WU-2/WU-3
  frozen tests 167 passed and 1 skipped; format, lint, and strict types clean
- Frozen tests: WU-1 at `35174e6`; WU-2 at `abdadf8`; WU-3 at `eab7472` plus
  `e318ed1`; WU-4a at `63489c2`:
  `tests/unit/test_agent_loop_toolchain.py` and
  `tests/acceptance/test_agent_loop_corpus.py`
- Next command: `uv run pytest tests/unit/test_agent_loop_toolchain.py
  tests/acceptance/test_agent_loop_corpus.py -q`
- Spec changes: 1.1 ADR impact; 1.2 task-tree hash; 1.3 hidden test prefix
  `test_007_hidden_`
- Blueprint changes: WU-2/WU-3 public contracts, `FormatError.kind`, outcome and
  termination vocabulary, loop-owned feedback cap, verifier acceptance tests,
  OpenRouter/canary contracts, `Usage.is_byok`, native-basis canary,
  client-owned truncation, live provider-tag matching, and the hidden-prefix
  convention; the module split is deferred to WU-6
- Open items: implement WU-4a toolchain checks and normalized findings; then
  WU-4b authors and validates the real ten-task corpus; WU-5 probe, pilot, and
  measured grid. Added files under protected directories are deferred to Phase 4
  failure-mode coverage
- Live canary: 2026-12-04, model `deepseek/deepseek-v4.1-flash-1017`, pinned
  provider `deepinfra/fp8`, basis `native`, cost `$0.000013`; no scored report
  was written. The key stayed in `.env` and was never printed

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
- 2026-12-04: WU-2 freeze addendum at `abdadf8`. The cap test now uses
  `feedback_char_cap=100`; the false-pass test fails every oracle check; four
  verifier cases were added. The corrections strengthen the tests and were
  reviewed before the implementation commit.
- 2026-12-04: Phase 3 WU-2 implemented at `03b8b10`. Full gate 617 passed,
  9 skipped. `run_toolchain_checks` and normalized findings remain WU-4 work;
  the module split is deferred to WU-6.
- 2026-12-04: Phase 2 WU-3 stubs and failing tests frozen at `eab7472`.
  Contracts cover the stdlib transport, OpenRouter client, `.env` key loading,
  preflight, usage/cost/native-basis validation, BYOK rejection, budget guards,
  and `--canary`. No network calls or behavior implemented.
- 2026-12-04: Phase 3 WU-3 implemented at `da7b8be`. Full gate green before the
  live canary. The first live attempts found three real gaps: the provider pin
  is an endpoint tag (`deepinfra/fp8`) while the served provider is a display
  name (`DeepInfra`); `max_tokens=1` truncates reasoning before content; and the
  generation row lags. Fixed at `0e8d862`: accept endpoint tags/provider display
  names/canonical model, add a usage-only `complete_canary` path, and extend
  generation retries. The canary test addendum is `e318ed1`. Live canary passed
  at `native` basis for `$0.000013`.
- 2026-12-04: Phase 2 WU-4a tests frozen at `63489c2`. Coverage: independent
  non-fail-fast toolchain checks, normalized findings parity, real-tool mini
  corpus validation, stale green corpus rejection, and the hidden-test prefix
  convention. No behavior implemented.
