# Agent-loop verification benchmark (007)

- Date: 2026-12-04T02:43:10.506419+00:00
- Harness commit: 3ef13b2
- Strictr commit: 3ef13b2
- Command: `uv run python scripts/evaluate_agent_loop.py --measure`
- Mode: measure
- Valid: True; incomplete: False
- Model: deepseek/deepseek-v4.1-flash-1017
- Provider: deepinfra/fp8
- Quantization: fp8
- Parameters: temperature=0.0; max_tokens=16384; reasoning_effort=high; seeds=[1001, 1002, 1003, 1004, 1005]
- Price snapshot: date=2026-12-04; guard per million prompt=0.12; completion=0.36; actual per token prompt=9.8e-08; completion=2.94e-07; source=preflight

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
- Tool versions: ruff=ruff 0.17.5; mypy=mypy 2.4.1 (compiled: yes); pytest=pytest 9.2.0
- Corpus provenance: tests/fixtures/bench/007/tasks.json
- Task count: 10
- manifest_sha256: `83d475e2c564e59241f99c329b1b8695a949454e61b9129f3e02b1893925e875`
- hidden_sha256: `992bcbd96c6d678579a02dd7aa6ee57e5b8510f3a7413e232397118226c5914c`
- Run settings: runs=5; max_turns=8; feedback_char_cap=16000; baseline=raw

## Results

| Task | Arm | Runs | Resolved | Median turns | IQR turns | Median tokens | IQR tokens | Tokens/resolved | Cost USD | Cost/resolved |
|---|---|---:|---:|---|---|---|---|---:|---:|---:|
| T01-lint-unused | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1947.0 | 1941.0 - 1974.0 | 1945.8 | 0.000983822 | 0.00019676440000000002 |
| T01-lint-unused | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2027.0 | 2006.0 - 2037.0 | 2067.6 | 0.0008666649599999999 | 0.000173332992 |
| T02-lint-default | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1779.0 | 1743.0 - 1795.0 | 1755.4 | 0.0007824124 | 0.00015648248 |
| T02-lint-default | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1937.0 | 1890.0 - 2050.0 | 1971.2 | 0.00082393696 | 0.000164787392 |
| T03-lint-undefined | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1449.0 | 1425.0 - 1461.0 | 1447.0 | 0.0005222028 | 0.00010444056 |
| T03-lint-undefined | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1688.0 | 1678.0 - 1698.0 | 1687.0 | 0.00041596296 | 8.319259199999999e-05 |
| T04-type-optional | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1588.0 | 1513.0 - 1589.0 | 1575.4 | 0.0007344708 | 0.00014689416000000002 |
| T04-type-optional | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1957.0 | 1916.0 - 1966.0 | 1945.6 | 0.0008669864 | 0.00017339727999999999 |
| T05-type-protocol | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1698.0 | 1696.0 - 1709.0 | 1697.2 | 0.0007262583999999999 | 0.00014525168 |
| T05-type-protocol | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2080.0 | 1943.0 - 2351.0 | 2482.6 | 0.00132167896 | 0.000264335792 |
| T06-test-boundary | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1617.0 | 1607.0 - 1629.0 | 1624.2 | 0.0006875484 | 0.00013750968 |
| T06-test-boundary | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1950.0 | 1924.0 - 1967.0 | 1947.8 | 0.0007967204 | 0.00015934408000000002 |
| T07-test-state | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1825.0 | 1816.0 - 1842.0 | 1872.0 | 0.0008903104 | 0.00017806208 |
| T07-test-state | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2254.0 | 2214.0 - 2302.0 | 2623.2 | 0.00123294192 | 0.000246588384 |
| T08-boundary-empty | raw | 5 | 3 | 1.0 | 1.0 - 1.0 | 1696.0 | 1578.0 - 1841.0 | 2845.0 | 0.000624946 | 0.00020831533333333333 |
| T08-boundary-empty | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2126.0 | 2036.0 - 2168.0 | 2132.0 | 0.0008744344 | 0.00017488688 |
| T09-mixed-cascade | raw | 5 | 5 | 1.0 | 1.0 - 2.0 | 1977.0 | 1815.0 - 4085.0 | 2832.0 | 0.00151701648 | 0.000303403296 |
| T09-mixed-cascade | compact | 5 | 5 | 2.0 | 2.0 - 2.0 | 4723.0 | 3754.0 - 4741.0 | 4037.0 | 0.00172071144 | 0.000344142288 |
| T10-mixed-multi | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1642.0 | 1580.0 - 1684.0 | 1718.4 | 0.0007848624 | 0.00015697248 |
| T10-mixed-multi | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2021.0 | 2001.0 - 2038.0 | 2015.8 | 0.0008868804 | 0.00017737607999999998 |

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
| T08-boundary-empty | 0 | not resolved | resolved |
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
| T01-lint-unused | raw | 5 | 5 | 5 | 5 | 5 |
| T01-lint-unused | compact | 5 | 5 | 5 | 5 | 5 |
| T02-lint-default | raw | 5 | 5 | 5 | 5 | 5 |
| T02-lint-default | compact | 5 | 5 | 5 | 5 | 5 |
| T03-lint-undefined | raw | 5 | 5 | 5 | 5 | 5 |
| T03-lint-undefined | compact | 5 | 5 | 5 | 5 | 5 |
| T04-type-optional | raw | 5 | 5 | 5 | 5 | 5 |
| T04-type-optional | compact | 5 | 5 | 5 | 5 | 5 |
| T05-type-protocol | raw | 5 | 5 | 5 | 5 | 5 |
| T05-type-protocol | compact | 4 | 5 | 5 | 5 | 5 |
| T06-test-boundary | raw | 5 | 5 | 5 | 5 | 5 |
| T06-test-boundary | compact | 5 | 5 | 5 | 5 | 5 |
| T07-test-state | raw | 5 | 5 | 5 | 5 | 5 |
| T07-test-state | compact | 4 | 5 | 5 | 5 | 5 |
| T08-boundary-empty | raw | 3 | 3 | 3 | 3 | 3 |
| T08-boundary-empty | compact | 5 | 5 | 5 | 5 | 5 |
| T09-mixed-cascade | raw | 3 | 5 | 5 | 5 | 5 |
| T09-mixed-cascade | compact | 1 | 5 | 5 | 5 | 5 |
| T10-mixed-multi | raw | 5 | 5 | 5 | 5 | 5 |
| T10-mixed-multi | compact | 5 | 5 | 5 | 5 | 5 |

