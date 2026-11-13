# GATE-3′ — carry feasibility result

**Generated:** 2026-11-13T07:25:52.736327Z  
**Run:** `run_a144a57d51a4` · **Pre-registration:** `analysis/gate3prime-preregistration.md`  
**Sealed slice read:** **no**  
**Verdict:** `FAIL` — no policy passes  
**Action:** `stop_before_engine`

Rendered from `analysis/gate3prime-feasibility.json` by `python3 -m scripts.gate3prime_report`. No number below is hand-typed.

## 1. What was measured

| Symbol | Bars | First close | Last close | Funding settlements | Mean basis (bps) | Basis SD (bps) | 3σ events |
|---|---|---|---|---|---|---|---|
| BTCUSDT | 13128 | 2024-01-01T01:00:00Z | 2025-07-01T00:00:00Z | 1642 | -1.61 | 4.99 | 186 |
| ETHUSDT | 13128 | 2024-01-01T01:00:00Z | 2025-07-01T00:00:00Z | 1642 | -1.60 | 5.33 | 187 |

Evaluation window `2024-01-01T00:00Z .. 2025-07-01T00:00Z` (validation). The sealed test slice `2025-07-01 .. 2026-10-01` was never read: every series ends at the validation close.

### Implementation choices fixed before the run

- Position: long `N` spot, short `N` perp; committed capital `1.33 N` (margin `0.33 N`).
- Isolated perp margin at 3× leverage, maintenance margin 0.5% → liquidation buffer `1/3 − 0.5% = 32.83%` of the perp entry price.
- Costs: 43 / 60 / 80 bps round trip on notional, split evenly between entry and exit.
- Entry: trailing 7-day realised funding annualised > `max(25%, full round trip amortised over the minimum hold)`.
- Exit: after the minimum hold, trailing 7-day annualised funding < the **marginal** exit cost amortised over 7 days (`round_trip/2 × 365/7`), or any hard exit (ADR-002): 3 consecutive negative settlements, 3σ basis widening, liquidation distance < 15%, or a 3% hedged-equity drawdown halt.
- 3σ widening uses the Phase-D1 detector (`|basis[i] − mean_prior| > 3σ_prior`, window 168).

## 2. Policy results at 43 bps (pooled 50/50 BTC+ETH)

| Policy | Net total | Net APY | Round trips | Mean hold (d) | Trips net-positive | Max DD | Worst 30d DD | Worst 90d | Months positive |
|---|---|---|---|---|---|---|---|---|---|
| A | 17.03% | 11.06% | 2 | 547.0 | 100.0% | -0.30% | -0.30% | 0.80% | 100.0% |
| B | -1.02% | -0.68% | 32 | 4.5 | 34.4% | -1.58% | -1.39% | -1.30% | 11.1% |
| C | -0.95% | -0.64% | 32 | 4.6 | 34.4% | -1.54% | -1.39% | -1.29% | 11.1% |
| D | -10.08% | -6.84% | 72 | 7.6 | 11.1% | -12.35% | -3.15% | -5.65% | 33.3% |

### Cost sensitivity (net APY on committed capital; round trips in brackets)

| Policy | 43 bps | 60 bps | 80 bps |
|---|---|---|---|
| A | 11.06% [2] | 11.03% [2] | 10.99% [2] |
| B | -0.68% [32] | -35.19% [221] | -1.14% [11] |
| C | -0.64% [32] | -41.72% [262] | insolvent [545] |
| D | -6.84% [72] | -13.29% [72] | -21.21% [72] |

The B/C trip counts are not stable across the cost tiers (32 → 221 → 11 for B, 32 → 262 → 545 for C). The policy has no re-entry cooldown after a 3σ stop, so it can exit and re-enter on adjacent bars, and the entry threshold shifts with cost. Policy C is insolvent at 80 bps. This instability is itself a failure, independent of the 8% APY floor.

### Decomposition at 43 bps (pooled USD, notional 1,000,000 per symbol)

| Policy | Carry | Basis PnL | Fees | Total | Sum check |
|---|---|---|---|---|---|
| A | 452,717 | 5,335 | 8,600 | 449,452 | 449,452 |
| B | 109,167 | 1,272 | 137,600 | -27,160 | -27,160 |
| C | 109,943 | 2,366 | 137,600 | -25,292 | -25,292 |
| D | 171,088 | 3,131 | 309,600 | -135,380 | -135,380 |

## 3. All twelve criteria

