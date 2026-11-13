# Phase 4 — Backtest & Robustness Suite (Spec I, reworked after rejection; closed under Spec I2)

**Status:** All 3 registered candidates FAIL
**Audit trail:** First delivery was rejected — the report contradicted its own artifacts and three sections were fabricated — then reworked and re-derived from the results JSON; the coordinator independently reproduced the command output.
**Generated (UTC):** 2026-10-30T09:28:36.754847+00:00
**Command:** `python3 -m src.backtest.cli`
**Schema version:** 2
**Sealed test slice:** [2025-07-01T00:00:00+00:00, 2026-10-01T00:00:00+00:00) — read: false (guard passed: true)

> Every table below is rendered mechanically by `src.backtest.report.render_report()` from `analysis/phase4_results.json`. No number in this document is typed by hand; anything undefined reads **not computed**.

## Artifact consistency (Spec I1 §A)

| Field | Resolution |
|---|---|
| payoff | OOS payoff is read from aggregate trades in this JSON |
| max_dd | chained OOS portfolio drawdown replaces median-of-folds |
| stability_grid_size | grid_size is 2*params+1, stored per candidate |
| stability_profitable | profitable_count/grid_size, stored per candidate |
| vol_breakout_1x_profitable | stress.1x.profitable is computed, not asserted |

## In-sample (train slice)

Descriptive only; **not gate-eligible**. Window: train slice [2021-06-01T00:00:00+00:00, 2024-01-01T00:00:00+00:00); descriptive, not gate-eligible.

| Candidate | Trades | Win rate | Expectancy | PF | Payoff | Max DD | Sharpe | Calmar | MC profitable % | 2× cost profitable | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| trend-breakout | 322 | 0.3447 | -0.003179 | 0.8077 | 1.5354 | 0.5327 | -0.6301 | -0.3928 | 5.8% | false | FAIL — failed on expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| mean-reversion | 629 | 0.5978 | -0.002507 | 0.7712 | 0.5189 | 0.6209 | -1.1819 | -0.4780 | 0.2% | false | FAIL — failed on expectancy>0, profit_factor>=1.3, payoff>=0.8, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| vol-breakout | 228 | 0.4035 | 0.002546 | 1.3088 | 1.9347 | 0.1448 | 0.6781 | 0.6948 | 88.4% | true | FAIL — failed on MC>=95% profitable, stability>=80% profitable, >=70% positive monthly |

## Out-of-sample (validation slice)

validation slice [2024-01-01T00:00:00+00:00, 2025-07-01T00:00:00+00:00); every fold val_start >= 2024-01-01 and is_oos=true.

**Max-DD convention:** concatenated equal-weight OOS equity curve: per-symbol fold equity curves chained multiplicatively, then averaged across symbols; the reported max drawdown is from that single curve. Median/worst fold drawdowns are stored alongside for transparency..

| Candidate | Trades | Win rate | Expectancy | PF | Payoff | Max DD | Sharpe | Calmar | MC profitable % | 2× cost profitable | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| trend-breakout | 190 | 0.3158 | -0.003212 | 0.7815 | 1.6931 | 0.4141 | -0.8426 | -0.5232 | 7.9% | false | FAIL — failed on trades>=200, expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| mean-reversion | 351 | 0.5926 | -0.002339 | 0.7758 | 0.5334 | 0.4057 | -1.0781 | -0.6458 | 2.5% | false | FAIL — failed on expectancy>0, profit_factor>=1.3, payoff>=0.8, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| vol-breakout | 110 | 0.3727 | -0.004476 | 0.6402 | 1.0773 | 0.3013 | -1.1824 | -0.5392 | 4.2% | false | FAIL — failed on trades>=200, expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |

## Per-symbol OOS breakdown
Real per-symbol trade and PnL shares, so single-pair concentration is visible rather than asserted.
### trend-breakout

| Symbol | Trades | Trade share | Win rate | Expectancy | PF | Max DD | Final equity | Gross-PnL share |
|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 95 | 50.0% | 0.3368 | -0.002661 | 0.7924 | 0.3917 | 0.7409 | 43.9% |
| ETHUSDT | 95 | 50.0% | 0.2947 | -0.003762 | 0.7730 | 0.4537 | 0.6466 | 56.1% |
### mean-reversion

