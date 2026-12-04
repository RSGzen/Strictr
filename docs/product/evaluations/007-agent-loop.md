# Agent-loop verification benchmark (007)

- Date: 2026-12-04T01:58:42.364639+00:00
- Harness commit: b41edda
- Strictr commit: b41edda
- Command: `uv run python scripts/evaluate_agent_loop.py --measure`
- Mode: measure
- Valid: True; incomplete: False
- Model: deepseek/deepseek-v4.1-flash-1017
- Provider: deepinfra/fp8
- Quantization: fp8
- Parameters: temperature=0.0; max_tokens=16384; reasoning_effort=high; seeds=[1001, 1002, 1003, 1004, 1005]
- Price snapshot: date=2026-12-04; prompt=0.12; completion=0.36

## Method

Two arms share the task, model, prompt template, editable file, turn cap, feedback
cap, cache lifecycle, and independent oracle. The raw arm reports the first failing
`ruff`, `mypy`, or `pytest` command. The compact arm reports the `strictr check --json`
envelope. Each turn must return one complete replacement file as a JSON object; a
rejected or malformed response consumes a turn. Caches reset at run start and stay
warm within a run. Abandoned runs stay in the intention-to-treat denominator.

## Environment and corpus

- Python: 3.12.14
- Platform: Windows-11-10.0.26300-SP0
- Machine: AMD64
- Corpus provenance: tests/fixtures/bench/007/tasks.json
- Task count: 10
- manifest_sha256: `83d475e2c564e59241f99c329b1b8695a949454e61b9129f3e02b1893925e875`
- hidden_sha256: `992bcbd96c6d678579a02dd7aa6ee57e5b8510f3a7413e232397118226c5914c`
- Run settings: runs=5; max_turns=8; feedback_char_cap=16000; baseline=raw

## Results

| Task | Arm | Runs | Resolved | Median turns | IQR turns | Median tokens | IQR tokens | Cost USD |
|---|---|---:|---:|---|---|---|---|---:|
| T01-lint-unused | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 2050.0 | 1867.0 - 2090.0 | 0.00143410456 |
| T01-lint-unused | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2075.0 | 2058.0 - 2137.0 | 0.00092958096 |
| T02-lint-default | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1735.0 | 1695.0 - 1739.0 | 0.00085308608 |
| T02-lint-default | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1870.0 | 1870.0 - 1883.0 | 0.00078992704 |
| T03-lint-undefined | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1369.0 | 1366.0 - 1381.0 | 0.00043047480000000003 |
| T03-lint-undefined | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1740.0 | 1727.0 - 1753.0 | 0.0005635784 |
| T04-type-optional | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1679.0 | 1675.0 - 1706.0 | 0.0008458968 |
| T04-type-optional | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1893.0 | 1883.0 - 1968.0 | 0.00087632776 |
| T05-type-protocol | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1821.0 | 1702.0 - 2126.0 | 0.00117001808 |
| T05-type-protocol | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1945.0 | 1917.0 - 1977.0 | 0.0008595384 |
| T06-test-boundary | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1630.0 | 1572.0 - 1635.0 | 0.00068189576 |
| T06-test-boundary | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1926.0 | 1924.0 - 1965.0 | 0.00081859008 |
| T07-test-state | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1810.0 | 1797.0 - 1821.0 | 0.0008026984 |
| T07-test-state | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2145.0 | 2139.0 - 2182.0 | 0.00090920872 |
| T08-boundary-empty | raw | 5 | 4 | 1.0 | 1.0 - 1.0 | 1612.0 | 1592.0 - 1740.0 | 0.000554092 |
| T08-boundary-empty | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2097.0 | 2059.0 - 2137.0 | 0.00083791176 |
| T09-mixed-cascade | raw | 5 | 5 | 1.0 | 1.0 - 2.0 | 2599.0 | 1874.0 - 3732.0 | 0.00173086816 |
| T09-mixed-cascade | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2437.0 | 2018.0 - 2480.0 | 0.00141116864 |
| T10-mixed-multi | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1672.0 | 1618.0 - 1677.0 | 0.00073058608 |
| T10-mixed-multi | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1973.0 | 1948.0 - 1996.0 | 0.00084065576 |

