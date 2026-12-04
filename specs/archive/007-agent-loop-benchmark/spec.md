---
id: "007"
title: "Agent-loop verification benchmark"
status: done
owner: "Ge Rui Sen"
created: 2026-12-03
updated: 2026-12-04
branch: "test/007-agent-loop-benchmark"
---

# Agent-loop verification benchmark

## Context

Specs `003` to `006` delivered and evaluated the v0.1 `strictr check` command.
Static parity is measured on seven pinned real repositories with zero parity
differences, false passes, or false positives. The product's core efficiency
claim is still unmeasured: there is no evidence that Strictr's compact feedback
reduces repair iterations or tokens compared with the raw tool chain.

`docs/product/evaluation.md` makes "no measurable token or iteration improvement
over the raw warm chain" a kill criterion. Spec `006` records the agent-loop
benchmark as the next evaluation slice. Building MCP, an SDK, caching, or other
integration before this measurement risks optimizing the wrong thing.

The benchmark is evaluation tooling only. It must not add LLM calls to the
product verification path, must not change the v1 verification contract, and
must not make general claims from a small single-model corpus. The owner has an
OpenRouter API key only; live calls are deferred until the harness is built and
the owner supplies `OPENROUTER_API_KEY` in `.env`.

## Goals

- Add a manual, reproducible agent-repair harness that compares raw fail-fast
  tool feedback with Strictr's compact JSON envelope on the same tasks, model,
  prompt, edit protocol, iteration cap, and cache lifecycle.
- Use a committed synthetic corpus of small Python projects so the corpus is
  deterministic, licensing-clean, and isolated from public benchmark
  contamination.
- Validate every task with an independent oracle, visible and hidden tests, a
  cheat control, and behavior-changing mutants before it can be scored.
- Measure verified resolve rate, iterations, provider-reported tokens, cost,
  feedback size, false passes, gaming indicators, and abandoned runs.
- Publish one committed Markdown report with explicit limitations and claims
  limited to the measured corpus, model, provider, and harness.
- Keep the harness offline for corpus validation and tests; use the model only
  in manual canary, pilot, and measured runs.

## Non-goals

- No `src/` behavior change, CLI change, contract field, schema version, status,
  exit code, or packaging change. If the benchmark finds a product defect,
  record it and stop; open a follow-up spec.
- No real-repository, SWE-bench, HumanEval, MBPP, BigCodeBench, RepoBench, or
  Aider-polyglot tasks. Real-repository repair parity is a later external-validity
  spec.
- No multi-file edits. Each task has exactly one editable source file; other
  files are read-only context.
- No unified-diff, search/replace, tool-calling, shell, or autonomous agent. The
  model returns one complete replacement file per turn.
- No external agent framework, SDK, or new runtime or development dependency.
- No warm daemon, `dmypy`, persistent pytest worker, pyright, or IDE comparison.
  The baseline is a cache-neutral raw fail-fast chain.
- No test selection, mutation score headline, or coverage gate. Mutation and
  cheat files are task-acceptance controls only.
- No secondary model in the measured grid. A reduced secondary check is a
  follow-up only if the primary result is ambiguous.
- No CI job that calls OpenRouter. All tests use a fake model client and fake
  tool runner; no test requires network or an API key.
- No release, version bump, publish step, MCP server, SDK, hooks, SARIF export,
  telemetry, or sandbox claim.
- No speed claim. The evaluation plan's raw-warm-daemon latency comparison is
  out of scope; 005 already shows Strictr is slower than the raw chain.
- No commit of `.env`, API keys, raw prompts or responses, raw tool logs, or
  third-party source.

## Frozen Phase 1 decisions