| Symbol | Trades | Trade share | Win rate | Expectancy | PF | Max DD | Final equity | Gross-PnL share |
|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 171 | 48.7% | 0.5731 | -0.003279 | 0.6700 | 0.4966 | 0.5483 | 43.6% |
| ETHUSDT | 180 | 51.3% | 0.6111 | -0.001446 | 0.8674 | 0.3891 | 0.7205 | 56.4% |
### vol-breakout

| Symbol | Trades | Trade share | Win rate | Expectancy | PF | Max DD | Final equity | Gross-PnL share |
|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 54 | 49.1% | 0.3148 | -0.005638 | 0.5099 | 0.3984 | 0.7274 | 41.8% |
| ETHUSDT | 56 | 50.9% | 0.4286 | -0.003356 | 0.7485 | 0.2671 | 0.8062 | 58.2% |

## Purged walk-forward folds
**Purge:** train_end = val_start - max(embargo_bars, measured max holding bars); training samples whose label window could overlap validation are removed before scoring
**Fold definition:** OOS folds are carved from the validation slice only; every fold has `val_start >= 2024-01-01` and `is_oos = true`.

### Fold windows
| Fold | Train start | Train end (purged) | Validation start | Validation end | Embargo bars | Purge bars | Max holding | OOS? |
|---|---|---|---|---|---|---|---|---|
| 1 | 2021-06-01T00:00:00+00:00 | 2023-12-22T00:00:00+00:00 | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 240 | 240 | 107 | true |
| 2 | 2021-06-01T00:00:00+00:00 | 2024-05-06T18:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 240 | 240 | 107 | true |
| 3 | 2021-06-01T00:00:00+00:00 | 2024-09-20T12:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 240 | 240 | 107 | true |
| 4 | 2021-06-01T00:00:00+00:00 | 2025-02-04T06:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 240 | 240 | 107 | true |
### trend-breakout
Measured max holding: **107 bars**; median fold max DD 0.2170, worst fold max DD 0.2490.

| Fold | Symbol | Val start | Val end | Bars | Trades | Win rate | Expectancy | PF | Payoff | Max DD | Calmar | OOS? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | BTCUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 22 | 0.2727 | -0.001602 | 0.9045 | 2.4121 | 0.1684 | -0.8364 | true |
| 1 | ETHUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 24 | 0.3333 | -0.006184 | 0.6170 | 1.2340 | 0.2299 | -1.5075 | true |
| 2 | BTCUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 26 | 0.3846 | -0.004501 | 0.6423 | 1.0276 | 0.2131 | -1.3373 | true |
| 2 | ETHUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 21 | 0.3333 | 0.003226 | 1.2288 | 2.4576 | 0.2209 | 0.5866 | true |
| 3 | BTCUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 26 | 0.3077 | -0.005117 | 0.6470 | 1.4558 | 0.2125 | -1.5121 | true |
| 3 | ETHUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 25 | 0.2800 | -0.008662 | 0.4179 | 1.0745 | 0.2490 | -1.8242 | true |
| 4 | BTCUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 21 | 0.3810 | 0.001548 | 1.2251 | 1.9907 | 0.0767 | 1.0003 | true |
| 4 | ETHUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 25 | 0.2400 | -0.002407 | 0.8840 | 2.7993 | 0.2251 | -1.0012 | true |
### mean-reversion
Measured max holding: **84 bars**; median fold max DD 0.1892, worst fold max DD 0.2438.

| Fold | Symbol | Val start | Val end | Bars | Trades | Win rate | Expectancy | PF | Payoff | Max DD | Calmar | OOS? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | BTCUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 51 | 0.5882 | -0.003130 | 0.7101 | 0.4970 | 0.2407 | -1.5461 | true |
| 1 | ETHUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 43 | 0.5349 | -0.003795 | 0.6434 | 0.5594 | 0.2438 | -1.5355 | true |
| 2 | BTCUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 40 | 0.5250 | -0.004775 | 0.5936 | 0.5370 | 0.2233 | -1.8762 | true |
| 2 | ETHUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 49 | 0.6735 | -0.001568 | 0.8701 | 0.4219 | 0.1920 | -1.1858 | true |
| 3 | BTCUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 43 | 0.5581 | -0.002782 | 0.6769 | 0.5359 | 0.1864 | -1.5417 | true |
| 3 | ETHUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 45 | 0.6000 | -0.001371 | 0.8699 | 0.5799 | 0.1553 | -1.2105 | true |
| 4 | BTCUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 37 | 0.6216 | -0.002446 | 0.7067 | 0.4302 | 0.1721 | -1.3203 | true |
| 4 | ETHUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 43 | 0.6279 | 0.000965 | 1.0945 | 0.6486 | 0.1391 | 0.4441 | true |
### vol-breakout
Measured max holding: **42 bars**; median fold max DD 0.1581, worst fold max DD 0.2229.

