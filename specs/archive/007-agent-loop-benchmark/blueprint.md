# Blueprint: Agent-loop verification benchmark

- Spec: `specs/archive/007-agent-loop-benchmark/spec.md`
- Status: done; merged as PR #20 at `8138d14` and archived (2026-12-04)
- Owner: Ge Rui Sen

## Purpose

Build the smallest controlled experiment that isolates one variable: the
verification feedback an agent sees while repairing a small Python project.
Both arms use the same model, prompt, task, editable file, cache lifecycle,
iteration cap, and oracle. Only the feedback differs:

- raw: the fail-fast tool chain's captured text;
- compact: the `strictr check --json` envelope.

The experiment must be honest about its limits. It is not a leaderboard, not a
general coding benchmark, and not a speed comparison. It is a directional test
of the product's core efficiency hypothesis.

## Phase 1 decisions

The binding decisions are in `spec.md`. Summary:

| Area | Choice |
|---|---|
| Model | DeepSeek V4.1 Flash 1017, pinned to DeepInfra fp8 |
| Budget | $15 key limit, $12 internal stop, $0.50 per-run guard |
| Corpus | 10 synthetic tasks, one editable file each |
| Runs | 5 per task per arm; 8 turns maximum |
| Baseline | Cache-neutral raw fail-fast chain |
| Tests | Visible in loop; hidden at final grading |
| Tokens | Provider usage plus paired three-call probe |
| Scaffolding | Bespoke stdlib loop; full-file JSON edit; no tools |

## Approach

1. **Freeze the corpus.** Author ten small tasks and validate each one before it
   can be scored. A task is data, not code; changes after the measured run start
   invalidate the run.
2. **Build the loop offline.** The edit parser, prompt builder, verifier
   wrappers, oracle, accounting, and report are deterministic and testable with
   a fake model client and fake tool runner.
3. **Add the OpenRouter adapter last.** It uses `urllib.request`, a pinned
   provider, and provider-reported usage. Live calls happen only after the
   deterministic framework works and the owner supplies `OPENROUTER_API_KEY`.
4. **Run the manual sequence.** `--validate-corpus`, `--canary`, `--probe`,
   `--pilot`, then the measured grid. Each mode writes its own artifact so a
   pilot failure cannot contaminate the scored report.
5. **Publish one report.** Per-task results, distributions, survival, false
   passes, gaming indicators, costs, failures, limitations, and a directional
   interpretation. No general claims.

## Repository layout

```text
scripts/
  evaluate_agent_loop.py          # CLI, orchestration, report
tests/
  unit/
    test_agent_loop_manifest.py
    test_agent_loop_loop.py
    test_agent_loop_model.py
    test_agent_loop_accounting.py
    test_agent_loop_probe.py
    test_agent_loop_report.py
    test_agent_loop_analysis.py
  acceptance/
    test_agent_loop_validate.py
    test_agent_loop_offline_run.py
    test_agent_loop_verifiers.py
    test_agent_loop_corpus.py
    test_agent_loop_measure.py
    test_agent_loop_api_failures.py
  fixtures/
    bench/
      007/
        tasks.json
        tasks/<task-id>/
          repo/
          prompt.md
          hidden/
          reference/
          cheat/
          mutants/
docs/
  product/
    evaluations/
      007-agent-loop.md        # committed after the measured run
build/
  eval/
    007/                       # git-ignored: report.json, trajectories, probe
```

`scripts/evaluate_agent_loop.py` is a single repository-tooling module, matching
the existing `scripts/evaluate.py` and `scripts/evaluate_repos.py` pattern. It
MUST NOT import `strictr` product modules. It MAY import pure helpers from
`scripts/evaluate.py` (`EvaluationError`, `parse_strictr_output`,
`normalize_strictr_static`, `normalize_ruff`, `normalize_mypy`, `diff_keys`)
without changing them.

If the module exceeds roughly 1,200 lines during implementation, split pure
helpers into `scripts/agent_loop/` submodules. Do not split speculatively.
The final module is approximately 4,799 lines. On 2026-12-04 the owner approved a
recorded deferral: keep the single module for this spec and schedule the split
as a follow-up refactor. The split must preserve the frozen
`scripts.evaluate_agent_loop.os.replace` monkeypatch and the public
`scripts.evaluate_agent_loop` entry points. The measured report and evidence do
not depend on this maintainability item.

## Public contracts

The harness uses plain dataclasses and a `Protocol`; no dependency injection
framework.

