# Phase 4b — v2 candidates through the Phase-4 gate (Spec I2 Task 4)

**Status:** All 3 registered candidates FAIL
**Audit trail:** Phase 4 first delivery was rejected (the report contradicted its own artifacts and three sections were fabricated), reworked, and independently reproduced by the coordinator. Phase 4b applies the identical compound gate to the registered candidates without re-tuning.
**Generated (UTC):** 2026-10-30T08:34:45.858531+00:00
**Command:** `python3 -m src.backtest.cli --registry v2 --out-prefix phase4b --report-name analysis/phase4b-v2-evaluation.md`
**Schema version:** 2
**Sealed test slice:** [2025-07-01T00:00:00+00:00, 2026-10-01T00:00:00+00:00) — read: false (guard passed: true)

> Every table below is rendered mechanically by `src.backtest.report.render_report()` from `analysis/phase4b_results.json`. No number in this document is typed by hand; anything undefined reads **not computed**.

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
| regime-switch | 657 | 0.3851 | -0.001825 | 0.6294 | 1.0050 | 0.4605 | -1.9570 | -0.4612 | 0.0% | false | FAIL — failed on expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| asym-trend | 324 | 0.3210 | -0.001251 | 0.9252 | 1.9571 | 0.4746 | -0.1831 | -0.2087 | 18.0% | false | FAIL — failed on expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| funding-fade | 18 | 0.5000 | 0.001921 | 1.2992 | 1.2992 | 0.0461 | 0.2090 | 0.1315 | 61.8% | true | FAIL — failed on trades>=200, profit_factor>=1.3, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, >=70% positive monthly |

## Out-of-sample (validation slice)

validation slice [2024-01-01T00:00:00+00:00, 2025-07-01T00:00:00+00:00); every fold val_start >= 2024-01-01 and is_oos=true.

**Max-DD convention:** concatenated equal-weight OOS equity curve: per-symbol fold equity curves chained multiplicatively, then averaged across symbols; the reported max drawdown is from that single curve. Median/worst fold drawdowns are stored alongside for transparency..

| Candidate | Trades | Win rate | Expectancy | PF | Payoff | Max DD | Sharpe | Calmar | MC profitable % | 2× cost profitable | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| regime-switch | 474 | 0.4114 | -0.001397 | 0.6566 | 0.9394 | 0.3077 | -2.3809 | -0.6636 | 0.0% | false | FAIL — failed on expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| asym-trend | 202 | 0.3564 | -0.000302 | 0.9775 | 1.7649 | 0.2464 | -0.1070 | -0.2449 | 34.7% | false | FAIL — failed on expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| funding-fade | 17 | 0.5294 | -0.006275 | 0.5774 | 0.5133 | 0.0850 | -0.6429 | -0.4378 | 16.3% | false | FAIL — failed on trades>=200, expectancy>0, profit_factor>=1.3, payoff>=0.8, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |

## Per-symbol OOS breakdown
Real per-symbol trade and PnL shares, so single-pair concentration is visible rather than asserted.
### regime-switch

| Symbol | Trades | Trade share | Win rate | Expectancy | PF | Max DD | Final equity | Gross-PnL share |
|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 246 | 51.9% | 0.3821 | -0.001581 | 0.5521 | 0.3531 | 0.6727 | 42.2% |
| ETHUSDT | 228 | 48.1% | 0.4430 | -0.001199 | 0.7421 | 0.2895 | 0.7480 | 57.8% |
### asym-trend

| Symbol | Trades | Trade share | Win rate | Expectancy | PF | Max DD | Final equity | Gross-PnL share |
|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 93 | 46.0% | 0.3548 | -0.000881 | 0.9262 | 0.2614 | 0.8840 | 39.9% |
| ETHUSDT | 109 | 54.0% | 0.3578 | 0.000193 | 1.0131 | 0.2981 | 0.9380 | 60.1% |
### funding-fade

