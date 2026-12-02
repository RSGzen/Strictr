# Evaluation 006: Real-repository differential parity

- Date: 2026-12-02T16:56:35.567067+00:00
- Commit: 9165e7a
- Command: python scripts/evaluate_repos.py --runs 10
- Platform: linux
- Runs: 10

## Environment

| Item | Value |
|---|---|
| python | 3.12 |
| harness_python | 3.14.4 |
| platform | linux |
| machine | x86_64 |
| cpu_count | 16 |

## Summary

| Metric | Value |
|---|---|
| entries | 7 |
| errors | 0 |
| false_passes | 0 |
| false_positives | 0 |
| parity_differences | 0 |
| truncation_differences | 0 |
| ok | True |

## Corpus provenance

| Entry | License | Python | Platforms | Ruff | mypy | Tools source | Install |
|---|---|---|---|---|---|---|---|
| strictr-self | MIT | 3.12 | linux, win32 | 0.17.5 | 2.4.1 | uv.lock | lockfile |
| strictr-truncation | MIT | 3.12 | linux, win32 | 0.17.5 | 2.4.1 | uv.lock | lockfile |
| click | BSD-3-Clause | 3.12 | linux | 0.15.9 | 1.20.0 | uv.lock | lockfile |
| flask | BSD-3-Clause | 3.12 | linux | 0.16.0 | 2.3.0 | uv.lock | lockfile |
| httpx | BSD-3-Clause | 3.12 | linux, win32 | 0.12.11 | 1.17.1 | requirements | requirements |
| starlette | BSD-3-Clause | 3.12 | linux, win32 | 0.17.2 | 2.4.0 | uv.lock | lockfile |
| poetry | MIT | 3.12 | linux, win32 | 0.17.5 | 2.4.1 | pre-commit | editable |

## Actual tool versions

| Entry | Python | Ruff | mypy | Strictr |
|---|---|---|---|---|
| strictr-self | 3.12.16 | 0.17.5 | 2.4.1 | 0.0.0 |
| strictr-truncation | 3.12.16 | 0.17.5 | 2.4.1 | 0.0.0 |
| click | 3.12.16 | 0.15.9 | 1.20.0 | 0.0.0 |
| flask | 3.12.16 | 0.16.0 | 2.3.0 | 0.0.0 |
| httpx | 3.12.16 | 0.12.11 | 1.17.1 | 0.0.0 |
| starlette | 3.12.16 | 0.17.2 | 2.4.0 | 0.0.0 |
| poetry | 3.12.16 | 0.17.5 | 2.4.1 | 0.0.0 |

## Corpus and outcomes

| Entry | Source | Commit | Paths | Seed | Cache |
|---|---|---|---|---|---|
| strictr-self | local | 9165e7a7ebfa | src, scripts | src/strictr/_eval_fault.py | True |
| strictr-truncation | local | 9165e7a7ebfa | src, scripts | src/strictr/_eval_fault.py | True |
| click | https://github.com/pallets/click | 08b803cf32ce | src, tests/typing | src/click/_eval_fault.py | True |
| flask | https://github.com/pallets/flask | 49943b5a9441 | src, tests/type_check | src/flask/_eval_type_fault.py | True |
| httpx | https://github.com/encode/httpx | e347fb5e93b9 | httpx, tests | httpx/_eval_fault.py | True |
| starlette | https://github.com/encode/starlette | 3b1f01ec1e19 | starlette | starlette/_eval_type_fault.py | True |
| poetry | https://github.com/python-poetry/poetry | 3cc663a73852 | src, tests | src/poetry/_eval_fault.py | True |

## Clean results

| Entry | Baseline | Strictr | Tier 2 | False positive | Mismatches |
|---|---|---|---|---|---|
| strictr-self | pass | pass | skipped/disabled_by_user | False |  |
| strictr-truncation | pass | pass | skipped/disabled_by_user | False |  |
| click | pass | pass | skipped/disabled_by_user | False |  |
| flask | pass | pass | skipped/disabled_by_user | False |  |
| httpx | pass | pass | skipped/disabled_by_user | False |  |
| starlette | pass | pass | skipped/disabled_by_user | False |  |
| poetry | pass | pass | skipped/disabled_by_user | False |  |