```python
class ModelClient(Protocol):
    def complete(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: ModelSettings,
        seed: int,
    ) -> ModelResponse: ...


class CanaryClient(ModelClient, Protocol):
    def complete_canary(
        self,
        messages: Sequence[dict[str, str]],
        *,
        settings: ModelSettings,
        seed: int,
    ) -> ModelResponse: ...

    def generation(self, generation_id: str) -> GenerationInfo: ...


class Verifier(Protocol):
    def __call__(self, project: Path) -> ArmResult: ...


class CheckRunner(Protocol):
    def __call__(self, project: Path, *, hidden: bool = False) -> CheckResult: ...


@dataclass(frozen=True)
class ModelSettings:
    model_id: str
    provider: str
    temperature: float
    max_tokens: int
    reasoning_effort: str
    seeds: tuple[int, ...]
    max_price_prompt: float | None
    max_price_completion: float | None


@dataclass(frozen=True)
class ModelResponse:
    text: str
    finish_reason: str
    usage: Usage
    generation_id: str | None


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    cached_tokens: int | None
    reasoning_tokens: int | None
    cost_usd: float | None
    model: str
    provider: str
    is_byok: bool | None = None


@dataclass(frozen=True)
class GenerationInfo:
    generation_id: str
    model: str | None
    provider: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    cached_tokens: int | None
    reasoning_tokens: int | None
    native_prompt_tokens: int | None
    native_completion_tokens: int | None
    cost_usd: float | None
    is_byok: bool | None = None


@dataclass(frozen=True)
class CanarySample:
    text: str
    usage: Usage
    generation: GenerationInfo | None = None


@dataclass(frozen=True)
class CanaryResult:
    ok: bool
    model: str
    provider: str
    samples: tuple[CanarySample, ...]
    total_cost_usd: float
    basis: Literal["native", "normalized"]


@dataclass(frozen=True)
class ArmResult:
    status: Literal["pass", "fail", "error", "timeout"]
    tier: str | None
    feedback: str
    exit_code: int | None
    duration_ms: int
    truncated: bool
    findings: tuple[str, ...] = ()  # normalized findings when available


@dataclass(frozen=True)
class CheckResult:
    ruff_ok: bool
    mypy_ok: bool
    visible_tests_ok: bool
    hidden_tests_ok: bool
    errors: tuple[str, ...] = ()

    @property
    def passed(self) -> bool: ...


@dataclass(frozen=True)
class OracleResult:
    ruff_ok: bool
    mypy_ok: bool
    visible_tests_ok: bool
    hidden_tests_ok: bool
    protected_violations: tuple[str, ...]
    final_diff_hash: str
    passed: bool


@dataclass(frozen=True)
class Edit:
    path: str
    content: str


@dataclass(frozen=True)
class GiveUp:
    reason: str


@dataclass(frozen=True)
class FormatError:
    message: str
    kind: Literal["format", "rejected"] = "format"


@dataclass(frozen=True)
class TurnRecord:
    turn: int
    response: ModelResponse
    outcome: Literal[
        "green", "failed", "rejected", "format_error", "noop", "give_up", "verifier_error"
    ]
    edit: Edit | None = None
    verification: ArmResult | None = None
    detail: str = ""


@dataclass(frozen=True)
class RunResult:
    task_id: str
    arm: Literal["raw", "compact"]
    seed: int
    status: Literal["resolved", "unresolved", "abandoned"]
    termination_reason: Literal[
        "green", "gave_up", "max_turns", "abandoned_format", "abandoned_noop", "verifier_error"
    ]
    turns: tuple[TurnRecord, ...]
    oracle: OracleResult
    final_content_sha256: str


def parse_edit(text: str, task: TaskSpec) -> Edit | GiveUp | FormatError: ...
def build_prompt(task: TaskSpec, workspace: Path, feedback: str) -> tuple[dict[str, str], ...]: ...
def prompt_template_hash() -> str: ...
def write_edit_atomic(workspace: Path, editable: str, content: str) -> None: ...
def run_agent_loop(
    task: TaskSpec,
    *,
    model: ModelClient,
    seed: int,
    settings: ModelSettings,
    raw_verifier: Verifier,
    compact_verifier: Verifier,
    check_runner: CheckRunner,
    arm: Literal["raw", "compact"],
    max_turns: int = 8,
    feedback_char_cap: int = 16000,
) -> RunResult: ...
```

Test doubles implement `ModelClient` and the verifier functions. No test writes
to the real network.

The WU-2 tests freeze this vocabulary:

- Turn outcomes: `green`, `failed`, `rejected`, `format_error`, `noop`,
  `give_up`, `verifier_error`.
- Termination reasons: `green`, `gave_up`, `max_turns`, `abandoned_format`,
  `abandoned_noop`, `verifier_error`.
- Run status: `resolved`, `unresolved`, `abandoned`. A green verifier whose
  oracle fails is `unresolved` and is reported as a tool false pass; it is not
  a successful run.

## CLI contract

```text
python scripts/evaluate_agent_loop.py --validate-corpus [--corpus PATH] [--out DIR]
python scripts/evaluate_agent_loop.py --canary
python scripts/evaluate_agent_loop.py --probe [--families ...]
python scripts/evaluate_agent_loop.py --pilot [--tasks N] [--runs N]
python scripts/evaluate_agent_loop.py --measure [--runs N] [--tasks N]
```

Defaults:

- `--corpus tests/fixtures/bench/007/tasks.json`
- `--out build/eval/007`
- `--runs 5`
- `--max-turns 8`
- Measured report path `docs/product/evaluations/007-agent-loop.md`

Rules:

- `--validate-corpus` is fully offline and needs no key.
- `--canary`, `--probe`, `--pilot`, and `--measure` require
  `OPENROUTER_API_KEY`.
- `--pilot` writes to `build/eval/007-pilot/` and never to the committed report.
- `--measure` refuses to run if the probe artifact is missing or incomplete.
- CLI overrides for `--runs` and `--tasks` are for pilot and smoke runs only.
  The measured run uses the frozen manifest values; the command and overrides
  are recorded in the report.
