# Spec — Project 1, Worker B: publication and validation-service documentation

**Run:** `run_efea2694f8a9`
**Role:** Worker B. You own only the files listed in "Ownership" below.
**Worktree:** `/home/natural/projects/crypto-trading-team` (Orca worktree `072911a2-663b-42ff-a22f-ac35cae35a1c::/home/natural/projects/crypto-trading-team`).
**Repo state:** two commits, `989b29a` (research record) then `cee362f` (closure). Working tree was clean when the Run was created except for Worker A's spec file, which you may read but must not edit.

## Target

Turn the existing research record into saleable documentation for a **paid pre-registered
strategy-validation service**. This is a writing task. **No new measurements, no new numbers, no
trading claims.**

## Change — produce exactly these

1. `docs/publication/index.md` — short entry point linking the two case studies and the templates.
2. `docs/publication/01-directional-negative-result.md` — written only from
   `analysis/phase4b-v2-evaluation.md`, `analysis/phase4b_results.json`,
   `analysis/premise-reassessment.md`, `analysis/STATUS.md`, and `README.md`. Cover: six candidates,
   17.0 bps round trip, best `asym-trend` +0.89/+5.56 bps net with PF ≈ 1.0, 59.3% win rate that
   still lost, gross-edge-vs-cost table, GATE-3 FAIL. State plainly that no edge was found.
3. `docs/publication/02-carry-negative-result.md` — written only from
   `analysis/gate3prime-preregistration.md`, `analysis/gate3prime-feasibility.md`,
   `analysis/gate3prime-feasibility.json`, `docs/decisions/ADR-002-delta-neutral-engine.md`,
   `docs/decisions/ADR-003-close-trading-rnd.md`, and `README.md`. Cover: 12 fixed criteria,
   policies A–D, A = +11.06% APY / −0.30% max DD / 10-of-12 (fails isolated-margin criteria 8 and 9),
   B/C uneconomic, D churns 72 trips, owner honoured the stop. No engine was built.
4. `templates/gate3-preregistration.md` — a **blank** reusable template preserving the structure
   and all twelve thresholds from `analysis/gate3prime-preregistration.md`. Do not lower or move any
   threshold. Include the optional-harder-not-allowed rule.
5. `templates/gate-criteria.md` — the 12-criterion scorecard plus the 43/60/80 bps cost tiers and
   the "report must be rendered from JSON" rule.
6. `docs/validation-service.md` — a one-to-two page offer page: what the paid audit does
   (pre-registration, data verification, sealed slice, purged walk-forward, bootstrap, stress,
   JSON-rendered report, evidence-based audit), what it explicitly does **not** do (no trade
   signals, no guaranteed returns, no live keys, no execution), the deliverables, and an intake
   checklist. Write pricing as `TBD — pending owner gate`, not a number.
7. `DATA.md` — data dictionary for `data/history`, `data/spot`, `data/market`: symbols, bar counts,
   funding counts, schemas, checksums, the 34.5-day leading spot gap, `gap_policy: report`, zero
   synthetic bars, and a warning that Bybit redistribution terms must be checked before any
   Parquet is published. Do not copy raw Parquet anywhere.
8. `analysis/validation-service-B-report.md` — your completion report: files written, sources used,
   link-check result, and any open question for the owner.

## Constraints — non-negotiable

- **Never commit or push.** Stage nothing. Leave all changes unstaged in the working tree.
- Do not invent numbers. Every quantitative statement must already appear in the sources above.
- Do not claim profitability, a tradeable edge, or that anything is "proven". The word "stop"
  and the failed gates must remain central.
- Do not modify `src/`, `research/`, `scripts/`, `tests/`, `data/`, `README.md`, `analysis/STATUS.md`,
  any existing ADR, or either existing commit.
- Do not read the sealed test slice.
- All Markdown links you add must resolve against files that exist in the repo. If a link target
  does not exist, remove or correct the link.
- Worker A owns `pyproject.toml`, `requirements.lock`, `LICENSE`, `DATA_LICENSE`, `tests/__init__.py`
  files, and `scripts/check.sh`. Do not touch those. You may read `pyproject.toml` once it exists
  to name the package correctly in `docs/validation-service.md`.

## Ownership

You may create/edit only: files under `docs/publication/`, `templates/`,
`docs/validation-service.md`, `DATA.md`, and `analysis/validation-service-B-report.md`.

## Observable acceptance

- Every one of the eight files above exists and is non-empty.
- No numeric claim in your prose is absent from the cited sources (self-check this explicitly).
- All relative Markdown links resolve to existing paths.
- `git status --short` shows no changes outside your owned files, nothing staged, no new commit.

## Completion

Inspect your own work, then send exactly one `worker_done` from your dispatched terminal with
`--outcome succeeded` (or `failed` if blocked), a three-sentence executive summary, both lifecycle
IDs from your preamble, `--files-modified` with real paths, and
`--report-path analysis/validation-service-B-report.md`. Then end your turn and idle.
