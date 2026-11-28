# Case study 01 — a directional program that found no edge

**Status: closed at GATE-3 FAIL.** This is a negative result. The measurement is published so a
future audit can see what was tested, what it cost, and where the stop was honoured. It is not a
strategy write-up and not an invitation to trade anything described here.

The directional program tested **six candidates** on 1h Bybit USDT perpetuals. **Zero passed
GATE-3.** The best measured candidate, `asym-trend`, finished with a net edge of **+0.89 bps/trade
on BTC and +5.56 bps/trade on ETH** against a **17.0 bps round trip** — a net profit factor of
**1.008 / 1.038, i.e. ≈ 1.0**, statistically indistinguishable from breakeven. **No edge was found.**

## What was measured

The six candidates came from two cohorts: `trend-breakout`, `mean-reversion` and `vol-breakout`
(cohort 1), then the registered v2 candidates `regime-switch`, `asym-trend` and `funding-fade`.
The v2 set was run through the identical compound gate without re-tuning its registered defaults.
Out-of-sample evaluation used the validation slice `2024-01-01 .. 2025-07-01`; four purged folds
with a 240-bar embargo; symbols BTCUSDT and ETHUSDT. The train slice is descriptive only and not
gate-eligible. The sealed test slice `2025-07-01 .. 2026-10-01` was **never read** — the guard
passed and `read: false` is recorded in the artifact.

## The cost hurdle came first

The accepted cost model is **fee 5.5 bps/side + slippage 2.0 bps/side + market impact 1.0
bps/side = 8.5 bps one way, 17.0 bps round trip**, with actual historical funding charged at each
settlement. The stress scenario doubles fee, slippage and impact. Costs are a design constraint,
not a post-hoc adjustment: a candidate must clear the hurdle *before* robustness is interesting.

## Gross edge versus the cost hurdle

Measured with costs switched off and then with the 17.0 bps taker round trip:

| Candidate | Symbol | Gross bps/trade | Net bps/trade | Net PF |
|---|---|---|---|---|
| asym-trend | BTC | +15.91 | **+0.89** | 1.008 |
| asym-trend | ETH | +20.59 | **+5.56** | 1.038 |
| regime-switch | BTC | +1.73 | −13.27 | 0.611 |
| trend-breakout | BTC | +0.51 | −14.48 | 0.879 |

Only `asym-trend` had a gross edge larger than costs, and its net edge is ≈ breakeven and flips
sign between symbols. Five of six candidates were **cost-doomed, not overfit**: their gross edge
was below the round-trip hurdle, so robustness testing was mostly measuring noise. The full
gross/net table for all six candidates is preserved in [`analysis/STATUS.md`](../../analysis/STATUS.md)
and [`analysis/premise-reassessment.md`](../../analysis/premise-reassessment.md).

## Why the best candidate was not a pass

The positive arithmetic mean was not a stable edge. Decomposing `asym-trend` by side shows the
signs **flip between symbols**: on BTC the longs carry it and the shorts bleed; on ETH the shorts
carry it and the longs bleed. Despite positive arithmetic expectancy, it **compounds negatively**
(−3.09% BTC / −2.56% ETH): on ETH the arithmetic edge (+5.56 bps) is smaller than variance drag
(7.88 bps). A real edge does not change sign when the instrument is swapped.

On the full v2 gate, `asym-trend` passed **3 of 11** criteria. It failed expectancy > 0,
profit factor ≥ 1.3, max DD ≤ 20%, Calmar ≥ 0.5, Monte Carlo ≥ 95% profitable, parameter
stability ≥ 80% profitable, 2× fee/slippage profitability and ≥ 70% positive months. Its
narrowest relative miss was stability (73.9% vs 80%, a 7.6% relative miss); profit factor still
missed by 24.8%. `regime-switch` also passed 3 of 11 and `funding-fade` 2 of 11; the v2 verdict
is **all three FAIL**.

## The 59.3% win rate that still lost

Win rate is not an edge. `mean-reversion` reached a **59.3% out-of-sample win rate** (63.9% on its
own earlier split) and **still lost money**: PF 0.78, payoff 0.53, expectancy −0.234%/trade. Its
winners were simply too small. This is why the ≥ 65% win-rate objective is scored inside the
compound gate and never as a standalone target — the same "high hit rate, negative result" was
measured twice.

## Gate outcome and stop

GATE-3 (`gate_7e33a3a2a41a`) resolved **`fail-no-candidate-passes`**; Phase 5 stayed blocked.
The premise reassessment found the gap to the PF 1.3 bar was **8–37×**, not a tweak: PF 1.3
implies roughly **25–50 bps net expectancy per trade**, and the best candidate showed **+0.9 to
+5.6 bps**. The recommendation was not to relax the gate and not to start another
indicator-combination round. Trading R&D is now stopped by owner decision; the repository is
retained as a research base, and there is no deployable strategy here.

## Provenance

Every table and figure above is drawn from the cited record; no number was recomputed for this
page. The full machine-readable result is [`analysis/phase4b_results.json`](../../analysis/phase4b_results.json)
(schema 2), rendered into [`analysis/phase4b-v2-evaluation.md`](../../analysis/phase4b-v2-evaluation.md).
Reproduction command recorded there:

```bash
python3 -m src.backtest.cli --registry v2 --out-prefix phase4b --report-name analysis/phase4b-v2-evaluation.md
```

Related reading: [`index.md`](index.md), [`02-carry-negative-result.md`](02-carry-negative-result.md),
[`../../README.md`](../../README.md),
[`../../analysis/STATUS.md`](../../analysis/STATUS.md).