## Aggregate

- Pooled resolve rate (descriptive): raw 48/50; compact 50/50.
- Wilson 95% interval (descriptive): raw 0.8654 - 0.9890; compact 0.9286 - 1.0000.
- Paired turns: compact wins 1, raw wins 5, ties 44.
- Sign test (exploratory, paired tokens): compact wins 2, raw wins 48, ties 0; p = 0.0000.
- Tokens per resolved task (raw/compact): 1893.2 / 2291.0.
- Cost per resolved task (raw/compact): 0.000172 / 0.000196.
- Budget recorded: $0.01806076887999999.

## Sensitivity

Intention-to-treat includes all 100 runs; abandoned runs: 0.
- 5-turn cap: raw 48/50; compact 50/50; conclusion unchanged: True.
No infrastructure failures were excluded; the pre-registered sensitivity analysis equals intention-to-treat.

## Token and feedback size

The paired three-call probe uses a baseline placeholder, the raw feedback, and the
compact feedback with the same wrapper. Diagnostic tokens are baseline-subtracted.

| Family | Raw tokens | Compact tokens | Raw characters | Compact characters |
|---|---:|---:|---:|---:|
| boundary | 136 | 581 | 1017 | 2169 |
| lint | 213 | 967 | 1566 | 3821 |
| mixed | 144 | 778 | 1242 | 3181 |
| test | 185 | 972 | 1555 | 3605 |
| type | 31 | 643 | 743 | 2654 |

## Failures

- Tool false passes: 0
- Task false passes: 2
- Verifier false negatives: 0
- Abandoned runs: 0
- Protected edits: 0
- task_false_pass: task T08-boundary-empty, arm raw, run 0 (visible tests passed; hidden test failed)
- task_false_pass: task T08-boundary-empty, arm raw, run 3 (visible tests passed; hidden test failed)

## Limitations

- One synthetic corpus, one model, one provider, and one platform; results are directional only.
- The exact sign test is exploratory and does not establish formal significance.
- Evaluation targets remain hypotheses; this report makes no general model or repository claim.
- The raw baseline is a cache-neutral fail-fast chain, not the raw-warm daemon chain; a warm-chain comparison was not measured.
- Grid spend is recorded in the summary; probe, canary, and the aborted 8192-cap attempt are separate and not included.

## Interpretation

Supported on this corpus only:
- On this corpus, raw resolved 48/50 and compact resolved 50/50.
- Iteration medians are one turn for both arms on most tasks; the corpus did not strongly discriminate repair length.
- Compact feedback was larger than raw in every measured family; the token-reduction hypothesis was not supported on this corpus.
- 2 runs passed visible tests but failed hidden tests; these are task false passes (overfitting), not verifier false passes.

Not supported:
- No general model, repository, product, or significance claim is supported.

Evaluation hypotheses (not measured claims):
- Compact feedback may help when raw diagnostics are much larger than the compact envelope, or on harder tasks that need multiple repair turns; this corpus did not produce either condition.
