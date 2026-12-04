# Progress: Agent-loop verification benchmark

- Phase: Complete (merged and archived)
- Spec: 007
- Branch: docs/007-archive (archive PR); feature branch merged at `8138d14`
  (PR #20) and deleted on origin
- PR: #20 https://github.com/RSGzen/Strictr/pull/20 (merged)
- Archive branch: docs/007-archive; archive PR pending owner review
- Last gate: final read-only audit READY on ACs and evidence at `90252f6`;
  final report at `3ef13b2`; 100 runs, 98 resolved, raw 48/50 and compact 50/50;
  0 tool false passes; 2 T08 raw task false passes; compact feedback larger in
  every family; 5-turn sensitivity recorded; budget $0.0181. Archive gate at
  `440bda6`: 738 passed, 9 skipped; format, lint, strict types, and traceability
  ok
- Owner decisions (2026-12-04): the module split is deferred to a follow-up
  refactor; the `AGENTS.md` status is updated in this archive PR; the added-file
  protected-path residual is accepted and documented in the blueprint. Closeout
  docs are committed at `0c59a50`
- Frozen tests: WU-1 at `35174e6`; WU-2 at `abdadf8`; WU-3 at `eab7472` plus
  `e318ed1`; WU-4a at `63489c2`; WU-5 at `8a968fd` plus `d09f4fc`; the
  task/tool false-pass and report-evidence addenda are at `cffadc1`/`3ef13b2`
- Next command: merge the archive PR.
- Spec changes: 1.1 ADR impact; 1.2 task-tree hash; 1.3 hidden test prefix
  `test_007_hidden_`; 1.4 third lint task instead of syntax; 1.5 16k output cap;
  1.6 closeout decisions
- Blueprint changes: WU-2/WU-3 public contracts, `FormatError.kind`, outcome and
  termination vocabulary, loop-owned feedback cap, verifier acceptance tests,
  OpenRouter/canary contracts, `Usage.is_byok`, native-basis canary,
  client-owned truncation, live provider-tag matching, hidden-prefix convention,
  toolchain findings normalization, WU-5 probe/report/analysis semantics,
  tool-false-pass report behavior, 16k cap, and deferred module split
- Corpus: ten tasks, 3 lint / 2 type / 2 test / 1 boundary / 2 mixed; each has
  visible and hidden tests, reference, cheat, and three mutants; initial
  findings are derived from the real raw arm
- Measured result: token reduction is not supported on this corpus; compact
  feedback is larger in every family; raw resolves 48/50 and compact 50/50; the
  two raw T08 failures are hidden-only task false passes, not verifier false
  passes. The report is valid and exits 0; no tool false pass was observed
- Open items: the module-split follow-up refactor only; no 007 work remains. The
  added-file protected-path residual is accepted. The measured grid spend is
  $0.0181; probe/canary and the aborted 8192-cap attempt are separate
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
- 2026-12-04: Phase 3 WU-4a implemented at `9378f95`. Full gate 682 passed,
  9 skipped. The toolchain runs all checks independently; raw/Strictr findings
  are normalized; the real mini-corpus validates offline. Spec 1.4 replaces the
  syntax task with a third lint task because the raw baseline has no Tier 0
  equivalent for honest parity.
- 2026-12-04: WU-4b corpus committed at `2807e9e`: ten tasks, 116 files, three
  mutants each, visible/hidden tests, reference, cheat, and derived hashes.
  `--validate-corpus` passes all ten. The fixture repos are excluded from root
  pytest collection. WU-5 remains: probe, pilot, measured grid, and report.
- 2026-12-04: Phase 2 WU-5 tests frozen at `8a968fd`: probe, pilot, measured
  grid, analysis, report, redaction, and exit codes. All 47 fail with
  `NotImplementedError`; no behavior implemented. The spec is authoritative on
  tool false passes: the report records them and the process exits 1.
- 2026-12-04: Phase 3 WU-5 implemented at `f3a228c`; the survival expectation
  correction is `d09f4fc`. Full gate 729 passed, 9 skipped. The probe completed
  30 samples and the pilot resolved 4/4 runs with no false passes. A pilot
  exposed float token sums in task aggregation; fixed at `20cbdf4` by keeping
  token sums integral and attaching family/difficulty.
- 2026-12-04: The first live measured grid aborted on a model response
  truncated at 8192 tokens and wrote no report. Fixed at `fc022a6`: the cap is
  16384 (spec 1.5), a truncated run is recorded as invalid, and the grid
  continues instead of discarding all 100 runs. Corpus validation remains green.
  The measured grid restarted in the background.
- 2026-12-04: Initial measured grid completed (superseded by the reproducible
  rerun). Raw and compact both resolved 47/50; compact feedback was larger in
  every family; T08 produced six visible-pass/hidden-fail task false passes;
  there were zero tool false passes. Spend was $0.0217. The first report double-counted hidden-only failures as tool false
  passes; fixed at `cffadc1` and the report was regenerated from saved runs and
  now exits 0. Durable docs now record the negative token result. Full gate
  731 passed, 9 skipped.
- 2026-12-04: Phase 5 read-only audit returned NOT READY. Mechanical gate,
  AC-tagged tests, corpus validation, redaction, and claims are green. Open
  findings: (1) report provenance mixes the run commit `fc022a6` with the later
  classifier commit `cffadc1`; (2) per-turn and per-call evidence is not
  persisted in report runs; (3) a measured budget stop would return 2 without
  the required partial report; (4) the committed Markdown omits survival and
  sensitivity; (5) the 3,997-line module split is still deferred; (6) status
  lines in `AGENTS.md`, `spec.md`, `blueprint.md`, and `evaluation.md` need a
  closeout update. No files were changed by the audit.
- 2026-12-04: Audit fixes committed at `b41edda`. `run_record` now saves
  initial and per-turn feedback characters/hashes, outcomes, edit paths,
  verification status/tier/truncation, generation ids, finish reasons, and
  per-call usage; the report adds Survival, Sensitivity, baseline caveat, and
  spend scope; a budget stop writes an incomplete partial report. Full gate
  733 passed; probe regenerated; measured grid rerunning at the same commit for
  reproducible provenance.
- 2026-12-04: Reproducible rerun completed at `b41edda` and the report is
  published at `6d24f00`: 99/100 resolved, raw 49/50, compact 50/50, one T08
  task false pass, zero tool false passes, $0.0181 grid spend. Per-turn
  evidence is present. The report is valid and exits 0.
- 2026-12-04: Re-audit found report rendering/evidence gaps. Fixed at
  `3ef13b2`: survival string-key rendering, 5-turn sensitivity, UTF-8 bytes,
  tool versions, actual preflight pricing/quantization, per-resolved costs,
  JSON re-rendering, `@pytest.mark.skip` rejection, and missing failure-mode
  tests. Agent-loop tests 235 passed. Final probe and measured grid are running
  at `3ef13b2`; the previous report is superseded.
- 2026-12-04: Final measured grid and report published at `90252f6`; final
  read-only audit is READY on ACs and evidence. It verified 48/50 raw versus
  50/50 compact, two raw T08 task false passes, zero tool false passes,
  compact feedback larger in every family, full per-turn evidence, survival,
  5-turn sensitivity, tool versions, actual prices, and clean redaction/scope.
  Only owner decisions remain: module split/deferral, `AGENTS.md` status, and
  added-file protected-path residual.
- 2026-12-04: Owner accepted all three closeout decisions: defer the module
  split to a follow-up refactor, update `AGENTS.md`, and accept the added-file
  protected-path residual. Closeout docs, README, spec revision 1.6, and the PR
  body are prepared.
- 2026-12-04: PR #20 merged as `8138d14`; local `main` fast-forwarded and the
  remote feature branch deleted. Created `docs/007-archive`, moved the spec to
  `specs/archive/007-agent-loop-benchmark/`, set status `done`, recorded the
  retrospective, and updated README/AGENTS/evaluation/changelog. Archive gate
  at `440bda6`: 738 passed, 9 skipped; traceability ok. Archive PR pending owner
  review.