| Fold | Symbol | Val start | Val end | Bars | Trades | Win rate | Expectancy | PF | Payoff | Max DD | Calmar | OOS? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | BTCUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 8 | 0.7500 | 0.018147 | 5.2533 | 1.7511 | 0.0770 | 5.9453 | true |
| 1 | ETHUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 15 | 0.2667 | -0.008750 | 0.4308 | 1.1848 | 0.1695 | -1.8039 | true |
| 2 | BTCUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 15 | 0.4000 | -0.006900 | 0.3533 | 0.5300 | 0.1177 | -2.0970 | true |
| 2 | ETHUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 11 | 0.5455 | -0.003689 | 0.7668 | 0.6390 | 0.1590 | -0.7457 | true |
| 3 | BTCUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 18 | 0.1667 | -0.011683 | 0.2186 | 1.0928 | 0.2229 | -1.9616 | true |
| 3 | ETHUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 15 | 0.4000 | 0.003175 | 1.2997 | 1.9495 | 0.1612 | 0.6345 | true |
| 4 | BTCUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 13 | 0.1538 | -0.010448 | 0.1395 | 0.7674 | 0.1572 | -1.9613 | true |
| 4 | ETHUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 15 | 0.5333 | -0.004249 | 0.6531 | 0.5714 | 0.1457 | -1.1408 | true |

## Monte Carlo (bootstrap of OOS trade sequence, seed 12345)

**Requirement:** ≥95% of resamples profitable.

| Candidate | Resamples | Median final equity | p5 final equity | p95 final equity | Median max DD | p5 max DD | p95 max DD | % profitable |
|---|---|---|---|---|---|---|---|---|
| trend-breakout | 1000 | 0.4825 | 0.2132 | 1.1300 | 0.6205 | 0.3654 | 0.8066 | 7.9% |
| mean-reversion | 1000 | 0.3964 | 0.1698 | 0.8405 | 0.6650 | 0.3920 | 0.8434 | 2.5% |
| vol-breakout | 1000 | 0.5782 | 0.3622 | 0.9592 | 0.4712 | 0.2498 | 0.6583 | 4.2% |

## Parameter stability (±20% per parameter, 2 points + base)

Primary scan: BTCUSDT train+validation combined (continuity with the prior JSON artifact; grid size 21/21/27).  Diagnostic scan: BTCUSDT validation-only (stricter diagnostic).  Grid size = `2 × parameters + 1`.

**Requirement:** ≥80% of grid points profitable (primary scan).

| Candidate | Params | Grid size | Profitable | Fraction | ≥80%? | OOS-only grid | OOS-only profitable | OOS-only fraction |
|---|---|---|---|---|---|---|---|---|
| trend-breakout | 10 | 21 | 0 | 0.0% | false | 21 | 0 | 0.0% |
| mean-reversion | 10 | 21 | 0 | 0.0% | false | 21 | 0 | 0.0% |
| vol-breakout | 13 | 27 | 13 | 48.1% | false | 27 | 1 | 3.7% |

## Fee / slippage / impact stress
Cost model: fee 5.5 bps/side, slippage 2.0 bps/side, market impact 1.0 bps/side → one-way 8.5 bps, round-trip 17.0 bps. Stress: 2x fee + slippage + market impact.

### trend-breakout

| Scenario | One-way bps | Final equity | Profitable |
|---|---|---|---|
| 1x | 8.5 | 0.7065 | false |
|   1x · BTCUSDT | 8.5 | 0.8064 | false |
|   1x · ETHUSDT | 8.5 | 0.6065 | false |
| 2x | 17.0 | 0.5953 | false |
|   2x · BTCUSDT | 17.0 | 0.6790 | false |
|   2x · ETHUSDT | 17.0 | 0.5116 | false |
### mean-reversion

