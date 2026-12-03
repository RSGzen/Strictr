# Progress: Agent-loop verification benchmark

- Phase: 3 Implement & Reconcile (WU-3 complete)
- Spec: 007
- Branch: test/007-agent-loop-benchmark
- Last gate: WU-3 implementation at `da7b8be`, live canary hardening at
  `0e8d862`, and the canary test addendum at `e318ed1`; full local gate 670
  passed, 9 skipped; WU-3 focused tests 53 passed; WU-1/WU-2 tests 114 passed and
  1 skipped; format, lint, and strict types clean
- Frozen tests: WU-1 at `35174e6`; WU-2 at `abdadf8` (the `06bdf7b` freeze was
  strengthened after review); WU-3 at `eab7472` plus the `e318ed1` canary
  truncation addendum. WU-3 test files:
  `tests/unit/test_agent_loop_model.py`,
  `tests/unit/test_agent_loop_accounting.py`, and
  `tests/acceptance/test_agent_loop_api_failures.py`
- Next command: start WU-4 Phase 2 and run
  `uv run pytest tests/unit/test_agent_loop_validate.py -q` after its frozen
  tests exist
- Spec changes: 1.1 records the ADR impact check; 1.2 adds the task-tree hash
  check
- Blueprint changes: WU-2/WU-3 public contracts, `FormatError.kind`, outcome and
  termination vocabulary, loop-owned feedback cap, verifier acceptance tests,
  OpenRouter/canary contracts, `Usage.is_byok`, native-basis canary,
  client-owned truncation, and live provider-tag matching; the 1,804-line module
  split is deferred to WU-6
- Open items: WU-4 real ten-task corpus and `run_toolchain_checks`; WU-2
  verifiers leave `findings` empty, so WU-4 must populate normalized findings
  before the initial parity check can be honest. Added files under protected
  directories are deferred to Phase 4 failure-mode coverage. The measured grid
  still requires the probe, pilot, report, and a fresh budget check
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