## Seeded parity

Tier is the expected failing tier; Base is the baseline failing tier;
Ms/Ex are missing/extra; FP is a false pass; Emit is the number of
findings Strictr emitted; Tr is truncated; Tot is total_diagnostics.

| Entry | Tier | Base | Ms | Ex | Sev | Msg | Dup | FP | Raw | Emit | Tr | Tot |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|---:|
| strictr-self | tier1-ruff | tier1-ruff | 0 | 0 | 0 | 0 | 0 | False | 1 | 1 | False | None |
| strictr-truncation | tier1-ruff | tier1-ruff | 0 | 0 | 0 | 0 | 0 | False | 25 | 20 | True | 25 |
| click | tier1-ruff | tier1-ruff | 0 | 0 | 0 | 0 | 0 | False | 1 | 1 | False | None |
| flask | tier1-types | tier1-types | 0 | 0 | 0 | 0 | 0 | False | 1 | 1 | False | None |
| httpx | tier1-ruff | tier1-ruff | 0 | 0 | 0 | 0 | 0 | False | 1 | 1 | False | None |
| starlette | tier1-types | tier1-types | 0 | 0 | 0 | 0 | 0 | False | 1 | 1 | False | None |
| poetry | tier1-ruff | tier1-ruff | 0 | 0 | 0 | 0 | 0 | False | 1 | 1 | False | None |

## Truncation

- strictr-truncation: raw 25, emitted 20, truncated True, total_diagnostics 25, mismatches 0.

## Errors

- No entry recorded a setup or run error.

## Latency

| Entry | Configuration | N | min (ms) | p50 (ms) | p95 (ms) | max (ms) |
|---|---|---:|---:|---:|---:|---:|
| strictr-self | strictr | 10 | 3922 | 4108 | 4513 | 4513 |
| strictr-self | baseline | 10 | 2856 | 3039 | 3257 | 3257 |
| strictr-truncation | strictr | 10 | 3649 | 3922 | 4560 | 4560 |
| strictr-truncation | baseline | 10 | 2751 | 2926 | 3109 | 3109 |
| click | strictr | 10 | 5175 | 6190 | 6516 | 6516 |
| click | baseline | 10 | 4162 | 4618 | 4904 | 4904 |
| flask | strictr | 10 | 11128 | 12408 | 13991 | 13991 |
| flask | baseline | 10 | 9873 | 10348 | 12254 | 12254 |
| httpx | strictr | 10 | 19691 | 21336 | 22166 | 22166 |
| httpx | baseline | 10 | 18301 | 19309 | 21374 | 21374 |
| starlette | strictr | 10 | 10349 | 10697 | 10863 | 10863 |
| starlette | baseline | 10 | 9367 | 9446 | 10055 | 10055 |
| poetry | strictr | 10 | 25499 | 27361 | 28427 | 28427 |
| poetry | baseline | 10 | 24222 | 25337 | 30272 | 30272 |

## Tier latency