| Scenario | One-way bps | Final equity | Profitable |
|---|---|---|---|
| 1x | 8.5 | 0.6930 | false |
|   1x · BTCUSDT | 8.5 | 0.5738 | false |
|   1x · ETHUSDT | 8.5 | 0.8122 | false |
| 2x | 17.0 | 0.5038 | false |
|   2x · BTCUSDT | 17.0 | 0.4210 | false |
|   2x · ETHUSDT | 17.0 | 0.5867 | false |
### vol-breakout

| Scenario | One-way bps | Final equity | Profitable |
|---|---|---|---|
| 1x | 8.5 | 0.8166 | false |
|   1x · BTCUSDT | 8.5 | 0.8011 | false |
|   1x · ETHUSDT | 8.5 | 0.8322 | false |
| 2x | 17.0 | 0.7398 | false |
|   2x · BTCUSDT | 17.0 | 0.7270 | false |
|   2x · ETHUSDT | 17.0 | 0.7527 | false |

## Monthly slices
Real calendar-month buckets (UTC) by trade realisation time. **Requirement:** positive expectancy in ≥70% of months.

### trend-breakout

Positive months: **5 / 18 = 27.8%**.

| Month | Trades | Win rate | Expectancy | Net return | Positive? |
|---|---|---|---|---|---|
| 2024-01 | 10 | 0.1000 | -0.017803 | -0.178031 | false |
| 2024-02 | 16 | 0.5625 | 0.016736 | 0.267769 | true |
| 2024-03 | 10 | 0.3000 | -0.008717 | -0.087168 | false |
| 2024-04 | 6 | 0.0000 | -0.020237 | -0.121421 | false |
| 2024-05 | 6 | 0.1667 | -0.019530 | -0.117179 | false |
| 2024-06 | 11 | 0.3636 | -0.004673 | -0.051406 | false |
| 2024-07 | 12 | 0.5000 | 0.003851 | 0.046215 | true |
| 2024-08 | 8 | 0.6250 | 0.022069 | 0.176549 | true |
| 2024-09 | 14 | 0.1429 | -0.012020 | -0.168280 | false |
| 2024-10 | 9 | 0.4444 | -0.001312 | -0.011809 | false |
| 2024-11 | 15 | 0.2000 | -0.002318 | -0.034768 | false |
| 2024-12 | 10 | 0.3000 | -0.009400 | -0.094001 | false |
| 2025-01 | 14 | 0.2143 | -0.014034 | -0.196478 | false |
| 2025-02 | 4 | 0.5000 | -0.007714 | -0.030855 | false |
| 2025-03 | 11 | 0.3636 | -0.009945 | -0.109390 | false |
| 2025-04 | 9 | 0.3333 | 0.011246 | 0.101218 | true |
| 2025-05 | 14 | 0.2857 | 0.002110 | 0.029543 | true |
| 2025-06 | 11 | 0.2727 | -0.002794 | -0.030731 | false |
### mean-reversion

Positive months: **4 / 18 = 22.2%**.

| Month | Trades | Win rate | Expectancy | Net return | Positive? |
|---|---|---|---|---|---|
| 2024-01 | 15 | 0.6667 | -0.001387 | -0.020799 | false |
| 2024-02 | 22 | 0.6364 | -0.002706 | -0.059521 | false |
| 2024-03 | 20 | 0.5000 | -0.003775 | -0.075490 | false |
| 2024-04 | 24 | 0.4583 | -0.008227 | -0.197438 | false |
| 2024-05 | 16 | 0.6875 | 0.004553 | 0.072843 | true |
| 2024-06 | 19 | 0.6316 | -0.000454 | -0.008624 | false |
| 2024-07 | 17 | 0.5294 | -0.008813 | -0.149820 | false |
| 2024-08 | 24 | 0.5833 | -0.001804 | -0.043293 | false |
| 2024-09 | 26 | 0.6154 | -0.004172 | -0.108473 | false |
| 2024-10 | 17 | 0.5882 | -0.003673 | -0.062446 | false |
| 2024-11 | 21 | 0.6190 | -0.000666 | -0.013995 | false |
| 2024-12 | 25 | 0.5600 | -0.001089 | -0.027216 | false |
| 2025-01 | 17 | 0.4706 | -0.004872 | -0.082822 | false |
| 2025-02 | 11 | 0.7273 | 0.001075 | 0.011827 | true |
| 2025-03 | 20 | 0.5500 | 0.000879 | 0.017578 | true |
| 2025-04 | 17 | 0.7059 | -0.003421 | -0.058151 | false |
| 2025-05 | 19 | 0.6842 | 0.006022 | 0.114413 | true |
| 2025-06 | 21 | 0.5714 | -0.006167 | -0.129499 | false |
### vol-breakout