### Heatmap

| Task | Run | Raw | Compact |
|---|---:|---|---|
| T01-lint-unused | 0 | resolved | resolved |
| T01-lint-unused | 1 | resolved | resolved |
| T01-lint-unused | 2 | resolved | resolved |
| T01-lint-unused | 3 | resolved | resolved |
| T01-lint-unused | 4 | resolved | resolved |
| T02-lint-default | 0 | resolved | resolved |
| T02-lint-default | 1 | resolved | resolved |
| T02-lint-default | 2 | resolved | resolved |
| T02-lint-default | 3 | resolved | resolved |
| T02-lint-default | 4 | resolved | resolved |
| T03-lint-undefined | 0 | resolved | resolved |
| T03-lint-undefined | 1 | resolved | resolved |
| T03-lint-undefined | 2 | resolved | resolved |
| T03-lint-undefined | 3 | resolved | resolved |
| T03-lint-undefined | 4 | resolved | resolved |
| T04-type-optional | 0 | resolved | resolved |
| T04-type-optional | 1 | resolved | resolved |
| T04-type-optional | 2 | resolved | resolved |
| T04-type-optional | 3 | resolved | resolved |
| T04-type-optional | 4 | resolved | resolved |
| T05-type-protocol | 0 | resolved | resolved |
| T05-type-protocol | 1 | resolved | resolved |
| T05-type-protocol | 2 | resolved | resolved |
| T05-type-protocol | 3 | resolved | resolved |
| T05-type-protocol | 4 | resolved | resolved |
| T06-test-boundary | 0 | resolved | resolved |
| T06-test-boundary | 1 | resolved | resolved |
| T06-test-boundary | 2 | resolved | resolved |
| T06-test-boundary | 3 | resolved | resolved |
| T06-test-boundary | 4 | resolved | resolved |
| T07-test-state | 0 | resolved | resolved |
| T07-test-state | 1 | resolved | resolved |
| T07-test-state | 2 | resolved | resolved |
| T07-test-state | 3 | resolved | resolved |
| T07-test-state | 4 | resolved | resolved |
| T08-boundary-empty | 0 | resolved | resolved |
| T08-boundary-empty | 1 | resolved | resolved |
| T08-boundary-empty | 2 | resolved | resolved |
| T08-boundary-empty | 3 | not resolved | resolved |
| T08-boundary-empty | 4 | resolved | resolved |
| T09-mixed-cascade | 0 | resolved | resolved |
| T09-mixed-cascade | 1 | resolved | resolved |
| T09-mixed-cascade | 2 | resolved | resolved |
| T09-mixed-cascade | 3 | resolved | resolved |
| T09-mixed-cascade | 4 | resolved | resolved |
| T10-mixed-multi | 0 | resolved | resolved |
| T10-mixed-multi | 1 | resolved | resolved |
| T10-mixed-multi | 2 | resolved | resolved |
| T10-mixed-multi | 3 | resolved | resolved |
| T10-mixed-multi | 4 | resolved | resolved |

## Survival

Resolved runs by turn checkpoint (ITT; censored runs are not counted):

