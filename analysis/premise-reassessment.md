# Premise reassessment — is GATE-3 achievable on 1h crypto perps?

**Date:** 2026-10-30
**Trigger:** owner asked to pause and reassess the premise after GATE-3 returned
`fail-no-candidate-passes` (6 candidates, 0 pass).
**Status:** decision document. No new strategies were built. All numbers below are measured
from `data/history` on the validation slice (`2024-01-01 .. 2025-07-01`) using the accepted
harness.

---

## 1. The short answer

The 1h-perpetual premise is **not obviously wrong, but the gate as written demands a net edge
roughly 8–37× larger than the best candidate has shown**, and the one candidate with a positive
gross edge does not have a *stable* edge — its long and short sides flip sign between symbols.
The honest reading is that we have not found alpha yet, not that we were one tweak away.

Two numbers carry the argument:

1. **PF 1.3 implies ≈25–50 bps net expectancy per trade**, not "a bit better than breakeven".
2. The best candidate achieves **+0.9 to +5.6 bps**.

## 2. Why PF 1.3 is a much bigger bar than it looks

Profit factor is a ratio of gross sums, so the implied *net* expectancy depends on how large the
gross loss per trade is:

```
PF = gross_profit / gross_loss
net_mean_per_trade = gross_loss_per_trade × (PF − 1)
```

With per-trade gross losses of 110–230 bps (measured), **PF 1.3 requires 0.3 × 110–230 ≈ 33–69 bps
of net expectancy per trade.** That is the real hurdle, and it sits on top of the 17 bps cost.

Measured gap to PF 1.3, holding each candidate's win rate and average loss fixed:

| Candidate | Symbol | Win rate | Avg win | Avg loss | PF now | Net now | Net needed for PF 1.3 | Gap |
|---|---|---|---|---|---|---|---|---|
| **asym-trend** | **BTC** | 36.5% | 303.9 bps | 172.9 bps | 1.008 | **+0.89 bps** | **+33.0 bps** | **37×** |
| **asym-trend** | **ETH** | 35.7% | 424.2 bps | 227.0 bps | 1.038 | **+5.56 bps** | **+43.8 bps** | **7.9×** |
| mean-reversion | ETH | 61.8% | 160.1 bps | 272.3 bps | 0.950 | −5.19 bps | +31.2 bps | fails |
| trend-breakout | BTC | 34.7% | 304.1 bps | 183.4 bps | 0.879 | −14.48 bps | +36.0 bps | fails |
| regime-switch | BTC | 41.9% | 49.7 bps | 58.7 bps | 0.611 | −13.27 bps | +10.2 bps | fails |

`regime-switch` is worth noting: its small average win/loss (50–59 bps) is why its required net
expectancy is only +10 bps — a high-frequency, small-bar strategy has a structurally lower
PF-1.3 bar. It fails anyway (PF 0.61), but this is the more promising *shape* for future work,
not the high-payoff/low-win-rate shape.

## 3. `asym-trend`'s edge is not stable — it is direction-specific luck

This is the finding that settles the "are we close?" question. Decomposing its validation PnL by
side:

| Symbol | Longs | Shorts | Strategy compounded | Buy-and-hold |
|---|---|---|---|---|
| BTCUSDT | 55 trades, **+29.7 bps** avg, **+16.3%** total | 41 trades, **−37.8 bps** avg, **−15.5%** total | **−3.09%** | +151.85% |
| ETHUSDT | 65 trades, **−9.9 bps** avg, **−6.5%** total | 47 trades, **+27.0 bps** avg, **+12.7%** total | **−2.56%** | +8.11% |

The signs **flip between symbols and between sides**. On BTC the longs carry it and the shorts
bleed; on ETH the shorts carry it and the longs bleed. A real edge does not change sign when you
swap the instrument. Aggregating the two halves hides this and manufactures a positive average.

Additional check: despite a **positive arithmetic expectancy** (+0.89 / +5.56 bps), the strategy
**compounds negatively** (−3.09% / −2.56%). Variance drag explains it:

| Symbol | Mean | σ per trade | Geometric mean | Drag (σ²/2) |
|---|---|---|---|---|
| BTC | +0.89 bps | 294.0 bps | −3.27 bps | 4.16 bps |
| ETH | +5.56 bps | 408.1 bps | −2.32 bps | 7.88 bps |

ETH's arithmetic edge (5.56) is **smaller than its variance drag (7.88)**, so it loses money even
though the mean is positive. Any future design must be judged on geometric growth, not only
arithmetic expectancy — and the gate's `expectancy > 0` term currently uses the arithmetic one.

## 4. The population of candidates was mostly cost-doomed, not overfit

Gross edge vs the 17.0 bps round-trip hurdle:

