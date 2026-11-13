# ADR-002 — Delta-neutral funding capture: engine, scope, and gate

**Status:** **ACCEPTED** (GATE-1′ `gate_e8895f056890` → `approve`, 2026-11-10).
**Scope unchanged; build status:** GATE-3′ resolved **FAIL** (`stop_before_engine`, 2026-11-13) —
see `analysis/gate3prime-feasibility.md`. The engine in §"layout" is **not** built. Supersedes
ADR-001 §2 **only for the delta-neutral funding/basis family**. ADR-001 remains the design record
for directional strategy research. **Both families are now closed for all trading work by
[ADR-003](ADR-003-close-trading-rnd.md)** (owner decision, 2026-11-13).
**Date:** 2026-11-10
**Evidence:** `analysis/funding-arb-fit-assessment.md` (all measurements),
`analysis/premise-reassessment.md` (why the directional premise was paused),
GATE-3 `gate_7e33a3a2a41a` (fail-no-candidate-passes),
GATE-3′ `analysis/gate3prime-feasibility.md` (no carry policy clears the 12 fixed criteria).

---

## 1. Context

The directional 1h-perpetual program concluded at GATE-3 with six candidates and zero passes. The
premise reassessment established that the binding constraint is absent gross alpha, not
overfitting: five of six candidates had ≤10 bps of gross edge against a 17 bps round trip.

The new directive proposes a structurally different edge: **collect the funding cash flow with a
delta-neutral book** rather than predict price. That edge is observable in the data we already
hold, and its economics are measurable before any engine is written.

Measured on Bybit BTC/ETH, 2020-04 → 2025-06 (sealed window excluded):

| Fact | BTCUSDT | ETHUSDT |
|---|---|---|
| Mean annualized funding | +14.92% | +16.79% |
| Negative-funding settlements | 14.3% | 14.4% |
| Median spell above 25% annualized | 2 settlements (0.7 d) | 2 settlements (0.7 d) |
| Four-leg round-trip cost | ≈43 bps | ≈43 bps |
| Break-even at 25% annualized | 18.8 settlements (6.3 d) | 6.3 d |
| Rotation on the 25% rule alone | **−1,047 bps / 146 spells** (16% positive) | +1,175 bps (22% positive, tail-skewed) |
| Same entries held 7 days | **+41.5 bps/trade, 72% positive** | +39.7 bps, 72% positive |
| Static carry, no rotation | **+14.85%/yr of notional** | +16.71%/yr |

The directive's architecture is sound. Its **rotation trigger is not**: it selects spells with a
median length one fifth of the break-even holding period, so it converts a robust carry into a
fee-churning machine. This is the same failure mode as GATE-3, one layer up.

## 2. Decision

### 2.1 Engine ownership — do not use freqtrade for this family

ADR-001 adopted freqtrade as a single execution spine. That does not hold here:

- freqtrade is not installed in this workspace, and it runs **one leg per bot**;
- a delta-neutral book must margin, hedge and liquidate both legs as one position;
- the directive's `ledger.py` and `risk/manager.py` are precisely the layer freqtrade does not
  provide.

**Decision:** build a self-contained `engine/` package. `ccxt` is not required for Phase 1; the
Bybit v5 REST/WS surface is used directly.

### 2.2 Layout

The directive's file names are preserved, one level down, to avoid shadowing `src/backtest/` and
polluting the import path with a generic `core/`:

```
engine/core/exchange_client.py    async BaseExchangeClient + Bybit spot/perp adapters
engine/core/ledger.py             spot inventory, perp margin, funding cash flows
engine/strategies/funding_arb.py  scanner, yield ranking, minimum-hold rotation
engine/strategies/basis_arb.py    spot-vs-perp basis state and convergence execution
engine/risk/manager.py            liquidation buffer, leverage caps, basis stop
engine/execution/router.py        post-only entries, IOC hedges, reduce-only
engine/backtest/simulator.py      event-driven, funding settlements, fee tiers
tests/engine/                     funding cash-flow + delta-neutral invariant tests
```

Existing packages are **not** renamed and not modified except for the data defect in §2.6.

### 2.3 Venue scope — Bybit spot + linear perp, single venue

Cross-exchange basis requires Binance (excluded by GATE-2 `gate_d1a3c1ad2475`) and Hyperliquid
(not implemented). **Phase 1 is single-venue.** `basis_arb.py` therefore models the spot-vs-perp
basis on Bybit only. Cross-venue is deferred to a future gate and is out of scope for GATE-3′.

### 2.4 Rotation policy — minimum hold, decay-based exit

This is the load-bearing decision, and it deliberately departs from the directive text:

1. **Entry:** annualized funding above a configurable threshold (default 25%) *after* the
   estimated four-leg cost, as specified.