| Criterion | A | B | C | D |
|---|---|---|---|---|
| Net APY on committed capital, 43 bps ≥ 8.0% | ✅ 11.06% | ❌ -0.68% | ❌ -0.64% | ❌ -6.84% |
| Net total return at 60 bps > 0 | ✅ 16.97% | ❌ -47.80% | ❌ -55.48% | ❌ -19.24% |
| Completed round trips net-positive ≥ 70% | ✅ 100.00% | ❌ 34.38% | ❌ 34.38% | ❌ 11.11% |
| Max drawdown of hedged equity ≤ 5.0% | ✅ -0.30% | ✅ -1.58% | ✅ -1.54% | ❌ -12.35% |
| Worst rolling 30-day drawdown ≤ 3.0% | ✅ -0.30% | ✅ -1.39% | ✅ -1.39% | ❌ -3.15% |
| Calendar months net-positive ≥ 80% | ✅ 100.00% | ❌ 11.11% | ❌ 11.11% | ❌ 33.33% |
| No negative rolling 90-day window | ✅ 0.80% | ❌ -1.30% | ❌ -1.29% | ❌ -5.65% |
| Liquidation-distance breaches < 15% = 0 | ❌ 2 | ✅ 0 | ✅ 0 | ❌ 6 |
| Worst liquidation distance ≥ 20% | ❌ -49.58% | ❌ 16.04% | ❌ 16.04% | ❌ -18.46% |
| Funding sign-flip stress net ≥ 0 | ✅ 14.33% | ❌ -1.02% | ❌ -0.95% | ❌ -9.50% |
| Funding −50% haircut net > 0 | ✅ 8.05% | ❌ -0.32% | ❌ -0.31% | ❌ -19.41% |
| Bootstrap 5th-percentile total return > 0 | ✅ 30.72% | ❌ -4.29% | ❌ -4.17% | ❌ -15.56% |

Scores: **A** 10/12, **B** 3/12, **C** 3/12, **D** 0/12.

## 4. What the result says

**Policy D is the validity check, and it passes that check.** As-written rotation loses -6.84% per year with 11.1% of round trips positive. The harness reproduces the measured cost-dominated churn; it is not silently manufacturing profit.

**Policy A (static carry) is economically strong but fails the margin model.** It earns 11.06% net APY with a -0.30% max drawdown, every month positive and no negative 90-day window. It fails exactly two criteria — 8 and 9 — because the isolated 3× short perp is liquidated by the 2024–2025 rally (worst isolated liquidation distance -49.58%). Measured on portfolio margin instead, the worst distance is 59.10% with 0 breaches.

**Policies B and C fail on economics, not just on the basis stop.** Even with the 3σ exit disabled (diagnostic below), they reach only 1.97% / 2.22% APY — far below the 8% floor — because only about 9% of hours have trailing 7-day funding above the 25% entry threshold, and the cost-adjusted decay exit turns the strategy into a series of one-week trades that barely cover the 43 bps round trip.

### Diagnostics — explicitly NOT part of the gate

These do not change the verdict. They exist so a possible v2 pre-registration can be written with the binding constraint identified.

| Variant | Policy | Mean net APY | Trips net-positive | Mean hold |
|---|---|---|---|---|
| 3σ basis exit disabled | B | 1.97% | 90.0% | 16.8 d |
| 3σ basis exit disabled | C | 2.22% | 100.0% | 20.2 d |

So the basis stop is a second, independent problem: the Phase-D1 level detector fires on 186 BTC / 187 ETH hours in validation (≈1.4% of hours) — roughly three times the 0.41% rate quoted in the fit assessment. A detector that fires every ~3 days is incompatible with a 7-day minimum hold and functioned as a churn engine.

### Statistical caveat on Policy A

Policy A has exactly **one round trip per symbol** (mean hold 547 days). Criteria 3 (round-trip positivity) and 12 (bootstrap) are therefore weakly identified for it: 100% of two trips and a bootstrap that resamples two observations are not the same evidence as the 32-trip B/C results. A's strength is the carry decomposition and the daily equity path, not the round-trip count.

## 5. Decision under the pre-registration

**No policy passes. Stop.** Per §8 of the pre-registration: do not build the async client, ledger, execution or risk layers. Keep the sealed slice sealed. The directive is recorded as a research note, not a build order.

This is the pre-registered answer and it is reported as such. Any change to the margin model, the basis detector or the policy set requires a **new, dated pre-registration** that states what was already observed (pre-registration §10).

## 6. What could not be measured

- Portfolio-margin/UTA liquidation is reported as a diagnostic only; it was not pre-registered and cannot rescue a policy.
- Spot fee tier is an assumption (10.0 bps/side) pending account verification; it is parameterised through the 43/60/80 bps tiers.
- Cross-venue carry is out of scope (Bybit single venue).
- Funding sign-flip stress uses the historical worst single settlement repeated for 30 days at the worst 30-day window; it is a stress, not a forecast.

## 7. Reproducibility

```
python3 -m research.carry_feasibility      # writes analysis/gate3prime-feasibility.json
python3 -m scripts.gate3prime_report       # renders this file from the JSON
```

Data: `data/spot` (spot, sha `0ad9da77c4654b42…`) and `data/history` (linear perp, sha `cddf42af1561a555…`). Nothing was committed.