| Candidate | Gross bps/trade | Verdict on gross edge alone |
|---|---|---|
| trend-breakout | +0.5 / −24.6 | below hurdle |
| mean-reversion | −11.4 / +9.8 | below hurdle |
| vol-breakout | −19.0 / −8.7 | below hurdle |
| regime-switch | +1.7 / +6.5 | below hurdle |
| **asym-trend** | **+15.9 / +20.6** | clears hurdle |
| funding-fade | −6.1 / −118.7 | below hurdle |

Five of six never had an edge large enough to pay the fees. Robustness testing them was mostly
measuring noise — which is why the MC/stability/monthly numbers were so uniformly terrible.

## 5. Things we now know that we did not know before

1. **Costs are a design constraint, not a post-hoc adjustment.** 17 bps round trip against
   300–400 bps per-trade volatility is survivable; the problem is gross edge, which is tiny or
   absent.
2. **High-payoff/low-win-rate designs are mathematically expensive.** They need a large
   arithmetic mean just to overcome σ²/2, and PF 1.3 then requires +33–44 bps net.
3. **High-win-rate designs need payoff they do not have.** `mean-reversion` at 59.3% win rate
   needs payoff ≥0.89 for PF 1.3 but delivers 0.53 — its winners are simply too small.
4. **The validation slice is now contaminated.** Six candidates have been evaluated against it
   and designs were informed by its results. It is no longer a clean hold-out. The sealed test
   slice is the only honest out-of-sample check remaining, and using it now would burn it.
5. **The gate is a conjunction of 11 criteria.** For a marginal strategy the probability of
   passing all of them is near zero by design. Zero passes out of six is *not* surprising, and
   is not by itself evidence that the gate is too strict.

## 6. Regime context of the validation window

| Symbol | Months | Buy-and-hold positive | Median month | Worst | Best |
|---|---|---|---|---|---|
| BTCUSDT | 18 | 12/18 (67%) | +5.07% | −17.7% | +44.1% |
| ETHUSDT | 18 | 6/18 (33%) | −1.98% | −32.6% | +46.8% |

The window is a genuine mix — BTC trending, ETH choppy — so it is a fair test bed. But it is
also a period where a long-biased BTC strategy was heavily rewarded, which is exactly the
condition under which beta masquerades as alpha. `asym-trend` was only in the market 29% (BTC) /
23% (ETH) of the time and still failed to beat cash.

## 7. Options, with the honest trade-offs

### A. Change the trade shape, not the indicator set
The `regime-switch` shape shows the leverage: small average win/loss (50–60 bps) lowers the
PF-1.3 bar to ~+10 bps net. A higher-frequency, smaller-bar design needs a much smaller edge to
pass. **This is the most defensible technical direction** — but it raises cost sensitivity,
because 17 bps is a larger fraction of a 50 bps trade than of a 300 bps trade.

### B. Legitimately reduce costs with maker execution
Worth ~12 bps/trade (5.5 → 2.0 bps fee/side plus slippage). Required before use: a real fill
model (queue position, adverse selection, unfilled orders), because §D prohibits claiming a win
rate from unfilled exits. Even fully credited, it moves `asym-trend` to PF ~1.12 — real progress,
still short.

### C. Extend the holding horizon
Fewer, larger trades at 4h/1d may raise μ/σ. Untested, and it would require rebuilding the data
profile and the split (the 1h dataset stays valid as a source).

### D. Relax the gate
**Do not do this.** The gate exists because a 65% win rate alone is achievable and unprofitable —
we measured that twice (63.9% in Phase 3, 59.3% in Phase 4, both losing). Loosening it now would
discard the only protection the project has against that failure mode.

### E. Stop
If the goal is a deployable edge rather than a research exercise, the evidence so far does not
support continuing to spend compute on 1h indicator combinations. Six structurally different
candidates, a correctly built harness, and zero alpha is a real result.

## 8. Recommendation

**Do not start another indicator-combination round.** The measurements say the binding constraint
is the absence of gross alpha, and the two most promising structural levers are the *shape* of
the trade (option A) and the *cost of execution* (option B). Both are cheaper to test than a
seventh candidate family:

1. First, establish whether the `regime-switch` shape (small per-trade win/loss) can be given a
   real gross edge at all. Its PF-1.3 bar is only +10 bps net, which is reachable in principle.
2. In parallel, build the limit-fill model so maker economics are available honestly.
3. Keep GATE-3 as written. Keep the test slice sealed. Report geometric return next to
   arithmetic expectancy from now on.

If those two do not produce a candidate that clears PF 1.3 on the **validation** slice without
touching the test slice, then option E is the honest conclusion and the project should stop
before paper trading.