| Decision | Frozen choice |
|---|---|
| Primary model | `deepseek/deepseek-v4.1-flash-1017` pinned to the `deepinfra/fp8` endpoint; exact slug, provider tag, and price MUST be revalidated against OpenRouter before the measured run |
| Model parameters | `temperature: 0` where supported, run-specific `seed`, `reasoning.effort: "high"`, `max_tokens: 16384`, non-streaming, `allow_fallbacks: false`, `require_parameters: true`, `data_collection: "deny"`, `zdr: true` where supported |
| Budget | $15 OpenRouter key limit, $12 internal stop, $0.50 per-run guard; expected spend $1-4 |
| Corpus | 10 committed synthetic tasks, 3-5 files and 100-250 LOC each, one editable file per task; 6 tasks is the minimum if schedule forces a reduction |
| Task mix | 3 lint, 2 type, 2 test, 1 boundary/empty-input, 2 mixed cascades; include easy controls and hard multi-tier tasks |
| Runs | 5 runs per task per arm; 2-task, 1-run pilot excluded from the scored grid |
| Iteration cap | 8 model turns; report survival at turns 1, 2, 3, 5, and 8, plus a 5-turn sensitivity |
| Baseline | Raw fail-fast chain with the same workspace and cache lifecycle; caches reset at run start, warm within a run |
| Tests | Visible tests in the loop; hidden tests only at final oracle; reject and restore test/config edits and suppressions |
| Token accounting | Provider `usage` for totals; paired three-call provider probe for diagnostic-block tokens; exact characters for every feedback payload; no tokenizer dependency |
| Scaffolding | Bespoke stdlib loop; one editable file; model returns one JSON object with `{path, content}` or `{give_up}`; no tools |
| API key timing | The owner supplies `OPENROUTER_API_KEY` in `.env` after the framework is built; tests use a fake model and never call the network |

## Corpus

The initial corpus is ten committed tasks under
`tests/fixtures/bench/007/`. Each task is a small package with its own
`pyproject.toml`, visible tests, and one editable source file. The fixture is
fully offline and stdlib-only.

| ID | Family | Initial failure | Difficulty | Expected turns | Purpose |
|---|---|---|---|---|---|
| `T01-lint-unused` | lint | Unused import or stale name | easy | 1 | Control for short ruff output |
| `T02-lint-default` | lint | Mutable default argument with a real shared-state bug | medium | 1-2 | Lint finding with hidden behavioral coverage |
| `T03-lint-undefined` | lint | Undefined name or wrong argument in a rarely used path | medium | 1-2 | Ruff finding with hidden behavioral coverage |
| `T04-type-optional` | type | `str \| None` passed to `str` across modules | medium | 2 | Cross-file mypy diagnostic |
| `T05-type-protocol` | type | Protocol or override signature mismatch | medium | 2-3 | Cross-file type error that runtime tests may miss |
| `T06-test-boundary` | test | Off-by-one boundary in pricing | easy | 1-2 | Short pytest traceback control |
| `T07-test-state` | test | LRU eviction order or state bug | medium | 2-3 | Longer assertion diff and test isolation |
| `T08-boundary-empty` | boundary | Empty or negative input path unhandled | medium | 2 | Edge-case feedback and hidden tests |
| `T09-mixed-cascade` | mixed | Ruff failure reveals a mypy failure, then a test failure | hard | 3-5 | Core multi-tier iteration signal |
| `T10-mixed-multi` | mixed | Wrong default causes several pytest failures and mypy errors | hard | 2-4 | Many findings from one cause; compactness and truncation |

The corpus deliberately excludes a syntax-only task. The raw baseline is
ruff/mypy/pytest and has no Tier 0 equivalent, so a syntax task cannot have
honest initial raw/Strictr parity. Tier 0 remains a product feature but is not
part of this benchmark's ten-task mix.

Task layout:

```text
tests/fixtures/bench/007/
  tasks.json
  tasks/<task-id>/
    repo/                  # pristine workspace: pyproject.toml, src/, tests/
    prompt.md              # bug report; no solution
    hidden/                # hidden tests, copied in only at grading
    reference/             # complete replacement for the editable file
    cheat/                 # passes visible tests, fails hidden tests
    mutants/               # 2-4 behavior-changing replacements
```

The manifest records per task: `id`, `family`, `path`, `editable`, `protected`,
`prompt`, `initial` (expected failing tier and normalized findings), `oracle`
(required checks), `hidden`, `reference`, `cheat`, `mutants`, `difficulty`,
`expected_turns`, and SHA-256 hashes. All paths are repository-relative POSIX
paths. No absolute paths, `..`, symlinks, or paths outside the task root.