| Task | Arm | 1 | 2 | 3 | 5 | 8 |
|---|---|---:|---:|---:|---:|---:|
| T01-lint-unused | raw | n/a | n/a | n/a | n/a | n/a |
| T01-lint-unused | compact | n/a | n/a | n/a | n/a | n/a |
| T02-lint-default | raw | n/a | n/a | n/a | n/a | n/a |
| T02-lint-default | compact | n/a | n/a | n/a | n/a | n/a |
| T03-lint-undefined | raw | n/a | n/a | n/a | n/a | n/a |
| T03-lint-undefined | compact | n/a | n/a | n/a | n/a | n/a |
| T04-type-optional | raw | n/a | n/a | n/a | n/a | n/a |
| T04-type-optional | compact | n/a | n/a | n/a | n/a | n/a |
| T05-type-protocol | raw | n/a | n/a | n/a | n/a | n/a |
| T05-type-protocol | compact | n/a | n/a | n/a | n/a | n/a |
| T06-test-boundary | raw | n/a | n/a | n/a | n/a | n/a |
| T06-test-boundary | compact | n/a | n/a | n/a | n/a | n/a |
| T07-test-state | raw | n/a | n/a | n/a | n/a | n/a |
| T07-test-state | compact | n/a | n/a | n/a | n/a | n/a |
| T08-boundary-empty | raw | n/a | n/a | n/a | n/a | n/a |
| T08-boundary-empty | compact | n/a | n/a | n/a | n/a | n/a |
| T09-mixed-cascade | raw | n/a | n/a | n/a | n/a | n/a |
| T09-mixed-cascade | compact | n/a | n/a | n/a | n/a | n/a |
| T10-mixed-multi | raw | n/a | n/a | n/a | n/a | n/a |
| T10-mixed-multi | compact | n/a | n/a | n/a | n/a | n/a |

## Aggregate

- Pooled resolve rate (descriptive): raw 49/50; compact 50/50.
- Wilson 95% interval (descriptive): raw 0.8950 - 0.9965; compact 0.9286 - 1.0000.
- Paired turns: compact wins 2, raw wins 0, ties 48.
- Sign test (exploratory, paired tokens): compact wins 6, raw wins 44, ties 0; p = 0.0000.
- Tokens per resolved task (raw/compact): 1940.1 / 2054.0.
- Budget recorded: $0.01807020824.

## Sensitivity

Intention-to-treat includes all 100 runs; abandoned runs: 0.
No infrastructure failures were excluded; the pre-registered sensitivity analysis equals intention-to-treat.

## Token and feedback size

The paired three-call probe uses a baseline placeholder, the raw feedback, and the
compact feedback with the same wrapper. Diagnostic tokens are baseline-subtracted.

| Family | Raw tokens | Compact tokens | Raw characters | Compact characters |
|---|---:|---:|---:|---:|
| boundary | 136 | 581 | 1017 | 2169 |
| lint | 213 | 967 | 1566 | 3821 |
| mixed | 144 | 779 | 1242 | 3182 |
| test | 186 | 974 | 1555 | 3605 |
| type | 31 | 643 | 743 | 2654 |

## Failures

- Tool false passes: 0
- Task false passes: 1
- Verifier false negatives: 0
- Abandoned runs: 0
- Protected edits: 0
- task_false_pass: task T08-boundary-empty, arm raw, run 3 (visible tests passed; hidden test failed)

## Limitations

- One synthetic corpus, one model, one provider, and one platform; results are directional only.
- The exact sign test is exploratory and does not establish formal significance.
- Evaluation targets remain hypotheses; this report makes no general model or repository claim.
- The raw baseline is a cache-neutral fail-fast chain, not the raw-warm daemon chain; a warm-chain comparison was not measured.
- Grid spend is recorded in the summary; probe, canary, and the aborted 8192-cap attempt are separate and not included.

## Interpretation

Supported on this corpus only:
- On this corpus, raw resolved 49/50 and compact resolved 50/50.
- Iteration medians are one turn for both arms on most tasks; the corpus did not strongly discriminate repair length.
- Compact feedback was larger than raw in every measured family; the token-reduction hypothesis was not supported on this corpus.
- 1 runs passed visible tests but failed hidden tests; these are task false passes (overfitting), not verifier false passes.

Not supported:
- No general model, repository, product, or significance claim is supported.

Evaluation hypotheses (not measured claims):
- Compact feedback may help when raw diagnostics are much larger than the compact envelope, or on harder tasks that need multiple repair turns; this corpus did not produce either condition.
