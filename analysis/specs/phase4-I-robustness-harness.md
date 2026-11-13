# Spec I — Phase 4 robustness harness + GATE-3 verdict

**Assigned to:** one opencode worker. **Runs in parallel with Spec J** (strategy redesign),
which writes only inside `src/strategy/candidates/v2/**`. Do not touch that directory.

**Read first:** `docs/prompts/phase4-backtest-robustness.md` (source of truth),
`docs/prompts/gates-and-acceptance.md` (§A–D compound criteria, GATE-3),
`analysis/phase3-strategy-lab.md`, `analysis/phase3-splits.json`,
`analysis/phase2b-history-dataset.md`, `docs/decisions/ADR-001-stack-selection.md`.

## Mission

Build the evaluation engine that decides whether a candidate may proceed to paper trading,
then **produce the verdict, not just numbers**. Evaluate the **three existing candidates**
(`trend-breakout`, `mean-reversion`, `vol-breakout`) that are registered today. Do not
evaluate anything under `src/strategy/candidates/v2/`.

Expected outcome: they fail. That is a valid result — report it plainly and name the
criterion that kills each one. **Do not tune a strategy to make it pass.**

## Data and the sealed slice

`data/history` (Bybit v5 linear USDT perps, 1h). Slices from `src/strategy/splits.py`:

| Slice | Range |
|---|---|
| train | 2021-06-01 .. 2024-01-01 |
| validation | 2024-01-01 .. 2025-07-01 |
| **test (SEALED)** | **2025-07-01 .. 2026-10-01** |

**The test slice must not be read.** Build folds only from train+validation. If your
harness needs a held-out tail, carve it from *validation*, never from test. Prove your guard
by asserting `load_slice("test", ...)` raises and that no code path requests it.

## Required artifacts (`src/backtest/**`, `tests/backtest/**`)

1. **Purged walk-forward** with an embargo ≥ the longest indicator lookback (240 bars), over
   ≥4 folds. Every reported metric is an out-of-sample aggregate. Report per-fold ranges and
   metrics; no fold may be omitted.
2. **Full cost model**: taker/maker fees, slippage, a simple market-impact term, and
   **funding from actual historical rates**. Reuse `src/strategy/costs.py` where it fits.
3. **Monte Carlo**: ≥1,000 bootstrap resamples of the trade sequence; report median / p5 /
   p95 of final equity and of max drawdown, plus the fraction of resamples that stay
   profitable.
4. **Parameter stability**: perturb every parameter ±20% on a grid; report the fraction of the
   grid that remains profitable and describe the surface (a narrow spike = fail).
5. **Fee/slippage stress**: re-run the best fold at 1× and 2×.
6. **Monthly slices**: per-month win rate, expectancy, trade count out-of-sample.
7. **Disqualification audit** (§D): lookahead, survivorship bias, funding omission, single-pair
   concentration — one line each: `shortcut | tested how | clean/violated`.

## Hard rules

* Do **not** read the sealed test slice. A disqualifying violation invalidates the report.
* Do **not** select parameters on evaluation folds. Selection is train-only and the procedure
  must be stated.
* Do **not** modify `src/strategy/**` except to fix a genuine bug, and every change must be
  listed in `## Changes made during this phase`. Silent edits are disqualifying.
  **In particular never edit `src/strategy/candidates/v2/**`** — Spec J owns it.
* Every metric must be reproducible by one documented command from `data/history`.
  Metrics you did not compute must say **"not computed"** — never a plausible number.
* Do not touch `candidates/`, `docs/**`, `analysis/specs/**`, `src/data/**`.
* Write `analysis/phase4-backtest-robustness.md` **incrementally**: create it with all section
  headings first, then rewrite after each artifact lands.

## Ownership

You own exactly: `src/backtest/**`, `tests/backtest/**`,
`analysis/phase4-backtest-robustness.md`.

## Observable acceptance

The report must contain, in this order: the **required reporting table** for in-sample and
out-of-sample (`Trades | Win rate | Expectancy | Profit factor | Payoff | Max DD | Sharpe |
Calmar | MC profitability % | 2× fee profitable | Verdict`); `## Walk-forward folds`;
`## Monte Carlo`; `## Parameter stability`; `## Fee/slippage stress`; `## Monthly slices`;
`## Disqualification audit`; `## Reproduction`; `## Verdict` (PASS/FAIL per candidate naming
the failed criterion); `## Changes made during this phase`.

A verdict of PASS requires every §A–D criterion and the MC/stability/fee artifacts. If a
candidate achieves ≥65% win rate but fails anything else, the report must explicitly say:
**FAIL — win rate target met but compound gate failed on <criterion>**.

End with `worker_done --outcome succeeded --report-path analysis/phase4-backtest-robustness.md`.
