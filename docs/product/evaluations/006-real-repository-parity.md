# Evaluation 006: Real-repository differential parity

- Date: 2026-12-02T15:31:32.976663+00:00
- Commit: 90cc0ae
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

| Entry | Source | Commit | Paths |
|---|---|---|---|
| strictr-self | local | 90cc0ae24bd7 | src, scripts |
| strictr-truncation | local | 90cc0ae24bd7 | src, scripts |
| click | https://github.com/pallets/click | 08b803cf32ce | src, tests/typing |
| flask | https://github.com/pallets/flask | 49943b5a9441 | src, tests/type_check |
| httpx | https://github.com/encode/httpx | e347fb5e93b9 | httpx, tests |
| starlette | https://github.com/encode/starlette | 3b1f01ec1e19 | starlette |
| poetry | https://github.com/python-poetry/poetry | 3cc663a73852 | src, tests |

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

## Latency

| Entry | Configuration | N | min (ms) | p50 (ms) | p95 (ms) | max (ms) |
|---|---|---:|---:|---:|---:|---:|
| strictr-self | strictr | 10 | 3583 | 3812 | 4316 | 4316 |
| strictr-self | baseline | 10 | 2686 | 2780 | 3281 | 3281 |
| strictr-truncation | strictr | 10 | 3873 | 4156 | 4537 | 4537 |
| strictr-truncation | baseline | 10 | 2718 | 3068 | 3303 | 3303 |
| click | strictr | 10 | 5605 | 5733 | 6227 | 6227 |
| click | baseline | 10 | 4324 | 4458 | 4540 | 4540 |
| flask | strictr | 10 | 10236 | 11339 | 13472 | 13472 |
| flask | baseline | 10 | 9083 | 9393 | 10737 | 10737 |
| httpx | strictr | 10 | 22475 | 23249 | 23898 | 23898 |
| httpx | baseline | 10 | 20235 | 21663 | 22603 | 22603 |
| starlette | strictr | 10 | 12215 | 12706 | 13414 | 13414 |
| starlette | baseline | 10 | 10823 | 11548 | 12431 | 12431 |
| poetry | strictr | 10 | 24486 | 31075 | 32235 | 32235 |
| poetry | baseline | 10 | 22375 | 28198 | 30311 | 30311 |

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

## Limitations

- Initial corpus; claims are limited to these pinned repositories.
- Static tiers only; pytest is never executed.
- Linux-first corpus; Click and Flask are not Windows-clean.
- No mutation corpus, agent loop, or token accounting.

## Interpretation

Parity and false-pass results are the primary evidence. Latency is
gateway overhead, not a speed claim. These numbers are limited to the
measured corpus, platform, and tool versions.
`docs/product/evaluation.md` targets remain hypotheses, not release
claims.
