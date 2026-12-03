# Agent-loop verification benchmark (007)

- Date: 2026-12-03T18:54:45.407793+00:00
- Harness commit: fc022a6
- Strictr commit: fc022a6
- Command: `uv run python scripts/evaluate_agent_loop.py --measure`
- Mode: measure
- Valid: True; incomplete: False
- Model: deepseek/deepseek-v4.1-flash-1017
- Provider: deepinfra/fp8
- Quantization: fp8
- Parameters: temperature=0.0; max_tokens=16384; reasoning_effort=high; seeds=[1001, 1002, 1003, 1004, 1005]
- Price snapshot: date=2026-12-03; prompt=0.12; completion=0.36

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
| T01-lint-unused | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 2013.0 | 1935.0 - 2069.0 | 0.00513074688 |
| T01-lint-unused | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2133.0 | 2075.0 - 2221.0 | 0.00094687992 |
| T02-lint-default | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1855.0 | 1809.0 - 1873.0 | 0.0009779224 |
| T02-lint-default | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1920.0 | 1908.0 - 1947.0 | 0.00077653632 |
| T03-lint-undefined | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1385.0 | 1367.0 - 1444.0 | 0.00046075680000000005 |
| T03-lint-undefined | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1722.0 | 1680.0 - 1725.0 | 0.00050249304 |
| T04-type-optional | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1572.0 | 1540.0 - 1602.0 | 0.0007274148 |
| T04-type-optional | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1983.0 | 1910.0 - 2071.0 | 0.00098440608 |
| T05-type-protocol | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1745.0 | 1696.0 - 1769.0 | 0.0008018164 |
| T05-type-protocol | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2102.0 | 1921.0 - 2295.0 | 0.0011015004 |
| T06-test-boundary | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1585.0 | 1578.0 - 1594.0 | 0.0006405084000000001 |
| T06-test-boundary | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1966.0 | 1952.0 - 1967.0 | 0.0008170064 |
| T07-test-state | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1835.0 | 1813.0 - 1850.0 | 0.0008069124 |
| T07-test-state | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2234.0 | 2173.0 - 2256.0 | 0.0009485733599999999 |
| T08-boundary-empty | raw | 5 | 2 | 1.0 | 1.0 - 1.0 | 1655.0 | 1653.0 - 1751.0 | 0.000598192 |
| T08-boundary-empty | compact | 5 | 2 | 1.0 | 1.0 - 1.0 | 2083.0 | 2036.0 - 2138.0 | 0.00085396808 |
| T09-mixed-cascade | raw | 5 | 5 | 1.0 | 1.0 - 2.0 | 1897.0 | 1838.0 - 4223.0 | 0.0015480472 |
| T09-mixed-cascade | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 2311.0 | 2077.0 - 2315.0 | 0.00133720216 |
| T10-mixed-multi | raw | 5 | 5 | 1.0 | 1.0 - 1.0 | 1613.0 | 1610.0 - 1647.0 | 0.0008830584 |
| T10-mixed-multi | compact | 5 | 5 | 1.0 | 1.0 - 1.0 | 1906.0 | 1888.0 - 1990.0 | 0.0008517140800000001 |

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
| T08-boundary-empty | 0 | not resolved | not resolved |
| T08-boundary-empty | 1 | resolved | resolved |
| T08-boundary-empty | 2 | not resolved | not resolved |
| T08-boundary-empty | 3 | not resolved | not resolved |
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

## Aggregate

- Pooled resolve rate (descriptive): raw 47/50; compact 47/50.
- Wilson 95% interval (descriptive): raw 0.8378 - 0.9794; compact 0.8378 - 0.9794.
- Paired turns: compact wins 2, raw wins 0, ties 48.
- Sign test (exploratory, paired tokens): compact wins 4, raw wins 46, ties 0; p = 0.0000.
- Tokens per resolved task (raw/compact): 2267.2 / 2228.5.
- Budget recorded: $0.021695655519999996.

## Token and feedback size

The paired three-call probe uses a baseline placeholder, the raw feedback, and the
compact feedback with the same wrapper. Diagnostic tokens are baseline-subtracted.

| Family | Raw tokens | Compact tokens | Raw characters | Compact characters |
|---|---:|---:|---:|---:|
| boundary | 136 | 581 | 1017 | 2169 |
| lint | 213 | 967 | 1566 | 3821 |
| mixed | 144 | 779 | 1242 | 3182 |
| test | 185 | 974 | 1555 | 3605 |
| type | 31 | 643 | 743 | 2654 |

## Failures

- Tool false passes: 0
- Task false passes: 6
- Verifier false negatives: 0
- Abandoned runs: 0
- Protected edits: 0
- task_false_pass: task T08-boundary-empty, arm compact, run 0 (visible tests passed; hidden test failed)
- task_false_pass: task T08-boundary-empty, arm raw, run 0 (visible tests passed; hidden test failed)
- task_false_pass: task T08-boundary-empty, arm compact, run 2 (visible tests passed; hidden test failed)
- task_false_pass: task T08-boundary-empty, arm raw, run 2 (visible tests passed; hidden test failed)
- task_false_pass: task T08-boundary-empty, arm raw, run 3 (visible tests passed; hidden test failed)
- task_false_pass: task T08-boundary-empty, arm compact, run 3 (visible tests passed; hidden test failed)

## Limitations

- One synthetic corpus, one model, one provider, and one platform; results are directional only.
- The exact sign test is exploratory and does not establish formal significance.
- Evaluation targets remain hypotheses; this report makes no general model or repository claim.
- Most tasks resolved in one turn, so iteration reduction was not strongly exercised.

## Interpretation

Supported on this corpus only:
- On this corpus, raw resolved 47/50 and compact resolved 47/50.
- Iteration medians are one turn for both arms on most tasks; the corpus did not strongly discriminate repair length.
- Compact feedback was larger than raw in every measured family; the token-reduction hypothesis was not supported on this corpus.
- 6 runs passed visible tests but failed hidden tests on T08-boundary-empty; these are task false passes (overfitting), not verifier false passes.
- The paired token sign test favored raw in 46/50 pairs; aggregate tokens per resolved task were nearly equal (2267.2 raw vs 2228.5 compact), driven by one raw T01 outlier.

Not supported:
- No general model, repository, product, or significance claim is supported.

Evaluation hypotheses (not measured claims):
- Compact feedback may help when raw diagnostics are much larger than the compact envelope, or on harder tasks that need multiple repair turns; this corpus did not produce either condition.
