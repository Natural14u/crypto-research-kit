# Spec — Project 1, Worker A: packaging, lockfile, license scaffolding, test fix

**Run:** `run_efea2694f8a9`
**Role:** Worker A. You own only the files listed in "Ownership" below.
**Worktree:** `/home/natural/projects/crypto-trading-team` (Orca worktree `072911a2-663b-42ff-a22f-ac35cae35a1c::/home/natural/projects/crypto-trading-team`).
**Repo state:** two commits, `989b29a` (research record) then `cee362f` (closure). Working tree was clean when the Run was created.

## Target

Make this repository installable and self-checking as `crypto-research-kit`, a reference
implementation for pre-registered strategy validation. This is a **packaging task, not new research**.

## Change — produce exactly these

1. `pyproject.toml`:
   - project name `crypto-research-kit`, version `0.1.0`, Python `>=3.12`.
   - runtime dependencies pinned from the installed versions recorded in `README.md` §4:
     `pydantic==2.13.4`, `pandas==3.1.1`, `numpy==2.5.2`, `duckdb==1.5.5`,
     `aiohttp==3.14.1`, `websockets==15.0.1`; dev dependency `pytest==9.1.1`.
   - keep the existing package layout: imports are `src.data`, `src.strategy`, `src.backtest`,
     `research`, `scripts`. Do **not** rename or move any source tree.
   - declare console entry points only if they map to commands that already exist
     (`python -m src.data`, `python -m src.backtest.cli`). Do not invent new ones.
2. `requirements.lock`: the exact pinned set above, generated locally. Do not install anything.
3. `LICENSE` (MIT, copyright "2026 project owner") and `DATA_LICENSE` (CC BY 4.0 notice for
   `data/` manifests/schemas, `analysis/`, `docs/`). Do not publish or push these; they are
   scaffolding pending the human license gate.
4. Fix the pytest collection clash: add `__init__.py` to `tests/`, `tests/data/`,
   `tests/strategy/`, `tests/backtest/`, `tests/research/` so `python3 -m pytest tests -q`
   collects all four suites in one invocation. Do not change any test logic or assertions.
5. `scripts/check.sh`: executable shell script that runs, in order,
   `python3 -m pytest tests -q`,
   `python3 -m src.data verify --data-root data/history`,
   `python3 -m src.data verify --data-root data/spot`,
   `python3 -m research.carry_feasibility` (capture stdout to a temp file, assert it is
   deterministic on a second run after masking only timestamp fields),
   and a Markdown link check over `README.md`, `analysis/*.md`, `docs/**/*.md`.
   Print a clear PASS/FAIL per step and exit non-zero on any failure.

## Constraints — non-negotiable

- **Never commit or push.** Stage nothing. Leave all changes unstaged in the working tree.
- Do not modify `src/`, `research/`, `scripts/gate3prime_report.py`,
  `scripts/phaseD1_basis_report.py`, `analysis/`, `tests/*.py`, `data/`, or either existing commit.
- Do not read the sealed test slice (`2025-07-01 .. 2026-10-01`) for research purposes.
- No exchange keys, no network calls to venues, no engine code, no new strategies, no new gates.
- No new dependencies beyond the pinned set above; no installs, no lockfile from a different resolver.
- Bybit Parquet files stay gitignored. Do not add them to git or stage them.

## Ownership

You may create/edit only: `pyproject.toml`, `requirements.lock`, `LICENSE`, `DATA_LICENSE`,
the five `__init__.py` files named above, `scripts/check.sh`, and your report file
`analysis/validation-service-A-report.md`.
Worker B owns `docs/publication/`, `templates/`, `docs/validation-service.md`, `DATA.md`,
and `analysis/validation-service-B-report.md`. Do not touch those.

## Observable acceptance

- `python3 -m pytest tests -q` → **148 passed** in one command.
- `bash scripts/check.sh` → every step PASS.
- `git status --short` shows only your owned files as untracked/modified; nothing staged; no commit added.
- Report file records the exact commands run and their outcomes.

## Completion

Inspect your own work, then send exactly one `worker_done` from your dispatched terminal with
`--outcome succeeded` (or `failed` if blocked), a three-sentence executive summary, both lifecycle
IDs from your preamble, `--files-modified` with real paths, and
`--report-path analysis/validation-service-A-report.md`. Then end your turn and idle.