| Symbol | Trades | Trade share | Win rate | Expectancy | PF | Max DD | Final equity | Gross-PnL share |
|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 11 | 64.7% | 0.5455 | -0.002305 | 0.7786 | 0.0761 | 0.9715 | 51.2% |
| ETHUSDT | 6 | 35.3% | 0.5000 | -0.013551 | 0.4104 | 0.1160 | 0.9180 | 48.8% |

## Purged walk-forward folds
**Purge:** train_end = val_start - max(embargo_bars, measured max holding bars); training samples whose label window could overlap validation are removed before scoring
**Fold definition:** OOS folds are carved from the validation slice only; every fold has `val_start >= 2024-01-01` and `is_oos = true`.

### Fold windows
| Fold | Train start | Train end (purged) | Validation start | Validation end | Embargo bars | Purge bars | Max holding | OOS? |
|---|---|---|---|---|---|---|---|---|
| 1 | 2021-06-01T00:00:00+00:00 | 2023-12-22T00:00:00+00:00 | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 240 | 240 | 5 | true |
| 2 | 2021-06-01T00:00:00+00:00 | 2024-05-06T18:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 240 | 240 | 5 | true |
| 3 | 2021-06-01T00:00:00+00:00 | 2024-09-20T12:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 240 | 240 | 5 | true |
| 4 | 2021-06-01T00:00:00+00:00 | 2025-02-04T06:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 240 | 240 | 5 | true |
### regime-switch
Measured max holding: **5 bars**; median fold max DD 0.1221, worst fold max DD 0.2036.

| Fold | Symbol | Val start | Val end | Bars | Trades | Win rate | Expectancy | PF | Payoff | Max DD | Calmar | OOS? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | BTCUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 70 | 0.3143 | -0.002534 | 0.4422 | 0.9648 | 0.2036 | -1.8779 | true |
| 1 | ETHUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 65 | 0.4308 | -0.001467 | 0.6641 | 0.8776 | 0.1271 | -1.8224 | true |
| 2 | BTCUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 57 | 0.4737 | -0.000463 | 0.8503 | 0.9448 | 0.0395 | -1.8347 | true |
| 2 | ETHUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 61 | 0.4754 | -0.001281 | 0.6986 | 0.7709 | 0.1172 | -1.7010 | true |
| 3 | BTCUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 60 | 0.3667 | -0.001441 | 0.5358 | 0.9254 | 0.1103 | -1.8921 | true |
| 3 | ETHUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 50 | 0.4400 | -0.001147 | 0.7668 | 0.9760 | 0.1539 | -0.9755 | true |
| 4 | BTCUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 59 | 0.3898 | -0.001672 | 0.4744 | 0.7425 | 0.1351 | -1.7399 | true |
| 4 | ETHUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 52 | 0.4231 | -0.000819 | 0.8428 | 1.1493 | 0.0818 | -1.4581 | true |
### asym-trend
Measured max holding: **219 bars**; median fold max DD 0.1820, worst fold max DD 0.2692.

| Fold | Symbol | Val start | Val end | Bars | Trades | Win rate | Expectancy | PF | Payoff | Max DD | Calmar | OOS? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | BTCUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 25 | 0.2800 | -0.006226 | 0.6301 | 1.6202 | 0.2380 | -1.5348 | true |
| 1 | ETHUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 25 | 0.3600 | 0.002322 | 1.1793 | 2.0966 | 0.1714 | 0.6991 | true |
| 2 | BTCUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 19 | 0.4737 | 0.009565 | 2.3477 | 2.6086 | 0.0937 | 6.1684 | true |
| 2 | ETHUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 24 | 0.4583 | 0.005645 | 1.4447 | 1.7073 | 0.1287 | 2.8597 | true |
| 3 | BTCUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 25 | 0.4000 | -0.001604 | 0.8760 | 1.3140 | 0.1925 | -0.6592 | true |
| 3 | ETHUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 32 | 0.3438 | -0.004368 | 0.7295 | 1.3926 | 0.2692 | -1.3055 | true |
| 4 | BTCUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 24 | 0.2917 | -0.002829 | 0.7061 | 1.7149 | 0.0945 | -1.8753 | true |
| 4 | ETHUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 28 | 0.2857 | -0.001170 | 0.9275 | 2.3187 | 0.2022 | -0.7504 | true |
### funding-fade
Measured max holding: **38 bars**; median fold max DD 0.0145, worst fold max DD 0.1126.

