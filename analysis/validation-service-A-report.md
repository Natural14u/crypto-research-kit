# Validation service — Worker A report (packaging / self-check)

Run `run_efea2694f8a9`, task `task_1776ae94f2ca`, dispatch `ctx_3ba757571280`.
Worktree: `/home/natural/projects/crypto-trading-team`. This is a packaging and
self-check task; no research, no engine code, no installs, no commits, no pushes.

## Files created or edited (all unstaged)

- `pyproject.toml` — `crypto-research-kit` 0.1.0, Python `>=3.12`, six pinned runtime
  dependencies, `dev = ["pytest==9.1.1"]`, setuptools discovery for the unchanged
  `src.data` / `src.strategy` / `src.backtest` / `research` / `scripts` layout, and
  two console scripts whose targets are existing module entry points
  (`src.data.__main__:main`, `src.backtest.cli:main`). Its pytest config puts
  `tests/data` on `pythonpath` so the existing `from conftest import ...` imports in
  that suite resolve with all suites collected in one invocation.
- `requirements.lock` — the exact seven pinned packages, generated locally from the
  versions recorded in README §4 and confirmed with `importlib.metadata`.
- `LICENSE` — MIT, copyright "2026 project owner".
- `DATA_LICENSE` — CC BY 4.0 notice for `data/` manifests/schemas, `analysis/`, and
  `docs/`; explicitly scaffolding pending the owner's license gate.
- `tests/__init__.py`, `tests/data/__init__.py`, `tests/strategy/__init__.py`,
  `tests/backtest/__init__.py`, `tests/research/__init__.py` — package markers only;
  no test logic or assertions changed.
- `scripts/check.sh` — executable five-step self-check with PASS/FAIL per step,
  timestamp-masked stdout comparison for the GATE-3′ rerun, restore of the
  feasibility JSON that the research module rewrites, and a stdlib-only Markdown
  link check. Citations into gitignored `candidates/` research clones are skipped
  and counted; all other local link targets must exist.

## Exact commands run and outcomes

| Command (verbatim) | Outcome |
|---|---|
| `git status --short && git log --oneline -5` | Only the two spec files were untracked; commits `cee362f`, `989b29a`. |
| `python3 --version && python3 -c "import importlib.metadata as m; print('\n'.join(f'{n}=={m.version(n)}' for n in ['pydantic','pandas','numpy','duckdb','aiohttp','websockets','pytest']))"` | Python 3.12.3; installed versions exactly `pydantic==2.13.4`, `pandas==3.1.1`, `numpy==2.5.2`, `duckdb==1.5.5`, `aiohttp==3.14.1`, `websockets==15.0.1`, `pytest==9.1.1`. No install performed. |
| `python3 -m pytest tests -q` (after adding only the five `__init__.py` files) | **7 collection errors**: `ModuleNotFoundError: No module named 'conftest'` in `tests/data/test_*.py`. Fixed in `pyproject.toml` via `pythonpath = ["tests/data"]`, without touching tests. |
| `python3 -c "import tomllib,pathlib; d=tomllib.loads(pathlib.Path('pyproject.toml').read_text()); print(d['project']['name'], d['project']['version'], d['project']['requires-python']); print(d['project']['dependencies']); print(d['project']['optional-dependencies']); print(d['project']['scripts'])" && bash -n scripts/check.sh && echo 'bash syntax OK' && test -f DATA.md && echo 'DATA.md present' \|\| echo 'DATA.md pending'` | `crypto-research-kit 0.1.0 >=3.12`, exact pinned dependency lists, both entry points; `bash syntax OK`; `DATA.md pending` at that moment (Worker B still writing). |
| `python3 -m pytest tests -q` (after `pyproject.toml`) | **148 passed in 23.50s** — one invocation, all four suites. |
| `python3 -c "import importlib; [importlib.import_module(m) for m in ('src.data.__main__','src.backtest.cli','research.carry_feasibility')]; print('entry-point targets import OK')" && python3 -c "... lockfile exact set assertion ..." && git diff --exit-code && echo 'no tracked-file modifications'` | `entry-point targets import OK`, `lockfile exact pinned set OK`, `no tracked-file modifications`. |
| `chmod +x scripts/check.sh && bash scripts/check.sh` (first full run) | pytest PASS (148), both verify steps PASS, carry determinism PASS; link check FAIL with five missing targets under Worker B's not-yet-created `docs/publication/` / `templates/` / `DATA.md`. No owned-file defect. |
| `bash scripts/check.sh` (second full run, after Worker B's files landed) | Four steps PASS; pytest FAIL 1/148: `test_no_key_like_literals_in_repo_sources` flagged 13 long hex checksums in `DATA.md:17-39` because the `sha256` marker was on a different line. Escalated to the coordinator; Worker B added same-line `sha256:` markers. I did not edit `DATA.md` or tests. |
| `python3 -m pytest tests -q` (after Worker B's fix) | **148 passed in 17.20s**. |
| `bash scripts/check.sh` (full run after Worker B's fix) | **ALL CHECKS PASSED** (36 markdown files, 342 links). |
| `bash scripts/check.sh && git status --short && git diff --cached --name-only && git log --oneline -2` (final run, after this report was written) | **ALL CHECKS PASSED** — output below; no staged changes, no new commits. |
| `git status --short && echo '--- staged ---' && git diff --cached --name-only && echo '--- commits ---' && git log --oneline -3 && echo '--- tracked diff ---' && git diff --name-only` | No staged files, no tracked-file diff, no new commits (`cee362f`, `989b29a` unchanged). Untracked files are my owned files plus Worker B's files and the two pre-existing spec files. |

Final `bash scripts/check.sh` output:

```text
== 1/5 pytest (all suites, one invocation) ==
PASS  pytest: python3 -m pytest tests -q
      148 passed in 17.38s
== 2/5 data integrity: data/history ==
PASS  verify history: python3 -m src.data verify --data-root data/history
      }
== 3/5 data integrity: data/spot ==
PASS  verify spot: python3 -m src.data verify --data-root data/spot
      }
== 4/5 GATE-3' determinism ==
PASS  carry feasibility: python3 -m research.carry_feasibility (2 runs, timestamp-masked stdout identical)
== 5/5 Markdown link check ==
PASS  markdown links: README.md, analysis/*.md, docs/**/*.md
      checked 37 markdown files, 342 links (254 gitignored candidates/ citations skipped)
ALL CHECKS PASSED
```

## Notes for the coordinator

- The two intermediate check failures were caused by concurrent Worker B writes,
  not by this worker's files; both were re-run after Worker B's changes settled.
- `scripts/check.sh` snapshots and restores `analysis/gate3prime-feasibility.json`
  because `research.carry_feasibility` rewrites `generated_at_utc` on every run.
  No tracked file is modified by a check run.
- The GATE-3′ module still reports the pre-registered FAIL decision; the check only
  asserts that two runs produce identical stdout after masking timestamp fields.
- Nothing was staged, committed, pushed, published, or installed.
