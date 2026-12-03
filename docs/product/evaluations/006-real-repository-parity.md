# Evaluation 006: Real-repository differential parity

- Date: 2026-12-02T17:51:42.138508+00:00
- Commit: a03b80d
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
| strictr-self | local | a03b80d3797a | src, scripts | src/strictr/_eval_fault.py | True |
| strictr-truncation | local | a03b80d3797a | src, scripts | src/strictr/_eval_fault.py | True |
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
| strictr-self | strictr | 10 | 3767 | 3928 | 4043 | 4043 |
| strictr-self | baseline | 10 | 2780 | 2875 | 2999 | 2999 |
| strictr-truncation | strictr | 10 | 3736 | 3864 | 4301 | 4301 |
| strictr-truncation | baseline | 10 | 2651 | 2775 | 2932 | 2932 |
| click | strictr | 10 | 5197 | 5360 | 5642 | 5642 |
| click | baseline | 10 | 4001 | 4131 | 4319 | 4319 |
| flask | strictr | 10 | 10973 | 11255 | 13329 | 13329 |
| flask | baseline | 10 | 9480 | 9828 | 10665 | 10665 |
| httpx | strictr | 10 | 20935 | 21607 | 23533 | 23533 |
| httpx | baseline | 10 | 19763 | 19918 | 23360 | 23360 |
| starlette | strictr | 10 | 11215 | 11467 | 12778 | 12778 |
| starlette | baseline | 10 | 9821 | 10352 | 12205 | 12205 |
| poetry | strictr | 10 | 26493 | 27466 | 33844 | 33844 |
| poetry | baseline | 10 | 25133 | 25692 | 28799 | 28799 |

## Tier latency

| Entry | Configuration | Tier | min (ms) | p50 (ms) | p95 (ms) | max (ms) |
|---|---|---|---:|---:|---:|---:|
| strictr-self | strictr | tier0 | 27 | 28 | 31 | 31 |
| strictr-self | strictr | tier1-ruff | 102 | 106 | 130 | 130 |
| strictr-self | strictr | tier1-types | 3215 | 3363 | 3491 | 3491 |
| strictr-self | baseline | tier1-ruff | 74 | 77 | 83 | 83 |
| strictr-self | baseline | tier1-types | 2702 | 2798 | 2916 | 2916 |
| strictr-truncation | strictr | tier0 | 27 | 28 | 33 | 33 |
| strictr-truncation | strictr | tier1-ruff | 103 | 108 | 139 | 139 |
| strictr-truncation | strictr | tier1-types | 3238 | 3301 | 3717 | 3717 |
| strictr-truncation | baseline | tier1-ruff | 73 | 77 | 88 | 88 |
| strictr-truncation | baseline | tier1-types | 2577 | 2699 | 2852 | 2852 |
| click | strictr | tier0 | 38 | 40 | 44 | 44 |
| click | strictr | tier1-ruff | 115 | 116 | 130 | 130 |
| click | strictr | tier1-types | 4591 | 4759 | 4961 | 4961 |
| click | baseline | tier1-ruff | 82 | 87 | 91 | 91 |
| click | baseline | tier1-types | 3918 | 4040 | 4231 | 4231 |
| flask | strictr | tier0 | 22 | 22 | 23 | 23 |
| flask | strictr | tier1-ruff | 108 | 114 | 132 | 132 |
| flask | strictr | tier1-types | 10323 | 10641 | 12657 | 12657 |
| flask | baseline | tier1-ruff | 80 | 87 | 96 | 96 |
| flask | baseline | tier1-types | 9400 | 9739 | 10578 | 10578 |
| httpx | strictr | tier0 | 59 | 61 | 76 | 76 |
| httpx | strictr | tier1-ruff | 123 | 128 | 149 | 149 |
| httpx | strictr | tier1-types | 20307 | 20999 | 22849 | 22849 |
| httpx | baseline | tier1-ruff | 87 | 94 | 105 | 105 |
| httpx | baseline | tier1-types | 19658 | 19829 | 23257 | 23257 |
| starlette | strictr | tier0 | 32 | 34 | 35 | 35 |
| starlette | strictr | tier1-ruff | 106 | 110 | 126 | 126 |
| starlette | strictr | tier1-types | 10595 | 10853 | 12134 | 12134 |
| starlette | baseline | tier1-ruff | 74 | 76 | 94 | 94 |
| starlette | baseline | tier1-types | 9747 | 10262 | 12111 | 12111 |
| poetry | strictr | tier0 | 253 | 257 | 269 | 269 |
| poetry | strictr | tier1-ruff | 127 | 138 | 171 | 171 |
| poetry | strictr | tier1-types | 25610 | 26616 | 32786 | 32786 |
| poetry | baseline | tier1-ruff | 100 | 108 | 111 | 111 |
| poetry | baseline | tier1-types | 25033 | 25584 | 28688 | 28688 |

## Probe timing

| Entry | Setup probe (ms) |
|---|---:|
| strictr-self | 1761 |
| strictr-truncation | 1785 |
| click | 1115 |
| flask | 1029 |
| httpx | 1111 |
| starlette | 1204 |
| poetry | 1058 |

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
- A Windows subset (HTTPX, Starlette, Poetry, Strictr) is a follow-up.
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