2. **Minimum hold: 7 days (14 preferred).** No rotation inside the window, regardless of relative
   yield. At 43 bps round trip, 7 days is the first horizon with a positive median (72% of round
   trips net-positive; 93% at 14 days).
3. **Rotation trigger:** rotate only when the current leg's *realized* annualized funding falls
   below the cost-adjusted break-even (43 bps amortised over the elapsed hold), not when another
   asset looks better.
4. **Hard exits:** funding sign flip sustained across 3 settlements, liquidation distance < 15%,
   3σ basis widening, or drawdown halt.

Rationale: chasing marginal yield differences pays 43 bps to move; the measured median funding
differential between candidates is far smaller than that.

### 2.5 Accounting

- Funding payment per settlement: `payment = signed_position_size × mark_price × funding_rate`,
  credited/debited to **margin balance**, and logged as **realised carry**, never merged into
  price PnL.
- Delta invariant enforced and asserted: `Δ_spot + Δ_perp = 0` within a tolerance, per instrument.
- Basis PnL is reported separately from carry and from fees.
- Short perp receives funding when the rate is positive; the sign convention is unit-tested.

### 2.6 Data

- Spot and perp partitions go to **separate roots** (`data/spot`, `data/history`) because the
  partition path does not encode category.
- The `category` plumbing defect found in `src/data/pipeline.py` is **fixed** with six regression
  tests: the category is now forwarded to the venue client, a spot+funding build fails closed, and
  a cross-category overwrite of the same root is refused.
- Symbol universe: Phase D1 covers BTC/ETH spot+perp. Universe expansion is Phase D1b, after the
  engine is proven on two symbols; the scanner's ranking is meaningless on two assets.

### 2.7 Gate for this family (GATE-3′)

The directional criteria do not measure carry, and two of them invert the incentive (≥200 trades
rewards rotation; PF ≥1.3 is not meaningful for a funding book). GATE-3′ replaces them:

| Criterion | Threshold |
|---|---|
| Net APY on committed capital, base costs (43 bps/round trip) | ≥ 8%/yr |
| Net APY at 60 bps round trip | > 0 |
| Completed round trips net-positive | **≥ 70%** (folds in the owner's ≥65% objective) |
| Max drawdown of hedged equity (carry + basis + fees) | ≤ 5% |
| Worst rolling 30-day drawdown | ≤ 3% |
| Months net-positive | ≥ 80% |
| Rolling 90-day windows negative | none |
| Liquidation-distance breaches below 15% | **0** |
| Worst simulated liquidation distance | ≥ 20% |
| Funding sign-flip stress (30 days at historical worst) | net ≥ 0 |
| Funding haircut stress (−50% rates) | net > 0 |
| Provenance | every reported number rendered from JSON |

**Do not relax the owner's win-rate discipline:** it is honoured as *% of completed round trips
net-positive*, which is measurable, cost-aware and achievable (72% at 7 days). It is not honoured
as a per-bar or per-signal hit rate, which is how the "65% illusion" was produced twice before.

## 3. Contamination disclosure

The validation slice (`2024-01-01..2025-07-01`) was used for **opportunity sizing** in the
assessment: funding distributions, spell lengths and holding-horizon arithmetic. **No parameters
were fitted** — the threshold (25%) comes from the directive and the hold (7/14 days) from the
cost arithmetic, not from searching the validation slice.

The sealed test slice (`>= 2025-07-01`) was **not** read. It stays sealed until GATE-3′ is
evaluated, per `src/strategy/splits.py`.

## 4. Consequences

**Positive**

- The edge is structural (a cash flow), not predictive, so it is not exposed to the alpha drought
  that ended the directional program.
- Most of the data layer, split guard, cost model and report machinery is reused.
- The economics are measurable before building, and they are positive at a 7-day hold.

**Negative / accepted risk**

- "Risk-free" is false: funding is negative 14.3% of settlements, 2022 earned 7.5% of a normal
  year, basis noise over 7 days (σ 2.8–3.2 bps, worst −39/−42 bps) is the same order as a week of
  carry, and delta-neutral is not margin-neutral.
- Single-venue concentration: Bybit counterparty, custody and withdrawal risk.
- Capacity: two symbols is a pilot, not a portfolio.
- The engine is a substantial net-new build (async client, ledger, simulator, risk, execution).

## 5. What this ADR does not decide

- Symbol universe beyond BTC/ETH (Phase D1b).
- Leverage and margin mode (Phase D3; must satisfy the 15% buffer with margin to spare).
- Whether basis convergence is traded actively or only held as a hedge side-effect.
- Capital allocation and live sizing (GATE-5, human, capital-bearing).