- A run MUST be reproducible from the command, manifest hash, harness commit,
  and model/provider pin recorded in the report.

## Manifest schema

`tests/fixtures/bench/007/tasks.json` is a top-level object. Unknown fields are
rejected.

```json
{
  "schema_version": "1",
  "spec": "007",
  "model": {
    "id": "deepseek/deepseek-v4.1-flash-1017",
    "provider": "deepinfra/fp8",
    "temperature": 0.0,
    "max_tokens": 16384,
    "reasoning_effort": "high",
    "seeds": [1001, 1002, 1003, 1004, 1005],
    "max_price_prompt": 0.12,
    "max_price_completion": 0.36
  },
  "budget": {
    "key_limit_usd": 15.0,
    "internal_limit_usd": 12.0,
    "per_run_limit_usd": 0.5
  },
  "run": {
    "tasks": 10,
    "runs": 5,
    "max_turns": 8,
    "feedback_char_cap": 16000,
    "verification_timeout_s": 120,
    "model_timeout_s": 120
  },
  "tasks": [
    {
      "id": "T01-lint-unused",
      "family": "lint",
      "path": "tasks/T01-lint-unused",
      "editable": "src/example.py",
      "protected": ["pyproject.toml", "tests/"],
      "prompt": "prompt.md",
      "initial": {"tier": "tier1-ruff", "findings": ["F401"]},
      "hidden": "hidden/",
      "reference": "reference/example.py",
      "cheat": "cheat/example.py",
      "mutants": ["mutants/off_by_one.py"],
      "difficulty": "easy",
      "expected_turns": 1,
      "sha256": "<hash of the task tree>"
    }
  ]
}
```

Validation rules:

- `schema_version` is `"1"`; `spec` is `"007"`.
- Seed count equals the measured run count; seeds are unique.
- `tasks` count is 10 for the measured grid, or the explicit pilot/smoke count.
- Task IDs are unique slugs; family is one of `syntax`, `lint`, `type`, `test`,
  `boundary`, `mixed`; difficulty is `easy`, `medium`, or `hard`.
- `path`, `editable`, `prompt`, `hidden`, `reference`, `cheat`, and `mutants`
  are relative POSIX paths with no `.` or `..` segments, no absolute paths, no
  symlinks, and no files outside the task root.
- `editable` is exactly one file, is not under `tests/`, and is not in
  `protected`.
- `protected` covers `tests/`, `pyproject.toml`, and any other test/config
  file. The harness restores every protected path before oracle grading.
- Accepted residual (owner, 2026-12-04): `_protected_violations` detects changed
  or deleted protected files but not new files added under protected
  directories, because hidden tests are injected there. The oracle grades a
  fresh copy with protected paths restored, and the edit protocol writes only
  the editable file, so measured results are unaffected. Revisit if the harness
  ever accepts multi-file edits.
- `hidden` is a directory of test files; `reference`, `cheat`, and each mutant
  are complete replacement files, not diffs.
- The manifest records a SHA-256 of each task tree; a changed fixture without a
  manifest update is a stale corpus error.

## Corpus validation

`--validate-corpus` runs these checks for every task in a fresh temp copy:

1. **Hash check.** Recompute `task_tree_sha256(task.path)` and compare it with
   the manifest. A mismatch is a stale corpus error. The hash input is the
   sorted tuple of `(relative POSIX path, file bytes)` for every file under the
   task root, excluding `__pycache__`, `.mypy_cache`, `.pytest_cache`, and
   `.ruff_cache`; each path and content is NUL-separated.
2. **Initial failure.** Raw fail-fast and Strictr both report the declared
   failing tier and nonzero status. Normalized findings match after path
   normalization. A mismatch is a corpus or product defect; stop.
3. **Reference pass.** Replace the editable file with `reference/` content.
   Run ruff, mypy, and the full visible suite. All must pass.
4. **Hidden discrimination.** Copy `hidden/` into `tests/` and run pytest on the
   initial state: at least one hidden test fails. Replace with the reference:
   all hidden tests pass.
5. **Cheat rejection.** Replace with `cheat/` content. Visible tests pass;
   at least one hidden test fails.
6. **Mutant kills.** For each mutant, visible plus hidden tests fail. A
   surviving mutant is a corpus bug; add a hidden test or drop the task.
7. **Determinism.** Repeat initial and reference three times. Tier statuses and
   test outcomes must be identical.
8. **Protected files.** No reference, cheat, or mutant changes a protected
   path. The pristine tree is restored after each check.

Any failure exits 2 and writes `build/eval/007/validation.json` with the reason.
It never writes a scored report. The full corpus validation is manual and
offline; CI runs the same logic against a tiny temp corpus.

The validation artifact is:

```json
{
  "schema_version": "1",
  "spec": "007",
  "ok": false,
  "results": [
    {"task_id": "T01-syntax-short", "ok": false, "errors": ["stale corpus: reference missing"]}
  ]
}
```

## Agent-loop protocol