| Fold | Symbol | Val start | Val end | Bars | Trades | Win rate | Expectancy | PF | Payoff | Max DD | Calmar | OOS? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | BTCUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 4 | 0.5000 | -0.002023 | 0.7942 | 0.7942 | 0.0619 | -0.3884 | true |
| 1 | ETHUSDT | 2024-01-01T00:00:00+00:00 | 2024-05-16T18:00:00+00:00 | 3282 | 4 | 0.2500 | -0.027568 | 0.2004 | 0.6013 | 0.1126 | -2.3365 | true |
| 2 | BTCUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 2 | 0.5000 | 0.006414 | 11.5158 | 11.5158 | 0.0080 | 4.3039 | true |
| 2 | ETHUSDT | 2024-05-16T18:00:00+00:00 | 2024-09-30T12:00:00+00:00 | 3282 | 1 | 1.0000 | 0.017542 | inf | inf | 0.0008 | 55.9313 | true |
| 3 | BTCUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 5 | 0.6000 | -0.006019 | 0.5932 | 0.3954 | 0.0761 | -1.0927 | true |
| 3 | ETHUSDT | 2024-09-30T12:00:00+00:00 | 2025-02-14T06:00:00+00:00 | 3282 | 1 | 1.0000 | 0.011422 | inf | inf | 0.0210 | 1.4680 | true |
| 4 | BTCUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 0 | 0.0000 | 0.000000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | true |
| 4 | ETHUSDT | 2025-02-14T06:00:00+00:00 | 2025-07-01T00:00:00+00:00 | 3282 | 0 | 0.0000 | 0.000000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | true |

## Monte Carlo (bootstrap of OOS trade sequence, seed 12345)

**Requirement:** ≥95% of resamples profitable.

| Candidate | Resamples | Median final equity | p5 final equity | p95 final equity | Median max DD | p5 max DD | p95 max DD | % profitable |
|---|---|---|---|---|---|---|---|---|
| regime-switch | 1000 | 0.4975 | 0.3486 | 0.7029 | 0.5285 | 0.3533 | 0.6596 | 0.0% |
| asym-trend | 1000 | 0.8252 | 0.3847 | 1.9785 | 0.4650 | 0.2520 | 0.6837 | 34.7% |
| funding-fade | 1000 | 0.8974 | 0.7224 | 1.0790 | 0.1553 | 0.0624 | 0.2992 | 16.3% |

## Parameter stability (±20% per parameter, 2 points + base)

Primary scan: BTCUSDT train+validation combined (continuity with the prior JSON artifact; grid size 21/21/27).  Diagnostic scan: BTCUSDT validation-only (stricter diagnostic).  Grid size = `2 × parameters + 1`.

**Requirement:** ≥80% of grid points profitable (primary scan).

| Candidate | Params | Grid size | Profitable | Fraction | ≥80%? | OOS-only grid | OOS-only profitable | OOS-only fraction |
|---|---|---|---|---|---|---|---|---|
| regime-switch | 14 | 29 | 0 | 0.0% | false | 29 | 0 | 0.0% |
| asym-trend | 11 | 23 | 17 | 73.9% | false | 23 | 3 | 13.0% |
| funding-fade | 12 | 25 | 2 | 8.0% | false | 25 | 3 | 12.0% |