Positive months: **5 / 18 = 27.8%**.

| Month | Trades | Win rate | Expectancy | Net return | Positive? |
|---|---|---|---|---|---|
| 2024-01 | 2 | 0.5000 | -0.012764 | -0.025528 | false |
| 2024-02 | 9 | 0.4444 | 0.009352 | 0.084169 | true |
| 2024-03 | 4 | 0.7500 | 0.007138 | 0.028553 | true |
| 2024-04 | 5 | 0.0000 | -0.014888 | -0.074440 | false |
| 2024-05 | 3 | 0.6667 | 0.000389 | 0.001167 | true |
| 2024-06 | 6 | 0.5000 | -0.000360 | -0.002160 | false |
| 2024-07 | 4 | 0.2500 | -0.032629 | -0.130517 | false |
| 2024-08 | 5 | 0.4000 | -0.003412 | -0.017062 | false |
| 2024-09 | 11 | 0.5455 | 0.000515 | 0.005663 | true |
| 2024-10 | 7 | 0.2857 | -0.007586 | -0.053102 | false |
| 2024-11 | 7 | 0.2857 | 0.013990 | 0.097929 | true |
| 2024-12 | 6 | 0.3333 | -0.010833 | -0.064996 | false |
| 2025-01 | 10 | 0.3000 | -0.007372 | -0.073724 | false |
| 2025-02 | 5 | 0.2000 | -0.016347 | -0.081737 | false |
| 2025-03 | 6 | 0.5000 | -0.004900 | -0.029400 | false |
| 2025-04 | 7 | 0.0000 | -0.015085 | -0.105594 | false |
| 2025-05 | 7 | 0.5714 | -0.005195 | -0.036363 | false |
| 2025-06 | 6 | 0.3333 | -0.002542 | -0.015254 | false |

## Market regimes (OOS window)

### Out-of-sample

Window: `2024-01-01T00:00:00+00:00` → `2025-07-01T00:00:00+00:00`. Regimes OK: **true**.

| Symbol | ADX bars | Trending % | Range % | Transition % | ADX median | Realised vol (ann.) median | OK? |
|---|---|---|---|---|---|---|---|
| BTCUSDT | 13114 | 50.2% | 32.0% | 17.8% | 25.05 | not computed | true |
| ETHUSDT | 13114 | 48.2% | 32.0% | 19.7% | 24.52 | not computed | true |
### In-sample

Window: `2021-06-01T00:00:00+00:00` → `2024-01-01T00:00:00+00:00`. Regimes OK: **true**.

| Symbol | ADX bars | Trending % | Range % | Transition % | ADX median | Realised vol (ann.) median | OK? |
|---|---|---|---|---|---|---|---|
| BTCUSDT | 22642 | 51.2% | 30.3% | 18.5% | 25.38 | not computed | true |
| ETHUSDT | 22642 | 51.7% | 29.2% | 19.1% | 25.44 | not computed | true |
**Method:** Wilder ADX(14); trending ≥25, range-bound ≤20. The gate requires both regimes to cover ≥10% of valid OOS bars for every symbol; an unmeasurable window reads **NOT VERIFIED**, never a pass.


## Disqualification audit (evidence, not assertion)

### trend-breakout

| Shortcut | Result | Tested how |
|---|---|---|
| lookahead | clean | truncated all bars after the cutoff and compared every signal up to the cutoff (bar 17991); repeated on a wrapped copy that uses the next bar's clean target |
| survivorship bias | clean | evaluated the complete fixed stored universe for the slice (BTCUSDT, ETHUSDT); coverage is recorded below. No delisted-pair history exists in this dataset, so a true delisting test is outside the data's scope. |
| funding omission on perps | clean | ran identical signals on the full train+validation series with charge_funding=True vs False; a non-zero equity difference is evidence that historical funding is actually charged |
| single-pair concentration | clean | reported real per-symbol OOS trade and gross-PnL shares; flag if any pair has <20% of trades, zero trades, or >80% of gross PnL |