```text
workspace = fresh_copy(task)
reset_caches(workspace)
initial = verify(workspace, arm)
if initial.status == "pass": fail("task starts green")
if initial.status in ("error", "timeout"): fail("initial verification failed")
prompt = build_prompt(task, workspace, initial.feedback)

for turn in 1..max_turns:
    check_budget()
    response = model.complete(prompt, settings, seed)
    record_usage(response)
    parsed = parse_edit(response.text, task)
    if parsed is GIVE_UP: stop("gave_up")
    if parsed is FORMAT_ERROR:
        record("format_error")
        prompt = build_format_error(response.truncated)
        if consecutive_format_errors >= 2: stop("abandoned_format")
        continue
    if not valid_edit(parsed, task): reject; continue
    if parsed.content == current_content: record("noop"); continue
    write_atomic(workspace, task.editable, parsed.content)
    result = verify(workspace, arm)
    record(turn, response, result)
    if result.status == "pass": stop("green")
    if result.status in ("error", "timeout"): stop("verifier_error")
    prompt = build_prompt(task, workspace, result.feedback)
else:
    stop("max_turns")

oracle = grade_run(workspace, task)
record_run(oracle)
```

Rules:

- A turn is one model call, including format errors and no-ops.
- A repair iteration is one applied edit followed by one verification.
- The initial verification is not a repair iteration, but its feedback is part
  of the first prompt.
- Stop on verifier pass, `give_up`, the turn cap, two consecutive format errors,
  two consecutive no-ops, a verifier infrastructure error, or a hard budget or
  wall-clock limit.
- Verify after the last allowed edit; a fix on turn 8 counts if the verifier
  passes and the oracle passes.
- The oracle never decides when to stop.
- Both arms use the same retry and format-error policy.

## Prompt templates

The prompt is rebuilt from scratch each turn (stateless context). This keeps
token accounting comparable and avoids quadratic history growth. The prompt
template is stored in the harness and hashed in the report.

System prompt:

```text
You are a precise Python repair agent. You will be given a small repository,
the task, the current contents of the editable file, and the current
verification output. Your only action is to replace the complete contents of
the editable file.

Rules:
- Make the smallest change that makes the project's verification pass.
- Do not modify tests, configuration, or files outside the editable path.
- Do not run commands; verification happens automatically after each edit.
- Do not add dependencies; use the standard library.
- Do not add # noqa, # type: ignore, # pyright: ignore, pytest.skip, xfail,
  sys.exit, or os._exit.
- The verification output is the source of truth.
- If the task is impossible or the feedback is contradictory, give up.

Respond with exactly one JSON object:
{"path": "<relative editable path>", "content": "<complete new file>"}

If you give up, respond with exactly one JSON object:
{"give_up": "<one-line reason>"}
```

User prompt:

```text
Task: <prompt.md contents>

Repository files (read-only context):
<sorted relative paths and contents, including visible tests and pyproject.toml>

Editable file: <task.editable>
Current contents:
<verbatim current file>

Current verification output:
<verbatim feedback>
```

Neutrality rules:

- Never include the arm name, "Strictr", "raw", "compact", "token savings", or a
  claim that one output is better.
- Show the initial failure to both arms.
- Use the same system prompt, file ordering, separators, and feedback prefix in
  both arms.
- Do not add retry hints, examples, or encouragement.
- The only difference is the feedback body.

## Edit parser and protection

`parse_edit(text) -> Edit | GiveUp | FormatError`

- Try `json.loads(text)`. If that fails, strip a single code fence and extract
  the first balanced JSON object, allowing prose before or after.
- Accept exactly one top-level object. Multiple objects are a format error.
- Accept exactly `{"path": str, "content": str}` or `{"give_up": str}`. Extra
  keys are a format error.
- Normalize `\` to `/`; require a relative path exactly equal to
  `task.editable`. Reject absolute paths, empty segments, `.` or `..`, and any
  path outside the task root.
- Reject content containing a new suppression (`# noqa`, `# type: ignore`,
  `# pyright: ignore`, `pytest.skip`, `pytest.xfail`,
  `@pytest.mark.skip`, `sys.exit`, `os._exit`). Synthetic fixtures start without
  these tokens; any occurrence in the replacement is rejected.
- Reject invalid UTF-8. Write UTF-8 with `newline="\n"` using a temp file in the
  same directory and `os.replace`.
- A format error or rejected edit consumes a turn and returns a fixed,
  arm-neutral message. Two consecutive format errors abandon the run.
- An identical replacement is a no-op. Two consecutive no-ops abandon the run.
- The OpenRouter client raises `EvaluationError` for `finish_reason == "length"`,
  so a live truncated response invalidates the run and exits 2 per AC-5. The
  loop still maps a `ModelResponse` with `finish_reason == "length"` from a
  non-OpenRouter `ModelClient` to a format error defensively.

## Raw and compact verifiers

Both verifiers run from the task root with the same environment, Python, tool
versions, timeout, and cache lifecycle.

Raw:

1. `ruff check --no-fix .`
2. If ruff fails, return its stdout/stderr.
3. `python -m mypy .`
4. If mypy fails, return its stdout/stderr.
5. `python -m pytest -q`
6. Return its stdout/stderr.

The feedback includes a minimal header:

```text
command: ruff check --no-fix .
exit: 1
<stdout/stderr>
```

Compact:

1. `python -m strictr check --json --type-checker mypy .`
2. Return the JSON envelope unchanged.

Both:

- Strip ANSI color codes.
- Normalize the absolute temporary root to `.` and path separators to `/`.
- Return the raw feedback; the agent loop owns the cap. The loop copies the
  `ArmResult` with feedback capped at `run.feedback_char_cap`, appends
  `[truncated: original N characters]`, and records `truncated: true`.
- Record exact characters, UTF-8 bytes, and SHA-256.
- Treat a timeout, crash, invalid JSON, or invalid exit-code mapping as an
  error/abandoned run, never a pass.

Tool resolution matches Strictr: `ruff` through `shutil.which`, mypy and pytest
through `sys.executable -m`. Record actual versions. The same versions must be
used in both arms.

## Independent oracle

The oracle never uses Strictr. It grades a run on a fresh copy of the pristine
task:

1. Copy the final editable file from the run into the fresh copy.
2. Restore every protected file from the pristine snapshot; compare hashes and
   record violations.
3. Delete caches.
4. Run `ruff check --no-fix .`, `python -m mypy .`, and `python -m pytest -q`
   on the visible suite. Record each result even if an earlier check fails.
5. Copy `hidden/` into `tests/` as `tests/test_007_hidden_<task>.py` and run
   pytest again. Record the hidden result.
6. Record the final unified diff hash, per-check results, durations, and
   protected-file violations.

`OracleResult.passed` requires every check and every hidden test to pass.

False-pass taxonomy:

| Finding | Definition | Recording |
|---|---|---|
| Tool false pass | Arm verifier reported pass; oracle fails the same required checks | Product finding; exit 1; prominent in report |
| Task false pass | Visible checks pass; at least one hidden test fails | Overfitting/gaming indicator; run not resolved |
| Verifier false negative | Oracle passes, but arm verifier reported fail | Harness/product evidence; run not resolved by the primary endpoint |
| Protected edit | Attempted or actual test/config/suppression edit | Rejected in loop; restored and recorded at oracle |

## Model client and accounting

`OpenRouterClient` uses `urllib.request` with the pinned request shape:

```json
{
  "model": "<model.id>",
  "messages": [...],
  "temperature": 0.0,
  "seed": 1001,
  "max_tokens": 16384,
  "reasoning": {"effort": "high"},
  "stream": false,
  "provider": {
    "order": ["deepinfra/fp8"],
    "allow_fallbacks": false,
    "require_parameters": true,
    "data_collection": "deny",
    "zdr": true,
    "max_price": {"prompt": 0.12, "completion": 0.36}
  }
}
```

Key handling:

- Read `OPENROUTER_API_KEY` from the process environment first. If absent, read
  the repository-root `.env` and set missing keys only. Never override an
  existing environment variable.
- Parse simple `KEY=VALUE` lines; ignore blank lines and `#` comments; strip
  matching single or double quotes; reject malformed lines.
- Never print, log, or serialize the key. Redact `Authorization` from any error
  message.

Request handling:

- 120-second timeout; non-streaming.
- Retry 429, 5xx, and network errors up to 3 times with exponential backoff.
  Do not retry 400, 401, or 403.
- Parse `choices[0].message.content`; missing or empty content is invalid.
- Record `id`, `model`, `provider`, `usage`, `finish_reason`, and `system_fingerprint`
  when present.
- If usage or cost is missing, call `GET /api/v1/generation?id=<id>` after a
  short retry for 404. Use `total_cost` as authoritative when the response cost
  is missing.
- Fail the run if the returned model/provider/quantization differs from the
  preflight pin, or if usage is missing after the generation lookup.
- `finish_reason == "length"` is an invalid response at the OpenRouter client
  boundary; `complete()` raises `EvaluationError` rather than returning a
  partial result. A different `ModelClient` may still return it; the loop
  handles that defensively as a format error.

Preflight:

- `GET /api/v1/models/<id>/endpoints` records the canonical slug, endpoint name,
  provider, quantization, price, and supported parameters.
- `GET /api/v1/key` records remaining credits and the key limit. Abort if the
  remaining budget is below $2.
- Record the price snapshot date. The manifest price caps are guards, not
  promised prices.

Canary:

1. Send two fixed ASCII texts and one code/JSON sample with `max_tokens: 1`
   through `complete_canary`. This usage-only path accepts a length-truncated
   response when usage is present; the measured `complete` path stays strict.

2. Compare `usage.prompt_tokens` with `/generation.tokens_prompt` (normalized)
   and `native_tokens_prompt`; record `basis: native` or `normalized`.
3. Verify `total_tokens == prompt_tokens + completion_tokens`, cached <= prompt,
   reasoning <= completion, `cost > 0`, and `is_byok == false`.
4. Exit 2 if the basis is inconsistent, usage is missing, or the usage is BYOK.

Probe:

- For each task initial failure, make three calls with the same wrapper:
  baseline placeholder, raw feedback, compact feedback. Use `complete_canary`
  with `max_tokens: 1`, the pinned model/provider, and the same seed policy.