## Fee / slippage / impact stress
Cost model: fee 5.5 bps/side, slippage 2.0 bps/side, market impact 1.0 bps/side → one-way 8.5 bps, round-trip 17.0 bps. Stress: 2x fee + slippage + market impact.

### regime-switch

| Scenario | One-way bps | Final equity | Profitable |
|---|---|---|---|
| 1x | 8.5 | 0.7244 | false |
|   1x · BTCUSDT | 8.5 | 0.6794 | false |
|   1x · ETHUSDT | 8.5 | 0.7695 | false |
| 2x | 17.0 | 0.4819 | false |
|   2x · BTCUSDT | 17.0 | 0.4455 | false |
|   2x · ETHUSDT | 17.0 | 0.5184 | false |
### asym-trend

| Scenario | One-way bps | Final equity | Profitable |
|---|---|---|---|
| 1x | 8.5 | 0.9517 | false |
|   1x · BTCUSDT | 8.5 | 0.9507 | false |
|   1x · ETHUSDT | 8.5 | 0.9528 | false |
| 2x | 17.0 | 0.7974 | false |
|   2x · BTCUSDT | 17.0 | 0.8074 | false |
|   2x · ETHUSDT | 17.0 | 0.7874 | false |
### funding-fade

| Scenario | One-way bps | Final equity | Profitable |
|---|---|---|---|
| 1x | 8.5 | 0.9448 | false |
|   1x · BTCUSDT | 8.5 | 0.9715 | false |
|   1x · ETHUSDT | 8.5 | 0.9180 | false |
| 2x | 17.0 | 0.9311 | false |
|   2x · BTCUSDT | 17.0 | 0.9535 | false |
|   2x · ETHUSDT | 17.0 | 0.9087 | false |

## Monthly slices
Real calendar-month buckets (UTC) by trade realisation time. **Requirement:** positive expectancy in ≥70% of months.

### regime-switch

Positive months: **6 / 18 = 33.3%**.

| Month | Trades | Win rate | Expectancy | Net return | Positive? |
|---|---|---|---|---|---|
| 2024-01 | 33 | 0.3636 | -0.001041 | -0.034349 | false |
| 2024-02 | 37 | 0.3514 | -0.002715 | -0.100466 | false |
| 2024-03 | 33 | 0.3636 | -0.001270 | -0.041894 | false |
| 2024-04 | 23 | 0.3913 | -0.005232 | -0.120341 | false |
| 2024-05 | 17 | 0.4118 | 0.001188 | 0.020198 | true |
| 2024-06 | 24 | 0.4167 | -0.000617 | -0.014815 | false |
| 2024-07 | 31 | 0.4194 | -0.001713 | -0.053093 | false |
| 2024-08 | 32 | 0.5312 | 0.000164 | 0.005244 | true |
| 2024-09 | 23 | 0.5652 | -0.001640 | -0.037709 | false |
| 2024-10 | 33 | 0.3030 | -0.002108 | -0.069565 | false |
| 2024-11 | 32 | 0.3438 | -0.003811 | -0.121954 | false |
| 2024-12 | 15 | 0.5333 | 0.000232 | 0.003483 | true |
| 2025-01 | 21 | 0.4762 | 0.001111 | 0.023339 | true |
| 2025-02 | 18 | 0.5556 | 0.000790 | 0.014213 | true |
| 2025-03 | 32 | 0.4062 | -0.002069 | -0.066203 | false |
| 2025-04 | 26 | 0.3462 | -0.002483 | -0.064555 | false |
| 2025-05 | 28 | 0.3929 | -0.000932 | -0.026087 | false |
| 2025-06 | 16 | 0.4375 | 0.001394 | 0.022299 | true |
### asym-trend

Positive months: **7 / 18 = 38.9%**.