| Shortcut | Evidence | Value |
|---|---|---|
| lookahead | injection caught | true |
| lookahead | clean past invariant | true |
| survivorship bias | BTCUSDT bars | 35784 |
| survivorship bias | ETHUSDT bars | 35784 |
| funding omission on perps | BTCUSDT on−off equity | -0.00481557 |
| funding omission on perps | ETHUSDT on−off equity | -0.01096908 |
| single-pair concentration | BTCUSDT trade share | 50.0% |
| single-pair concentration | ETHUSDT trade share | 50.0% |
### mean-reversion

| Shortcut | Result | Tested how |
|---|---|---|
| lookahead | clean | truncated all bars after the cutoff and compared every signal up to the cutoff (bar 17896); repeated on a wrapped copy that uses the next bar's clean target |
| survivorship bias | clean | evaluated the complete fixed stored universe for the slice (BTCUSDT, ETHUSDT); coverage is recorded below. No delisted-pair history exists in this dataset, so a true delisting test is outside the data's scope. |
| funding omission on perps | clean | ran identical signals on the full train+validation series with charge_funding=True vs False; a non-zero equity difference is evidence that historical funding is actually charged |
| single-pair concentration | clean | reported real per-symbol OOS trade and gross-PnL shares; flag if any pair has <20% of trades, zero trades, or >80% of gross PnL |

| Shortcut | Evidence | Value |
|---|---|---|
| lookahead | injection caught | true |
| lookahead | clean past invariant | true |
| survivorship bias | BTCUSDT bars | 35784 |
| survivorship bias | ETHUSDT bars | 35784 |
| funding omission on perps | BTCUSDT on−off equity | -0.00184989 |
| funding omission on perps | ETHUSDT on−off equity | 0.00842887 |
| single-pair concentration | BTCUSDT trade share | 48.7% |
| single-pair concentration | ETHUSDT trade share | 51.3% |
### vol-breakout

| Shortcut | Result | Tested how |
|---|---|---|
| lookahead | clean | truncated all bars after the cutoff and compared every signal up to the cutoff (bar 17896); repeated on a wrapped copy that uses the next bar's clean target |
| survivorship bias | clean | evaluated the complete fixed stored universe for the slice (BTCUSDT, ETHUSDT); coverage is recorded below. No delisted-pair history exists in this dataset, so a true delisting test is outside the data's scope. |
| funding omission on perps | clean | ran identical signals on the full train+validation series with charge_funding=True vs False; a non-zero equity difference is evidence that historical funding is actually charged |
| single-pair concentration | clean | reported real per-symbol OOS trade and gross-PnL shares; flag if any pair has <20% of trades, zero trades, or >80% of gross PnL |

| Shortcut | Evidence | Value |
|---|---|---|
| lookahead | injection caught | true |
| lookahead | clean past invariant | true |
| survivorship bias | BTCUSDT bars | 35784 |
| survivorship bias | ETHUSDT bars | 35784 |
| funding omission on perps | BTCUSDT on−off equity | -0.00686317 |
| funding omission on perps | ETHUSDT on−off equity | -0.00879973 |
| single-pair concentration | BTCUSDT trade share | 49.1% |
| single-pair concentration | ETHUSDT trade share | 50.9% |

## Data, splits and cost model

- Symbols: BTCUSDT, ETHUSDT
- Embargo bars: 240
- Folds: 4
- Market-impact coefficient: 1.0000 bps/side
- Monthly bucketing: calendar month (UTC) of trade exit/realisation time
- Regime method: Wilder ADX(14) on OOS bars: trending >=25, range-bound <=20; gate requires both >=10% of valid bars for every symbol
- Parameter selection: candidate.defaults as registered; no Phase-4 parameter selection on evaluation folds. (The Phase-3 train-only sweep is documented in analysis/phase3-strategy-lab.md and was not re-tuned here.)
- Sealed guard passed: true; test slice read: false

| Symbol | Train bars | Validation bars | Combined bars |
|---|---|---|---|
| BTCUSDT | 22656 | 13128 | 35784 |
| ETHUSDT | 22656 | 13128 | 35784 |