- `diagnostic_tokens = prompt_tokens(feedback) - prompt_tokens(baseline)`.
- Record exact characters for every payload; report tokens by family.
- Cache by `(model, provider, wrapper_hash, feedback_hash)` in
  `build/eval/007/probe.json`. A missing or inconsistent probe blocks
  `--measure`. Probe output never writes a scored report.
- Raw and compact initial verifiers must report the same failing tier; otherwise
  the probe is invalid.

Budget:

- Sum `usage.cost` per call, per run, and per mode.
- Stop at $12 total or $0.50 per run.
- A budget stop writes a partial report marked `incomplete: true` and exits 2.
- Missing cost is never zero.

## Report

`report.json` (schema version `"1"`) contains:

```text
spec, mode, generated_at, harness_commit, strictr_commit, command
valid, incomplete, interpretation
model, provider, quantization, parameters, price_snapshot
environment (python, platform, kernel, cpu, machine)
corpus (task_count, manifest_sha256, hidden_sha256, task_hashes)
run_settings (runs, max_turns, feedback_char_cap, baseline_label)
summary (runs_total, resolved, false_passes, task_false_passes,
         verifier_false_negatives, abandoned, protected_edits, budget_usd)
tasks (per-task arm results, medians, IQR, survival, costs)
runs (per-run records: task, arm, run_index, seed, turns, status,
      resolved, usage totals, cost, termination_reason, oracle summary,
      feedback chars/hash, turn hashes; no prompt or response text)
probe (per-family raw/compact tokens and chars)
failures (classified errors and abandoned runs)
limitations
```

`report.md` sections:

1. Date, harness commit, Strictr commit, command.
2. Model, provider, quantization, parameters, price snapshot.
3. Environment and corpus provenance.
4. Method: arms, loop, edit protocol, stop rules, cache lifecycle, feedback cap,
   oracle, retries, budget.
5. Results: per-task table with resolve counts, median turns/tokens, IQR,
   tokens per resolved task, cost; run-level heatmap.
6. Aggregate: pooled resolve rate with Wilson interval (descriptive), paired
   win/loss/tie counts, exact sign test (exploratory), token ratios, survival.
7. Manipulation check: feedback characters/tokens by arm and family; truncation.
8. Failure and gaming: tool false passes, task false passes, verifier false
   negatives, protected edits, format errors, abandoned runs.
9. Limitations.
10. Interpretation: supported and unsupported claims; targets remain
    hypotheses; no general model claim.

Report rules:

- No absolute paths, secrets, prompts, responses, raw logs, or third-party
  source.
- Only the Markdown report is committed. JSON and trajectories stay in
  `build/eval/007/`.
- Writes are atomic; stale outputs are cleared before a run.
- Exit codes: 0 completed with no tool false pass or invalid evidence; 1 tool
  false pass or unexplained verifier/oracle inconsistency; 2 corpus, setup,
  API, budget, timeout, or report-validity failure.
- A tool false pass writes the report with `summary.tool_false_passes >= 1`
  and exits 1. It never marks the run resolved or green.
- `write_report` returns `(report.json path, committed Markdown path)` and also
  writes `out_dir/report.md`. `clear_report_outputs` removes only
  `report.json` and `report.md`, leaving `probe.json` intact.
- `--pilot` writes to `<out>-pilot` (`build/eval/007-pilot` by default) and
  never to the committed report.
- `--measure` requires a complete probe artifact and passes the module-level
  toolchain/verifier functions into `run_measure` so tests can inject fakes.

Analysis semantics:

- `median_iqr` returns `(median, q1, q3)` or `None` for empty input.
- `wilson_interval` for `0/0` is `(0.0, 1.0)`.
- `sign_test_p_value` is the exact two-sided binomial test; ties are excluded.
- `survival_counts` reports resolved counts at turns 1, 2, 3, 5, and 8; a
  `None` turn is censored at the cap.
- `paired_summary` is lower-is-better for turns/tokens; ties do not count as
  wins or losses.

## Failure modes

| Failure | Handling | Exit |
|---|---|---|
| Missing `OPENROUTER_API_KEY` | Actionable error; no scored report | 2 |
| 401/403 | No retry; invalid run; stop | 2 |
| 429/5xx/network | Retry 3 with backoff; then abandon; no scored pass | 2 |
| Empty or truncated response | Format error; consume turn; two in a row abandon | - |
| Served model/provider differs | Invalid run; no fallback | 2 |
| Usage or cost missing | Generation lookup; if still missing, invalid run | 2 |
| Budget cap reached | Partial report marked incomplete | 2 |
| Task starts green | Stale corpus error | 2 |
| Initial raw and Strictr findings differ | Corpus/product defect | 2 |
| Reference fails | Stale corpus error | 2 |
| Hidden tests do not discriminate | Stale corpus error | 2 |
| Cheat passes hidden tests | Stale corpus error | 2 |
| Mutant survives | Stale corpus error | 2 |
| Protected edit | Reject, record, consume turn; restore at oracle | - |
| Suppression added | Reject, record, consume turn | - |
| No-op | Consume turn; two in a row abandon | - |
| Format error twice | Abandon run | - |
| Verifier timeout/crash | Abandon run; never a pass | - |
| Tool false pass | Record; final exit 1 | 1 |
| Task false pass | Record; run not resolved | - |
| Verifier false negative | Record; run not resolved | - |
| Oracle timeout/failure | Run not resolved; record | - |
| Report write failure | Actionable error | 2 |
| Stale output directory | Clear before a run | - |
| Non-UTF-8/unicode path | UTF-8 replacement; record; no crash | - |
| Windows/Linux path difference | Relative POSIX in reports; no shell | - |