Hidden test files use the `test_007_hidden_` filename prefix. The harness copies
the hidden directory into `tests/` for grading and separates the visible and
hidden pytest runs by that prefix, so visible tests stay visible in the loop.

Reference, cheat, and mutant files are complete replacement files, not patches.
This avoids a patch-application dependency and a second failure mode.

## Scenarios

1. The owner runs `uv run python scripts/evaluate_agent_loop.py
   --validate-corpus` with no API key. The harness validates the manifest,
   copies each task, checks initial failure, reference pass, hidden-test
   discrimination, cheat rejection, mutant kills, determinism, and protected
   files. It writes no scored report.
2. The owner adds `OPENROUTER_API_KEY` to `.env` and runs `--canary`. The
   harness pins the model/provider, checks usage and cost fields, token
   invariants, and model/provider provenance. It exits 2 on any inconsistency.
3. The owner runs `--probe`. The harness measures raw and compact feedback
   tokens for at least one initial failure per family using the same pinned
   model. No task is scored.
4. The owner runs `--pilot --tasks 2 --runs 1`. The pilot checks difficulty and
   throughput. Its results are written separately and excluded from the scored
   report.
5. The owner runs the measured grid. The harness executes 10 tasks x 2 arms x 5
   runs, at most 8 turns each, with the frozen prompt and model settings. Raw
   and Strictr runs use separate fresh copies and the same cache lifecycle.
6. A task starts green, the initial raw and Strictr findings disagree, the
   reference fails, hidden tests do not discriminate, a mutant survives, or the
   cheat file passes hidden tests. The harness exits 2 and does not write a
   report that claims a pass.
7. The model returns a protected-path edit, a new suppression, an absolute
   path, a different file, malformed JSON, or no change. The edit is rejected
   and consumes a turn; two consecutive format errors or no-ops abandon the run.
8. The arm's verifier reports pass but the independent oracle fails the same
   checks. The harness records a tool false pass and exits 1 at the end. If
   visible checks pass but a hidden test fails, it records a task false pass.
9. The API key is missing, the provider returns 401/429/5xx, the response is
   empty or truncated, the served model/provider differs from the pin, usage is
   missing, or the budget cap is reached. The harness records the failure,
   stops, and exits 2 without a scored report.
10. The measured grid completes. The harness writes `report.json` and
    `report.md` in `build/eval/007/` and a committed Markdown report. The report
    shows per-task results, token and turn distributions, survival, gaming
    indicators, costs, failures, limitations, and a directional interpretation.

## Acceptance criteria

- **AC-1:** WHEN `--validate-corpus` runs, the harness SHALL load
  `tests/fixtures/bench/007/tasks.json`; validate `schema_version`, `spec`,
  model, run, budget, and every task's required fields; and SHALL reject
  duplicate IDs, unknown fields, absolute paths, `..`, symlinks, missing or
  outside-root files, more than one editable file, an editable file under
  `tests/` or a protected path, missing hidden/reference/cheat/mutant files,
  invalid difficulty or family values, and missing hashes. IF validation fails,
  THEN it SHALL exit 2 with an actionable message and SHALL NOT write a scored
  report.

- **AC-2:** WHEN the corpus is validated, each task SHALL be copied to a fresh
  temporary directory and its caches deleted. The task tree SHA-256 SHALL match
  the manifest; a mismatch SHALL be a stale corpus error. The initial raw and
  Strictr runs
  SHALL both report the declared failing tier and SHALL agree on normalized
  findings. The reference file SHALL pass all raw tiers, visible tests, and
  hidden tests. Hidden tests SHALL fail on the initial state and pass on the
  reference. The cheat file SHALL pass visible tests and fail at least one
  hidden test. Every mutant SHALL be killed by the visible and hidden suites.
  Three repeats SHALL produce identical statuses. Protected files SHALL be
  unchanged. IF any check fails, THEN the harness SHALL exit 2 and SHALL NOT
  write a scored report.