## Verdict
**Compound gate:** All 3 registered candidates FAIL.
| Candidate | Verdict | Failed criteria (measured) |
|---|---|---|
| trend-breakout | FAIL — failed on trades>=200, expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly | trades>=200, expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| mean-reversion | FAIL — failed on expectancy>0, profit_factor>=1.3, payoff>=0.8, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly | expectancy>0, profit_factor>=1.3, payoff>=0.8, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| vol-breakout | FAIL — failed on trades>=200, expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly | trades>=200, expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
### trend-breakout — criteria detail

| Criterion | Value | Threshold | Pass |
|---|---|---|---|
| trades>=200 | 190 | 200 | false |
| regimes>=2 | true | trending and range-bound each >=10% of OOS bars | true |
| expectancy>0 | -0.003212 | 0 | false |
| profit_factor>=1.3 | 0.7815 | 1.3 | false |
| payoff>=0.8 | 1.693 | 0.8 | true |
| maxDD<=20% | 41.41 | 20 | false |
| calmar>=0.5 | -0.5232 | 0.5 | false |
| MC>=95% profitable | 7.9 | 95 | false |
| stability>=80% profitable | 0 | 80 | false |
| 2x fee/slippage profitable | false | true | false |
| >=70% positive monthly | 27.78 | 70 | false |
### mean-reversion — criteria detail

| Criterion | Value | Threshold | Pass |
|---|---|---|---|
| trades>=200 | 351 | 200 | true |
| regimes>=2 | true | trending and range-bound each >=10% of OOS bars | true |
| expectancy>0 | -0.002339 | 0 | false |
| profit_factor>=1.3 | 0.7758 | 1.3 | false |
| payoff>=0.8 | 0.5334 | 0.8 | false |
| maxDD<=20% | 40.57 | 20 | false |
| calmar>=0.5 | -0.6458 | 0.5 | false |
| MC>=95% profitable | 2.5 | 95 | false |
| stability>=80% profitable | 0 | 80 | false |
| 2x fee/slippage profitable | false | true | false |
| >=70% positive monthly | 22.22 | 70 | false |
### vol-breakout — criteria detail

| Criterion | Value | Threshold | Pass |
|---|---|---|---|
| trades>=200 | 110 | 200 | false |
| regimes>=2 | true | trending and range-bound each >=10% of OOS bars | true |
| expectancy>0 | -0.004476 | 0 | false |
| profit_factor>=1.3 | 0.6402 | 1.3 | false |
| payoff>=0.8 | 1.077 | 0.8 | true |
| maxDD<=20% | 30.13 | 20 | false |
| calmar>=0.5 | -0.5392 | 0.5 | false |
| MC>=95% profitable | 4.2 | 95 | false |
| stability>=80% profitable | 48.15 | 80 | false |
| 2x fee/slippage profitable | false | true | false |
| >=70% positive monthly | 27.78 | 70 | false |

## Reproduction

```bash
python3 -m src.backtest.cli
```

Artifacts written by the command:
- `analysis/phase4_results.json` (schema 2)
- `analysis/phase4_audit.json`
- `analysis/phase4-backtest-robustness.md` (this file, rendered from the JSON)

Data: `data/history` (Bybit v5 linear USDT perps, 1h). Splits: train, validation only; the sealed test slice is refused by `src.strategy.splits.load_slice`.

## Changes made during this rework

- Rewrote `src/backtest/engine.py`: real 1.0 bps/side market-impact term wired into every evaluation; 2x stress scales the full one-way cost (fee + slippage + impact).
- Added `src/backtest/trades.py`: per-trade timestamps and holding periods, with an assertion that extracted returns equal `run_backtest().trade_returns`.
- Added `src/backtest/metrics.py`: chained OOS equity curve, real calendar-month bucketing, per-symbol shares, curve metrics.
- Rewrote `src/backtest/walkforward.py`: OOS folds restricted to the validation slice; training windows purged by `max(embargo, measured max holding)`.
- Rewrote `src/backtest/robustness.py`: engine-based stability and cost stress, bootstrap Monte Carlo, funding on/off.
- Rewrote `src/backtest/audit.py`: lookahead injection that the detector must catch, funding on/off evidence, per-symbol concentration, coverage.
- Added `src/backtest/regimes.py`: measured ADX(14) regime mix.
- Moved the runner from repo-root `run_phase4.py` to `src/backtest/cli.py`; added `src/backtest/report.py` so this document is rendered from the JSON.
- No changes to `src/strategy/**` or `src/strategy/candidates/v2/**`.