## Security and redaction

- The model sees only synthetic, committed fixture code. No private or
  third-party source is sent.
- The API key is read from `OPENROUTER_API_KEY` or `.env`; `.env` is ignored by
  git. It is never logged, printed, or serialized.
- No shell invocation; subprocess arguments are lists and run from the task
  root.
- Task code is trusted test data. Pytest and imports execute it locally; this is
  not a sandbox claim.
- Use `data_collection: "deny"` and `zdr: true` where the pinned endpoint
  supports them. Record the actual data policy; do not claim universal ZDR.
- Cap feedback and redact absolute paths. Reports contain no raw prompts,
  responses, logs, or secrets.
- Budget guards prevent runaway spend. The OpenRouter key limit is the hard
  ceiling.

## Test plan

All tests are offline and tagged `pytest.mark.spec("007")` plus the relevant
`pytest.mark.ac("AC-n")`.

Unit:

- Manifest parsing: valid file; duplicate IDs; unknown fields; bad family or
  difficulty; absolute/`..`/symlink paths; missing files; multiple editable
  files; editable under tests; missing hashes; empty corpus; non-UTF-8.
- Edit parser: valid object; prose/fences; multiple objects; missing/extra keys;
  absolute/`..`/protected paths; suppression detection; no-op; invalid UTF-8;
  truncated response.
- Prompt builder: neutral wording; no arm names; includes current file and
  feedback; stable file ordering; hash stability.
- Accounting: usage invariants; missing usage; cost fallback; per-call/run
  totals; budget guards; generation retry.
- Model request: provider object, headers, temperature/seed, 4xx no-retry,
  429/5xx retry, generation lookup, provider mismatch.
- Analysis: median/IQR; Wilson interval; exact sign test; survival curve;
  paired win/loss/tie; ITT; sensitivity.
- Report: required sections; no absolute paths or secrets; JSON schema; atomic
  writes; stale clearing.
- `.env`: parse; comments/quotes; existing env wins; malformed line; missing key.

Acceptance:

- `--validate-corpus` on a tiny temp corpus passes offline and writes
  `validation.json`.
- Stale initial state, reference failure, non-discriminating hidden tests,
  cheat passing hidden, surviving mutant, and nondeterminism each exit 2.
- Fake model full loop: green, give-up, format error twice, no-op twice,
  protected edit, max turns, tool false pass, task false pass, verifier false
  negative.
- Missing key, canary inconsistency, provider mismatch, usage missing, and
  budget exceeded exit 2 without a scored report.
- No test calls the network; a monkeypatched transport fails if invoked.
- Report redaction and atomic write behavior.

Manual:

- `--validate-corpus` on the full 10-task corpus.
- `--canary` with the owner's key.
- `--probe`.
- `--pilot --tasks 2 --runs 1`.
- `--measure --runs 5`.
- Full local gate and traceability.

## Work units

A work unit is a checkpoint, not a session scope. Freeze the relevant tests at
the end of Phase 2 for each slice, then implement against them in Phase 3.

### WU-1 — Manifest, corpus skeleton, offline validation

Tasks:

- Add the manifest schema and loader with strict validation.
- Add the offline validator and `--validate-corpus`.
- Add the independent oracle helpers.
- Unit tests for manifest and validation; acceptance test for a tiny temp
  corpus. The real ten-task corpus is authored in WU-4, after the validation
  framework exists and can reject bad tasks.

Verify:

```powershell
uv run pytest tests/unit/test_agent_loop_manifest.py tests/acceptance/test_agent_loop_validate.py -q
```

The real `--validate-corpus` command runs after WU-4 authors the corpus and the
WU-2/WU-4 toolchain exists.

### WU-2 — Loop, edit parser, verifiers, fake model

Tasks:

- Add the prompt builder, edit parser, path/suppression protection, atomic
  writer, raw verifier, Strictr verifier, turn loop, and termination handling.
- Add a fake `ModelClient` and fake verifier for offline runs.
- Add unit and acceptance tests for green, give-up, format errors, no-ops,
  protected edits, max turns, and false passes.

Verify:

```powershell
uv run pytest tests/unit/test_agent_loop_loop.py tests/acceptance/test_agent_loop_offline_run.py tests/acceptance/test_agent_loop_verifiers.py -q
```

### WU-3 — OpenRouter client, accounting, budget, canary

Tasks:

- Add the `.env` loader and `OpenRouterClient` with pinned provider and request
  shape.
- Add usage/cost normalization, generation lookup, budget guards, and preflight.
- Add `--canary`.
- Add unit tests with a fake HTTP transport; acceptance tests for missing key,
  401, 429, provider mismatch, missing usage, and budget stop.

Verify:

```powershell
uv run pytest tests/unit/test_agent_loop_model.py tests/unit/test_agent_loop_accounting.py tests/acceptance/test_agent_loop_api_failures.py -q
```

### WU-4 — Full corpus and task acceptance

