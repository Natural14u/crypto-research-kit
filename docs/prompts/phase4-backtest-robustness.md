# Phase 4 — Backtest & Robustness Suite

**Blocked by:** Phase 3 exit criteria met. **Gates:** produces GATE-3 (machine gate).

**Target**
`src/backtest/**` (new package) and `analysis/phase4-backtest-robustness.md`.

**Change**
Build the **evaluation engine and robustness suite** that decides whether any candidate
strategy is allowed to proceed to paper trading. This phase produces the verdict, not
just numbers.

The suite must implement, using the engine selected in ADR-001:
1. **Purged walk-forward evaluation** with an embargo, over multiple folds, so every
   metric in the report is an out-of-sample aggregate, not a single-split number.
2. **Full cost model**: taker/maker fees, slippage (including a market-impact model),
   and **funding** for perpetual contracts. Costs come from the ADR-001 venue and are
   parameterized.
3. **Monte Carlo robustness**: bootstrap the trade sequence (≥1000 resamples) and report
   the distribution of final equity and max drawdown, plus the fraction of resamples
   that remain profitable.
4. **Parameter stability scan**: perturb every parameter by ±20% on a grid and report the
   fraction of the grid that remains profitable. A strategy whose profitable region is a
   narrow spike fails.
5. **Fee/slippage stress**: re-run the best fold at 2× fees and 2× slippage.
6. **Monthly slice consistency**: report per-month out-of-sample metrics.
7. **A disqualification audit** implementing section D of
   [`gates-and-acceptance.md`](gates-and-acceptance.md): explicitly test for lookahead,
   survivorship bias, funding omission on perps, and single-pair concentration.

**Constraints**
- **The test slice stays sealed.** Only folds built from the train/validation slices
  defined in Phase 3 are used. A worker that reads the test slice here is a
  disqualifying protocol violation, and the report must be marked invalid.
- **No parameter selection on the evaluation folds.** If the suite chooses parameters,
  it does so on the train slice only and reports the selection procedure.
- **Every metric must be reproducible.** One command regenerates the whole report from
  the Phase 2 data. Include that command in the report.
- **Report metrics you did not compute as "not computed"**, never as a plausible
  number. A missing metric fails the gate; a fabricated one is worse.
- **Do not** change a strategy to make it pass. If the suite exposes a bug in a
  strategy, fix the bug in `src/strategy/` and re-run — and record the change in the
  report's `## Changes made during this phase` section. Silently changing code with no
  record is disqualifying.
- Do not touch `candidates/`.

**Ownership**
You own `src/backtest/**`, `analysis/phase4-backtest-robustness.md`, and
`tests/backtest/**`. You may read `src/data/**` and `src/strategy/**`. You may modify
`src/strategy/**` **only** to fix a bug you have documented in the report's change log.

**Observable acceptance**
`analysis/phase4-backtest-robustness.md` exists and contains:
1. The **required reporting table**, separately for in-sample and out-of-sample:
   `Trades | Win rate | Expectancy | Profit factor | Payoff | Max DD | Sharpe | Calmar | MC profitability % | 2× fee profitable | Verdict`
2. A `## Walk-forward folds` section: each fold's train/validation/test date ranges, and
   per-fold metrics. No fold may be omitted.
3. A `## Monte Carlo` section: resample count, the distribution summary (median, p5,
   p95 of final equity and of max drawdown), and the profitability fraction.
4. A `## Parameter stability` section: the perturbation grid definition, the profitable
   fraction, and a heatmap description.
5. A `## Fee/slippage stress` section: metrics at 1× and 2×.
6. A `## Monthly slices` section with per-month win rate, expectancy, and trade count.
7. A `## Disqualification audit` section with one line per prohibited shortcut:
   `shortcut | tested how | result (clean / violated)`.
8. A `## Reproduction` section: the exact command(s) and the environment details.
9. A `## Verdict` section: for each candidate, `PASS` or `FAIL` against the compound
   criteria in `gates-and-acceptance.md`, stating which criterion failed if FAIL.
10. A `## Changes made during this phase` section (may be empty, must exist).

A candidate passes **only** if every criterion in sections A–D of
`gates-and-acceptance.md` is satisfied. A 65% win rate that fails any other criterion
is a **FAIL**, and the report must say so explicitly.

**GATE-3 (machine)**
When the report is complete, the coordinator resolves GATE-3 on the basis of the
artifacts. It is auto-resolvable **only** if a `PASS` verdict is backed by the table
plus the Monte Carlo, parameter-stability, and fee-stress artifacts. A `PASS` without
those artifacts does not resolve the gate.

- `worker_done` is sent with `--report-path analysis/phase4-backtest-robustness.md`.