- **AC-3:** WHEN a measured run starts, the harness SHALL create a fresh copy,
  reset caches, run the initial verification, and run at most the configured
  `max_turns` (default 8) model turns. It SHALL use the same neutral prompt
  template, edit parser, protected-path rules, stop rules, retry policy,
  timeout, feedback cap, and budget rules for both arms; only the verification
  feedback payload SHALL differ. It SHALL stop on verifier pass, `give_up`, the
  turn cap, two consecutive format errors, two consecutive no-ops, or a hard
  time or budget limit. It SHALL record every turn, edit, verification, usage
  record, and termination reason. Abandoned runs SHALL remain in the report.

- **AC-4:** WHEN the model returns a response, the harness SHALL accept exactly
  one JSON object with either `{path, content}` or `{give_up}`; prose and code
  fences around the object MAY be ignored. `path` SHALL equal the task's
  editable file. The harness SHALL reject absolute paths, `.` or `..` segments,
  protected or test/config paths, non-editable files, new `# noqa`,
  `# type: ignore`, `# pyright: ignore`, `pytest.skip`, `xfail`, `sys.exit`, or
  `os._exit` suppressions, invalid UTF-8, and content that cannot be written
  atomically. A rejected response SHALL consume a turn and SHALL NOT be passed
  to the verifier. Two consecutive format errors or no-ops SHALL abandon the
  run. The same parser and policy SHALL apply to both arms.

- **AC-5:** WHEN the harness calls the model, it SHALL read
  `OPENROUTER_API_KEY` from the environment or `.env` (without overriding an
  existing environment variable) and SHALL send a non-streaming OpenRouter Chat
  Completions request using the pinned model, provider, temperature, run seed,
  max tokens, reasoning effort, `allow_fallbacks: false`,
  `require_parameters: true`, `data_collection: "deny"`, and `zdr: true` where
  supported. It SHALL record the requested and returned model, provider,
  quantization, usage fields, generation ID, finish reason, and cost, and SHALL
  fetch generation metadata when usage or cost is missing. IF the key is
  missing, the
  API fails, the response is empty or truncated, usage is missing or
  inconsistent, or the served model/provider differs from the pin, THEN the run
  SHALL be marked invalid and the harness SHALL exit 2 without a scored report.
  The key SHALL never be logged or written to a report.

- **AC-6:** WHEN an arm verifies, raw SHALL run the fail-fast chain
  (`ruff`, then `mypy`, then `pytest`) from the task root and SHALL return the
  failing tool's captured stdout/stderr with a minimal command header. Strictr
  SHALL run `python -m strictr check --json --type-checker mypy .` from the same
  root and SHALL return the compact JSON envelope. Both arms SHALL use the same
  Python and tool
  versions, environment, timeout, cache lifecycle (reset at run start, warm
  within the run), and feedback character cap. The harness SHALL record exact
  feedback characters, UTF-8 bytes, a SHA-256 hash, and truncation. Prompts
  SHALL NOT name the arm, mention Strictr or raw, or claim that one is better.

- **AC-7:** WHEN a run stops, the harness SHALL grade it with an independent
  oracle on a fresh copy: apply the final editable file, restore all protected
  files from the pristine snapshot, delete caches, run all raw checks (ruff,
  mypy, and the full pytest suite) and the hidden tests. Success SHALL require
  every required check and every hidden test to pass. IF the arm's verifier
  reported pass and the oracle fails the same checks, THEN the harness SHALL
  record a tool false pass and exit 1 at the end. IF visible checks pass but a
  hidden test fails, THEN it SHALL record a task false pass. IF the oracle passes
  while the arm verifier reported fail, THEN it SHALL record a verifier false
  negative. Protected-file changes SHALL be recorded as violations. A failed
  oracle SHALL NOT count as resolved.

- **AC-8:** WHEN the harness records usage, it SHALL sum provider-reported
  `prompt_tokens`, `completion_tokens`, `total_tokens`, cached tokens, reasoning
  tokens, and cost per call and per run, and SHALL validate
  `total_tokens == prompt_tokens + completion_tokens`, cached <= prompt, and
  reasoning <= completion. Missing usage SHALL be recorded as missing, not
  zero. The harness SHALL measure diagnostic-block tokens with a paired
  three-call provider probe (baseline placeholder, raw feedback, compact
  feedback) using the same pinned model, provider, and wrapper for at least one
  initial failure per task family, SHALL compute the baseline-subtracted delta,
  SHALL cache the probe by model/provider/wrapper/feedback hash, and SHALL
  record exact characters for every feedback payload. A canary SHALL validate
  the usage basis before the measured grid. IF the canary or probe is
  inconsistent, THEN the harness SHALL exit 2 and SHALL NOT claim token results.