| Month | Trades | Win rate | Expectancy | Net return | Positive? |
|---|---|---|---|---|---|
| 2024-01 | 12 | 0.3333 | -0.005724 | -0.068685 | false |
| 2024-02 | 9 | 0.5556 | 0.030364 | 0.273275 | true |
| 2024-03 | 10 | 0.4000 | -0.000037 | -0.000372 | false |
| 2024-04 | 11 | 0.1818 | -0.013546 | -0.149010 | false |
| 2024-05 | 11 | 0.0909 | -0.020105 | -0.221160 | false |
| 2024-06 | 8 | 0.3750 | -0.001657 | -0.013255 | false |
| 2024-07 | 11 | 0.4545 | 0.012446 | 0.136911 | true |
| 2024-08 | 11 | 0.7273 | 0.026405 | 0.290451 | true |
| 2024-09 | 10 | 0.4000 | -0.002852 | -0.028520 | false |
| 2024-10 | 13 | 0.5385 | -0.000958 | -0.012451 | false |
| 2024-11 | 14 | 0.4286 | 0.005007 | 0.070095 | true |
| 2024-12 | 13 | 0.1538 | -0.018973 | -0.246651 | false |
| 2025-01 | 13 | 0.3077 | -0.008265 | -0.107449 | false |
| 2025-02 | 12 | 0.1667 | -0.004589 | -0.055065 | false |
| 2025-03 | 10 | 0.5000 | 0.010584 | 0.105843 | true |
| 2025-04 | 10 | 0.4000 | 0.000451 | 0.004507 | true |
| 2025-05 | 13 | 0.1538 | 0.000968 | 0.012579 | true |
| 2025-06 | 11 | 0.3636 | -0.004723 | -0.051955 | false |
### funding-fade

Positive months: **3 / 6 = 50.0%**.

| Month | Trades | Win rate | Expectancy | Net return | Positive? |
|---|---|---|---|---|---|
| 2024-02 | 1 | 1.0000 | 0.010811 | 0.010811 | true |
| 2024-03 | 4 | 0.0000 | -0.027573 | -0.110292 | false |
| 2024-04 | 3 | 0.6667 | -0.006294 | -0.018882 | false |
| 2024-06 | 3 | 0.6667 | 0.010123 | 0.030370 | true |
| 2024-11 | 2 | 0.5000 | -0.021531 | -0.043063 | false |
| 2024-12 | 4 | 0.7500 | 0.006098 | 0.024390 | true |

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

### regime-switch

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
| funding omission on perps | BTCUSDT on−off equity | -0.00074006 |
| funding omission on perps | ETHUSDT on−off equity | -0.00057956 |
| single-pair concentration | BTCUSDT trade share | 51.9% |
| single-pair concentration | ETHUSDT trade share | 48.1% |
### asym-trend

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
| funding omission on perps | BTCUSDT on−off equity | -0.01458330 |
| funding omission on perps | ETHUSDT on−off equity | -0.01381877 |
| single-pair concentration | BTCUSDT trade share | 46.0% |
| single-pair concentration | ETHUSDT trade share | 54.0% |
### funding-fade

| Shortcut | Result | Tested how |
|---|---|---|
| lookahead | clean | truncated all bars after the cutoff and compared every signal up to the cutoff (bar 21203); repeated on a wrapped copy that uses the next bar's clean target |
| survivorship bias | clean | evaluated the complete fixed stored universe for the slice (BTCUSDT, ETHUSDT); coverage is recorded below. No delisted-pair history exists in this dataset, so a true delisting test is outside the data's scope. |
| funding omission on perps | clean | ran identical signals on the full train+validation series with charge_funding=True vs False; a non-zero equity difference is evidence that historical funding is actually charged |
| single-pair concentration | clean | reported real per-symbol OOS trade and gross-PnL shares; flag if any pair has <20% of trades, zero trades, or >80% of gross PnL |