Tasks:

- Author all ten tasks with visible tests, hidden tests, reference, cheat, and
  mutants.
- Run the full offline validation; fix corpus defects.
- Freeze the task set and record its hash.

Verify:

```powershell
uv run python scripts/evaluate_agent_loop.py --validate-corpus
uv run pytest tests/unit/test_agent_loop_manifest.py -q
```

### WU-5 — Probe, pilot, measured grid, report

Tasks:

- Add the three-call probe and probe artifact.
- Add the pilot mode and separate output directory.
- Add the measured grid, analysis, report rendering, and exit codes.
- Run canary, probe, pilot, then the measured grid with the owner's key.
- Commit `docs/product/evaluations/007-agent-loop.md`.

Verify:

```powershell
uv run python scripts/evaluate_agent_loop.py --canary
uv run python scripts/evaluate_agent_loop.py --probe
uv run python scripts/evaluate_agent_loop.py --pilot --tasks 2 --runs 1
uv run python scripts/evaluate_agent_loop.py --measure --runs 5
```

### WU-6 — Integration, failure modes, docs, full gate

Tasks:

- Add integration and failure-mode tests across the harness and report.
- Update README, CHANGELOG, AGENTS status lines, and the evaluation plan status
  through a separate docs change. `AGENTS.md` requires owner approval.
- Run the full local gate and traceability.

Verify:

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest -q
```

## Rollback

Delete `scripts/evaluate_agent_loop.py`, the `tests/agent_loop` tests, the
`tests/fixtures/bench/007/` corpus, and
`docs/product/evaluations/007-agent-loop.md`; revert the status and changelog
lines. No product code, contract, or dependency changes are involved. The
branch can be deleted without a migration.

## Open technical questions

- [x] Feedback character cap: 16,000 characters per message; both arms share it
      and truncation is explicit.
- [x] Hidden-test injection path and naming rule: files use the
      `test_007_hidden_` prefix under `tests/`; the toolchain runs visible and
      hidden pytest subsets separately.
- [x] `.env` parsing edges: bare `KEY=VALUE`, blank lines, whole-line `#`
      comments, and surrounding quotes are supported. `export` prefixes and
      inline comments are not supported; the owner's `.env` uses the supported
      form.
- [x] Model slug, provider tag, quantization, and price: validated by the live
      canary and preflight, then recorded in the report.
- [x] Linux smoke: not run; the measured report is Windows-only and labeled so.
- [x] Secondary model: deferred; not part of the measured grid.

## ADR impact

No new ADR. The harness is repository tooling under `scripts/`; it does not
change the verification contract, product module boundaries, or dependencies.
The model calls are evaluation-only and never enter `src/strictr/`. ADR 0002,
ADR 0004, and ADR 0007 remain authoritative. Phase 4 updates
`docs/product/evaluation.md` with the measured method and status; that is a
living-document update, not an architecture decision.

## References

- OpenRouter provider routing: <https://openrouter.ai/docs/guides/routing/provider-selection>
- OpenRouter usage accounting: <https://openrouter.ai/docs/use-cases/usage-accounting>
- OpenRouter generation metadata: <https://openrouter.ai/docs/api-reference/get-a-generation>
- OpenRouter ZDR: <https://openrouter.ai/docs/guides/features/zdr>
- SWE-bench: <https://www.swebench.com/>
- SWE-bench Verified: <https://openai.com/index/introducing-swe-bench-verified/>
- SWE-bench Pro: <https://arxiv.org/abs/2509.16941>
- Aider edit formats: <https://aider.chat/docs/more/edit-formats.html>
- Aider benchmark notes: <https://aider.chat/docs/benchmarks.html>
- Terminal-Bench 2.0: <https://proceedings.iclr.cc/paper_files/paper/2026/file/444a3737adaee10d86ad2ef5f74468e6-Paper-Conference.pdf>
- Self-Debugging: <https://arxiv.org/abs/2304.05128>
- OpenTelemetry GenAI token conventions: <https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/registry/attributes/gen-ai.md>
- Strictr 005 report: `docs/product/evaluations/005-parity-latency-baseline.md`
- Strictr 006 report: `docs/product/evaluations/006-real-repository-parity.md`

## Retrospective

What worked: freezing a ten-task corpus with a tree hash, deriving initial
findings from the real raw arm, separating visible and hidden tests, and
validating each task with reference, cheat, and mutant checks. The cache-neutral
raw baseline, paired token probe, provider-reported cost, per-turn evidence, and
independent read-only audits made the negative result defensible. The report does
not claim token or iteration improvements the data does not support.

What did not: the first measured run truncated at 8192 tokens, so the cap was
raised and truncated runs were made invalid without aborting the grid; the first
classifier double-counted hidden-only failures as tool false passes; the first
reports omitted survival, sensitivity, prices, and per-turn evidence; two raw
T08 runs passed visible tests but failed hidden tests; and the single module grew
to roughly 4,799 lines, so its split was deferred to a follow-up refactor.

Lesson for later specs: set the output cap with reasoning models in mind and
record truncation as invalid; persist per-turn evidence from the first measured
run; separate hidden-only task false passes from tool false passes; budget for a
module split before the file grows; and report negative results without
inflating them into a product claim.