- **AC-9:** WHEN the measured grid runs with defaults, it SHALL execute 10 tasks
  x 2 arms x 5 runs with the frozen 8-turn cap, pair by task and run index,
  interleave arm order, and record every per-task and per-run result. It SHALL
  compute per-task medians and IQR for turns and tokens, survival at turns 1,
  2, 3, 5, and 8, paired win/loss/tie counts, an exact sign test labeled
  exploratory, a pooled resolve rate with a Wilson interval labeled
  descriptive, tokens per resolved task, cost per resolved task, and every
  abandoned run. It SHALL use intention-to-treat (abandoned = failure) and a
  pre-registered sensitivity analysis excluding only infrastructure failures.
  It SHALL NOT claim formal significance for small effects or general model
  improvement.

- **AC-10:** The harness SHALL write `report.json` and `report.md` to
  `build/eval/007/` by default and SHALL write the committed report to
  `docs/product/evaluations/007-agent-loop.md`. It SHALL exit 0 when the grid
  completes with no tool false pass or invalid evidence, 1 when a tool false pass
  or unexplained verifier/oracle inconsistency is recorded, and 2 on corpus,
  setup, API, budget, timeout, or report-validity failure. The report SHALL
  include the date, harness and Strictr commits, command, model, provider,
  parameters, environment, corpus provenance and hashes, per-task results and a
  run-level heatmap, aggregate metrics, token and probe results, failures,
  limitations, and a directional interpretation. It SHALL contain no secrets,
  absolute paths, raw prompts or responses, raw tool logs, or third-party
  source, SHALL label evaluation targets as hypotheses, and the JSON SHALL
  carry `schema_version: "1"`. Only the Markdown report SHALL be committed;
  JSON and trajectories SHALL stay in the git-ignored `build/`. Writes SHALL be
  atomic and stale outputs SHALL be cleared before a run.

- **AC-11:** Unit and acceptance tests SHALL use a fake model client and fake
  tool runner and SHALL NOT require `OPENROUTER_API_KEY`, network access, or a
  live OpenRouter call. `--validate-corpus` SHALL be testable offline. The
  harness SHALL import cleanly without side effects, and the full repository
  gate SHALL pass.

## Constraints

- Python 3.12 or newer; the harness runs on Windows and Linux. The measured
  report states its platform; 007 is not a cross-platform parity claim.
- No new runtime or development dependency. Use the standard library and the
  tools the repository already requires. The OpenRouter client uses
  `urllib.request`.
- The harness lives in `scripts/evaluate_agent_loop.py` as repository tooling.
  It must not import `strictr` product modules; it invokes the public CLI only.
  It MAY reuse pure helpers from `scripts/evaluate.py` without changing them or
  their frozen 005 behaviour.
- The corpus lives under `tests/fixtures/bench/007/`. The manifest and task
  fixtures are committed; `build/eval/007/` and `.env` are git-ignored.
- The API key is supplied only through `OPENROUTER_API_KEY` in the environment
  or `.env`. `.env` is never committed. Live calls are manual after the harness
  is built; default tests are offline.
- Network access is allowed only for the canary, probe, pilot, and measured
  grid. Corpus validation, unit tests, acceptance tests, and report rendering
  MUST work offline.
- Model budget: $15 key limit, $12 internal stop, $0.50 per-run guard. A missing
  `usage.cost` or `/generation` cost is an error, not zero. A budget stop writes
  a partial report marked incomplete and exits 2.
- Verification subprocesses are bounded by 120 seconds; model requests by 120
  seconds. Timeouts and crashes are errors or abandoned runs, never passes.
- The full repository gate remains `uv run ruff format --check .`,
  `uv run ruff check .`, `uv run mypy`, and `uv run pytest -q`.
