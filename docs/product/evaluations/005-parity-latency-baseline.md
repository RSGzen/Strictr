# Evaluation 005: Parity and cold-latency baseline

- Date: 2026-12-01T09:51:26.949969+00:00
- Commit: 4c944d5
- Command: python scripts/evaluate.py --runs 20
- Runs: 20

## Environment

- Python: 3.12.14
- Platform: win32
- Machine: AMD64
- CPU count: 16
- strictr: 0.0.0
- ruff: 0.17.5
- mypy: 2.4.1
- pytest: 9.2.0

## Corpus and outcomes

| Fixture | Files | Expected | Strictr | Baseline | Result |
|---|---:|---|---|---|---|
| clean | 2 | pass | pass | pass | ok |
| eval-small | 10 | pass | pass | pass | ok |
| syntax-error | 1 | tier0 | fail | tier0 | ok |
| ruff-error | 1 | tier1-ruff | fail | tier1-ruff | ok |
| type-error | 1 | tier1-types | fail | tier1-types | ok |
| test-failure | 1 | tier2-pytest | fail | tier2-pytest | ok |

## Parity (static)

- No static parity differences recorded.

## False passes, false positives, and mismatches

- False passes: 0
- False positives: 0
- No false passes or false positives recorded.

## Latency

| Fixture | Configuration | min (ms) | p50 (ms) | p95 (ms) | max (ms) |
|---|---|---:|---:|---:|---:|
| clean | strictr | 1916 | 1933 | 1982 | 1983 |
| clean | baseline | 1159 | 1186 | 1213 | 1218 |
| eval-small | strictr | 1924 | 2012 | 2035 | 2037 |
| eval-small | baseline | 1177 | 1216 | 1246 | 1246 |
| syntax-error | strictr | 178 | 182 | 189 | 189 |
| syntax-error | baseline | 1 | 1 | 1 | 1 |
| ruff-error | strictr | 218 | 221 | 248 | 252 |
| ruff-error | baseline | 24 | 25 | 27 | 33 |
| type-error | strictr | 1145 | 1158 | 1170 | 1175 |
| type-error | baseline | 707 | 717 | 731 | 732 |
| test-failure | strictr | 1937 | 1967 | 2025 | 2027 |
| test-failure | baseline | 1197 | 1217 | 1234 | 1245 |

## Method

- Each run uses a fresh project copy; project-local caches are cold.
- The baseline chain uses the same fail-fast tier order and commands as Strictr.
- Tool version probes are excluded from the baseline chain but included in Strictr's wall clock.
- The report makes no warm-cache claim.

## Limitations

- Fixture corpus only; no real repositories.
- Covers syntax, lint, type, and test failures; no boundary/empty-input or security faults.
- Tool crash, timeout, and missing-tool behavior are covered by the product test suite, not this corpus.
- No mutation corpus, agent loop, or token counting.
- Strictr caps diagnostics at 20; this corpus stays below the cap.
- Diagnostic message text is not compared, only finding identity and severity.
- Wall-clock timing only; no external timer, tier-level breakdown, or confidence intervals.
- One machine and OS per report.
- A setup error aborts before a report is written.

## Interpretation

- The results are limited to this corpus, machine, OS, and tool set.
- `docs/product/evaluation.md` targets are hypotheses, not release claims.
- This report is evidence, not a release gate.