| Shortcut | Evidence | Value |
|---|---|---|
| lookahead | injection caught | true |
| lookahead | clean past invariant | true |
| survivorship bias | BTCUSDT bars | 35784 |
| survivorship bias | ETHUSDT bars | 35784 |
| funding omission on perps | BTCUSDT on−off equity | 0.01178930 |
| funding omission on perps | ETHUSDT on−off equity | 0.00834789 |
| single-pair concentration | BTCUSDT trade share | 64.7% |
| single-pair concentration | ETHUSDT trade share | 35.3% |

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
| regime-switch | FAIL — failed on expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly | expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| asym-trend | FAIL — failed on expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly | expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
| funding-fade | FAIL — failed on trades>=200, expectancy>0, profit_factor>=1.3, payoff>=0.8, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly | trades>=200, expectancy>0, profit_factor>=1.3, payoff>=0.8, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly |
### regime-switch — criteria detail

| Criterion | Value | Threshold | Pass |
|---|---|---|---|
| trades>=200 | 474 | 200 | true |
| regimes>=2 | true | trending and range-bound each >=10% of OOS bars | true |
| expectancy>0 | -0.001397 | 0 | false |
| profit_factor>=1.3 | 0.6566 | 1.3 | false |
| payoff>=0.8 | 0.9394 | 0.8 | true |
| maxDD<=20% | 30.77 | 20 | false |
| calmar>=0.5 | -0.6636 | 0.5 | false |
| MC>=95% profitable | 0 | 95 | false |
| stability>=80% profitable | 0 | 80 | false |
| 2x fee/slippage profitable | false | true | false |
| >=70% positive monthly | 33.33 | 70 | false |
### asym-trend — criteria detail

| Criterion | Value | Threshold | Pass |
|---|---|---|---|
| trades>=200 | 202 | 200 | true |
| regimes>=2 | true | trending and range-bound each >=10% of OOS bars | true |
| expectancy>0 | -0.0003015 | 0 | false |
| profit_factor>=1.3 | 0.9775 | 1.3 | false |
| payoff>=0.8 | 1.765 | 0.8 | true |
| maxDD<=20% | 24.64 | 20 | false |
| calmar>=0.5 | -0.2449 | 0.5 | false |
| MC>=95% profitable | 34.7 | 95 | false |
| stability>=80% profitable | 73.91 | 80 | false |
| 2x fee/slippage profitable | false | true | false |
| >=70% positive monthly | 38.89 | 70 | false |
### funding-fade — criteria detail

| Criterion | Value | Threshold | Pass |
|---|---|---|---|
| trades>=200 | 17 | 200 | false |
| regimes>=2 | true | trending and range-bound each >=10% of OOS bars | true |
| expectancy>0 | -0.006275 | 0 | false |
| profit_factor>=1.3 | 0.5774 | 1.3 | false |
| payoff>=0.8 | 0.5133 | 0.8 | false |
| maxDD<=20% | 8.504 | 20 | true |
| calmar>=0.5 | -0.4378 | 0.5 | false |
| MC>=95% profitable | 16.3 | 95 | false |
| stability>=80% profitable | 8 | 80 | false |
| 2x fee/slippage profitable | false | true | false |
| >=70% positive monthly | 50 | 70 | false |

## Phase 4b gate margins

For each failing criterion the table gives the measured value, the threshold, and the exact distance still required. Percent rows are in percentage points (pp); expectancy is also shown in basis points per trade. Relative miss = shortfall / threshold.

### regime-switch

**Criteria passed:** 3/11. **Verdict:** FAIL — failed on expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly.

| Failed criterion | Measured | Threshold | Shortfall | Relative miss |
|---|---|---|---|---|
| expectancy>0 | -0.001397 | 0.000000 | 0.001397 (13.97 bps/trade) | n/a |
| profit_factor>=1.3 | 0.6566 | 1.3000 | 0.6434 | 49.5% |
| maxDD<=20% | 30.77% | 20.0% | 10.77 pp | 53.8% |
| calmar>=0.5 | -0.6636 | 0.5000 | 1.1636 | 232.7% |
| MC>=95% profitable | 0.00% | 95.0% | 95.00 pp | 100.0% |
| stability>=80% profitable | 0.00% | 80.0% | 80.00 pp | 100.0% |
| 2x fee/slippage profitable | false | true | required true | — |
| >=70% positive monthly | 33.33% | 70.0% | 36.67 pp | 52.4% |

