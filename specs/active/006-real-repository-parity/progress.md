# Progress: Real-repository differential parity

- Phase: 1 Specify & Plan (spike complete; awaiting Phase 1 approval)
- Spec: 006
- Branch: feat/006-real-repository-parity
- Last gate: none; draft and Phase 1 spike complete
- Frozen tests: none
- Next command: owner approval of `spec.md`, `blueprint.md`, and the seven-entry
  corpus; then Phase 2 stubs and frozen tests.
- Spec changes: revision 0.2 records the spike findings: per-repository tool
  versions, full raw-run clean baseline, test paths allowed under `--no-tests`,
  and a Linux-first corpus.
- Open items: approve the seven-entry corpus; approve Linux as the first report
  platform; defer the Windows subset, a mypy plugin case, and a 100k-LOC
  repository to later specs.

## Phase 1 spike

Run on 2026-12-02 on Windows and Linux/WSL Ubuntu 26.04, raw ruff/mypy only.
Temporary clones and venvs are under `build/eval/cache/006/spike/`; nothing was
committed.

| Candidate | Result | Decision |
|---|---|---|
| Strictr self | ruff 0, mypy 0 on Windows and Linux | include, local |
| Click `08b803c` | Linux clean; Windows 7 mypy findings | include, Linux only |
| Flask `49943b5` | Linux clean; Windows 3 mypy findings | include, Linux only |
| HTTPX `e347fb5` | clean with full `requirements.txt` and `mypy httpx tests` on Windows and Linux | include |
| Starlette `3b1f01e` | clean on Windows and Linux | include |
| Poetry `3cc663a` | clean on Windows and Linux | include |
| pytest `9.2.0` / HEAD | ruff clean; full mypy 3 findings | reject |
| Typer | ruff clean; Windows mypy 3 findings | reject |
| Black | ruff not used and reports findings; mypy misses blackd deps | reject |
| pydantic-settings | mypy misses optional cloud-provider stubs | reject |
| sympy | GitHub reports `NOASSERTION` | reject |
| pydantic, pandas, scikit-learn | large or heavy setup | defer |

Measured sizes: Click 10,394 LOC / 17 files; Flask 7,608 / 24; HTTPX 7,448 / 23;
Starlette 5,890 / 36; Poetry 21,902 / 193. All entries are Python 3.12.

Tool versions came from the repositories, not one global set: Click
ruff 0.15.9 / mypy 1.20.0 (`uv.lock`); Flask 0.16.0 / 2.3.0 (`uv.lock`); HTTPX
0.12.11 / 1.17.1 (`requirements.txt`); Starlette 0.17.2 / 2.4.0 (`uv.lock`);
Poetry 0.17.5 / 2.4.1 (`pre-commit` plus `poetry.lock`); Strictr 0.17.5 / 2.4.1
(`uv.lock`). Raw ruff/mypy were zero on the declared Linux paths for every
selected entry.

Key findings:

- CI status is not enough. Pytest 9.2.0 and HEAD, and several latest commits,
  have latent full-run mypy findings because pre-commit checks only changed
  files.
- Runtime-only installs are not enough. HTTPX needed its full requirements
  including test/stub dependencies; pydantic-settings needed optional provider
  stubs.
- Platform matters. Click and Flask are Linux-clean but have Windows-only mypy
  findings. The first report is Linux; HTTPX, Starlette, Poetry, and Strictr form
  a Windows-clean subset for a follow-up.
- Test paths are safe when `--no-tests` is used. HTTPX checks `httpx tests`;
  Poetry checks `src tests`; both are statically analyzed but never executed.

## Phase log

- 2026-12-02: Drafted the spec, blueprint, and progress. No product code, tests,
  fixtures, or configuration changed. The draft includes the `--no-tests`
  prerequisite and the real-repository parity corpus.
- 2026-12-02: Owner approved including `--no-tests` in 006.
- 2026-12-02: Ran the Phase 1 spike on Windows and Linux. Selected seven entries
  (Strictr self, Strictr truncation, Click, Flask, HTTPX, Starlette, Poetry) and
  recorded the rejected candidates. Updated the spec/blueprint to use
  per-repository tool versions, full raw-run clean baselines, test paths under
  `--no-tests`, and a Linux-first report.