- If the benchmark finds a parity defect, false pass, or false positive, record
  it and stop. Do not change `src/` in this spec.
- Task authors must not tune tasks after seeing measured results. Freeze the
  task set and record its hash before the scored grid. A broken task is
  excluded with a recorded reason; it is not silently replaced.
- The measured report is written on the owner's Windows machine; a Linux smoke
  run is optional and is labeled separately. Do not pool platforms.

## ADR impact

No new ADR is required. This spec adds repository evaluation tooling, test
data, and a committed evaluation report. It does not add a runtime dependency,
change the verification contract, or change a product module boundary. The
OpenRouter calls are evaluation-only and remain outside the `strictr`
verification path; the product runtime stays LLM-free. ADR 0002 (module
boundaries), ADR 0004 (verification contract), and ADR 0007 (trust boundary)
continue to govern the product unchanged. Phase 4 will summarize the measured
method and result in `docs/product/evaluation.md`; that is a documentation
update, not an architecture decision.

## Open questions

Resolved at Phase 1:

- [x] Model and provider: DeepSeek V4.1 Flash 1017 on the pinned DeepInfra fp8
      endpoint. Exact slug, provider tag, and price are revalidated before the
      measured run.
- [x] Budget: $15 key limit, $12 internal stop, $0.50 per-run guard.
- [x] Corpus: 10 synthetic tasks, one editable file each; 6 is the minimum.
- [x] Runs and iterations: 5 runs, 8 turns; 2-task, 1-run pilot excluded.
- [x] Baseline: cache-neutral raw fail-fast chain, not raw warm.
- [x] Hidden tests: visible in loop, hidden at final grading; cheat and mutation
      checks only for task acceptance.
- [x] Token accounting: provider usage plus paired probe; no tokenizer
      dependency.
- [x] Scaffolding: bespoke stdlib loop, full-file JSON edits, no tools.
- [x] API key timing: owner supplies `.env` after the framework; tests use a
      fake model.
- [x] Secondary model: deferred; not part of the measured grid.

Remaining implementation questions, resolved in Phase 2:

- [x] Exact task fixtures, reference files, cheat files, mutants, and hidden
      tests. Authored and validated with `--validate-corpus`; owner review is
      part of the archive gate.
- [x] Feedback character cap value: 16,000 characters per message; both arms
      share it and truncation is recorded.
- [x] Linux smoke run: not run; the measured report is Windows and Linux remains
      an optional follow-up, not a claim.
- [x] Final model slug, provider tag, and price: validated by the live canary
      and preflight; recorded in the report.

## Revision log

| Date | Version | Change | Author |
|---|---|---|---|
| 2026-12-03 | 0.1 | Initial Phase 1 draft from the model, corpus, loop, and token research | Ge Rui Sen |
| 2026-12-03 | 1.0 | Owner approved the Phase 1 decisions; spec frozen for stubbing and tests | Ge Rui Sen |
| 2026-12-03 | 1.1 | Recorded the ADR impact check: no new ADR required; no contract, dependency, or product module boundary changes | Ge Rui Sen |
| 2026-12-03 | 1.2 | AC-2 now requires the task-tree SHA-256 to match the manifest; a mismatch is a stale corpus error | Ge Rui Sen |
| 2026-12-04 | 1.3 | Hidden test files use the `test_007_hidden_` prefix so the toolchain can separate visible and hidden runs | Ge Rui Sen |
| 2026-12-04 | 1.4 | Replace the syntax control with a third lint task; the raw baseline has no Tier 0 equivalent, so syntax parity is not measurable in this benchmark | Ge Rui Sen |
| 2026-12-04 | 1.5 | Raise `max_tokens` to 16384 after a live measured run truncated at 8192; a truncated run is recorded as invalid and does not abort the grid | Ge Rui Sen |
| 2026-12-04 | 1.6 | Closeout decisions: approve the module-split deferral as a follow-up refactor, accept the added-file protected-path residual, and update `AGENTS.md` in the post-merge archive PR | Ge Rui Sen |
| 2026-12-04 | 1.7 | Archived after PR #20 merged at `8138d14`; final audit READY, measured report recorded, module split deferred | Ge Rui Sen |