**Narrowest relative miss:** `profit_factor>=1.3` — 49.5% of its threshold.

### asym-trend

**Criteria passed:** 3/11. **Verdict:** FAIL — failed on expectancy>0, profit_factor>=1.3, maxDD<=20%, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly.

| Failed criterion | Measured | Threshold | Shortfall | Relative miss |
|---|---|---|---|---|
| expectancy>0 | -0.000302 | 0.000000 | 0.000302 (3.02 bps/trade) | n/a |
| profit_factor>=1.3 | 0.9775 | 1.3000 | 0.3225 | 24.8% |
| maxDD<=20% | 24.64% | 20.0% | 4.64 pp | 23.2% |
| calmar>=0.5 | -0.2449 | 0.5000 | 0.7449 | 149.0% |
| MC>=95% profitable | 34.70% | 95.0% | 60.30 pp | 63.5% |
| stability>=80% profitable | 73.91% | 80.0% | 6.09 pp | 7.6% |
| 2x fee/slippage profitable | false | true | required true | — |
| >=70% positive monthly | 38.89% | 70.0% | 31.11 pp | 44.4% |

**Narrowest relative miss:** `stability>=80% profitable` — 7.6% of its threshold.

### funding-fade

**Criteria passed:** 2/11. **Verdict:** FAIL — failed on trades>=200, expectancy>0, profit_factor>=1.3, payoff>=0.8, calmar>=0.5, MC>=95% profitable, stability>=80% profitable, 2x fee/slippage profitable, >=70% positive monthly.

| Failed criterion | Measured | Threshold | Shortfall | Relative miss |
|---|---|---|---|---|
| trades>=200 | 17 | 200 | 183.0000 | 91.5% |
| expectancy>0 | -0.006275 | 0.000000 | 0.006275 (62.75 bps/trade) | n/a |
| profit_factor>=1.3 | 0.5774 | 1.3000 | 0.7226 | 55.6% |
| payoff>=0.8 | 0.5133 | 0.8000 | 0.2867 | 35.8% |
| calmar>=0.5 | -0.4378 | 0.5000 | 0.9378 | 187.6% |
| MC>=95% profitable | 16.30% | 95.0% | 78.70 pp | 82.8% |
| stability>=80% profitable | 8.00% | 80.0% | 72.00 pp | 90.0% |
| 2x fee/slippage profitable | false | true | required true | — |
| >=70% positive monthly | 50.00% | 70.0% | 20.00 pp | 28.6% |

**Narrowest relative miss:** `>=70% positive monthly` — 28.6% of its threshold.

## Reproduction

```bash
python3 -m src.backtest.cli --registry v2 --out-prefix phase4b --report-name analysis/phase4b-v2-evaluation.md
```

Artifacts written by the command:
- `analysis/phase4b_results.json` (schema 2)
- `analysis/phase4b_audit.json`
- `analysis/phase4b-v2-evaluation.md` (this file, rendered from the JSON)

Data: `data/history` (Bybit v5 linear USDT perps, 1h). Splits: train, validation only; the sealed test slice is refused by `src.strategy.splits.load_slice`.

## Scope and constraints (Phase 4b)

- Evaluated only the candidates in the requested registry; their registered `defaults` were **not** re-tuned.
- `src/strategy/**` (including `src/strategy/candidates/v2/**`) was read-only for this run.
- The compound gate, cost model, folds, Monte Carlo, stability scan, 2x stress, monthly bucketing, regime test and disqualification audit are identical to Phase 4.
- The sealed test slice was not read.
- Phase 4's own rework history is recorded in `analysis/phase4-backtest-robustness.md`.