| Entry | Configuration | Tier | min (ms) | p50 (ms) | p95 (ms) | max (ms) |
|---|---|---|---:|---:|---:|---:|
| strictr-self | strictr | tier0 | 27 | 28 | 31 | 31 |
| strictr-self | strictr | tier1-ruff | 105 | 116 | 132 | 132 |
| strictr-self | strictr | tier1-types | 3350 | 3524 | 3903 | 3903 |
| strictr-self | baseline | tier1-ruff | 74 | 80 | 90 | 90 |
| strictr-self | baseline | tier1-types | 2777 | 2965 | 3177 | 3177 |
| strictr-truncation | strictr | tier0 | 27 | 28 | 30 | 30 |
| strictr-truncation | strictr | tier1-ruff | 103 | 109 | 130 | 130 |
| strictr-truncation | strictr | tier1-types | 3143 | 3382 | 3847 | 3847 |
| strictr-truncation | baseline | tier1-ruff | 73 | 77 | 88 | 88 |
| strictr-truncation | baseline | tier1-types | 2677 | 2849 | 3021 | 3021 |
| click | strictr | tier0 | 39 | 40 | 45 | 45 |
| click | strictr | tier1-ruff | 119 | 128 | 146 | 146 |
| click | strictr | tier1-types | 4552 | 5426 | 5847 | 5847 |
| click | baseline | tier1-ruff | 83 | 95 | 111 | 111 |
| click | baseline | tier1-types | 4079 | 4523 | 4805 | 4805 |
| flask | strictr | tier0 | 22 | 23 | 26 | 26 |
| flask | strictr | tier1-ruff | 114 | 123 | 141 | 141 |
| flask | strictr | tier1-types | 10493 | 11776 | 13171 | 13171 |
| flask | baseline | tier1-ruff | 80 | 87 | 117 | 117 |
| flask | baseline | tier1-types | 9790 | 10266 | 12144 | 12144 |
| httpx | strictr | tier0 | 59 | 61 | 70 | 70 |
| httpx | strictr | tier1-ruff | 118 | 127 | 159 | 159 |
| httpx | strictr | tier1-types | 19109 | 20694 | 21416 | 21416 |
| httpx | baseline | tier1-ruff | 88 | 92 | 106 | 106 |
| httpx | baseline | tier1-types | 18212 | 19217 | 21282 | 21282 |
| starlette | strictr | tier0 | 32 | 34 | 37 | 37 |
| starlette | strictr | tier1-ruff | 95 | 105 | 113 | 113 |
| starlette | strictr | tier1-types | 9793 | 10123 | 10295 | 10295 |
| starlette | baseline | tier1-ruff | 72 | 74 | 76 | 76 |
| starlette | baseline | tier1-types | 9292 | 9370 | 9982 | 9982 |
| poetry | strictr | tier0 | 247 | 255 | 262 | 262 |
| poetry | strictr | tier1-ruff | 128 | 135 | 162 | 162 |
| poetry | strictr | tier1-types | 24669 | 26538 | 27444 | 27444 |
| poetry | baseline | tier1-ruff | 98 | 105 | 118 | 118 |
| poetry | baseline | tier1-types | 24118 | 25220 | 30165 | 30165 |

## Probe timing

| Entry | Setup probe (ms) |
|---|---:|
| strictr-self | 1706 |
| strictr-truncation | 1705 |
| click | 1349 |
| flask | 1199 |
| httpx | 1364 |
| starlette | 937 |
| poetry | 980 |

Cold means a fresh project copy per run; project-local caches are cold
and OS/interpreter caches are warm. Setup and dependency installation are
excluded. The raw baseline does not probe tool versions per run; Strictr's
wall clock includes its internal tool probes. The comparison is not a
like-for-like tool-work comparison and is not a speed claim.

## Method

- Each run uses a fresh copy of the pinned source.
- Strictr and the raw baseline run in the same project environment.
- Tool versions come from each repository's lockfile, requirements file,
  or pre-commit configuration and are verified before measurement.
- Strictr runs with `--no-tests`; third-party tests are never executed.
- Raw findings and Strictr findings are compared as multisets.
- False passes and false positives are counted separately from parity.
- Tier durations and setup version-probe time are recorded separately.

## Limitations

- Initial corpus; claims are limited to these pinned repositories.
- Static tiers only; pytest is never executed.
- Linux-first corpus; Click and Flask are not Windows-clean.
- Local execution is not a sandbox.
- Python 3.12 project environments; the harness runs under its own Python.
- One seeded fault per entry; seeds are representative, not exhaustive.
- No mypy plugin case or 100k-LOC repository in this corpus.
- No mutation corpus, agent loop, or token accounting.

## Interpretation

Parity and false-pass results are the primary evidence. Latency is
gateway overhead, not a speed claim. Errors are setup, corpus, or
timeout failures and exit 2; they are not parity results. These
numbers are limited to the measured corpus, platform, and tool versions.
`docs/product/evaluation.md` targets remain hypotheses, not release
claims.
