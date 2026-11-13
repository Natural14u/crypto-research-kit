# GATE-3′ pre-registration — carry feasibility and engine acceptance

**Registered:** 2026-11-10, **before any engine or feasibility result exists**.
**Run:** `run_a144a57d51a4` · **ADR:** `docs/decisions/ADR-002-delta-neutral-engine.md`
**Status:** binding. These thresholds may not be changed after a result is seen. A change requires a
new dated pre-registration that states what was already observed.

---

## 1. Why this document exists

GATE-3 was credible because the criteria were fixed before the candidates were measured. The
directional program still produced a dozen tempting excuses to relax them, and every one was
declined. The carry family will produce the same pressure — a 7%/yr result is easy to talk up to
8% by moving one number. This document removes that option.

## 2. Scope and data

| Item | Value |
|---|---|
| Venue | Bybit only (spot + linear USDT perp) |
| Symbols | BTCUSDT, ETHUSDT |
| Bar interval | 1h, close-time visibility (`close_time_ms <= as_of_ms`) |
| Funding | realised settlements from `data/history`, 8h interval |
| Spot | `data/spot`, built by Phase D1 |
| Calibration window | `2021-06-01 .. 2024-01-01` (train) |
| Evaluation window | `2024-01-01 .. 2025-07-01` (validation) |
| Sealed test | `2025-07-01 .. 2026-10-01` — **not read** in this phase |

The validation slice was used for opportunity sizing in
`analysis/funding-arb-fit-assessment.md` (funding distributions, spell lengths, holding-horizon
arithmetic). **No parameter was fitted.** That is disclosed rather than hidden; it is why the
feasibility study is a *confirmation* run, not a fresh hold-out, and why the sealed slice stays
sealed for the engine gate.

## 3. Position model

- Long `N` USDT notional spot, short `N` USDT notional perp. Equal notional at entry.
- Delta drift from price divergence is **not** rebalanced hourly; the study reports the maximum
  unhedged delta reached. Rebalancing policy, if any, is a D3 decision and must be pre-registered
  before it is measured.
- Capital base: `N` spot + initial margin `m·N`. Base case `m = 0.33` (3× leverage), so capital =
  `1.33 N`. APY is reported on **committed capital**, not notional, and both are shown.
- Isolated-margin liquidation model: maintenance margin 0.5%, liquidation when
  `(mark − entry·(1 + mmr/lev))` crosses the buffer; the buffer is `distance / entry`.
  If the model cannot be computed from the data available, the metric reads **not computed**
  and the policy **fails** (it is not skipped).

## 4. Policies under test

| ID | Policy | Purpose |
|---|---|---|
| A | Static carry: enter at evaluation start, hold to evaluation end, no rotation | best-case carry |
| B | Min-hold 7d: enter on first settlement with annualized funding > 25% after cost; hold ≥7d; exit when trailing realised annualized funding < cost-adjusted break-even over the next 7d; hard exits apply | primary candidate |
| C | Min-hold 14d: same, 14-day floor | low-turnover variant |
| D | As-written rotation: rotate to any higher-yielding asset immediately | control — must reproduce the measured loss |

Policy D is included deliberately. If the study shows D making money, the study is wrong, because
the funding-only arithmetic already measured **−1,047 bps over 146 BTC spells**. Reproducing that
loss is a harness-validity check.

## 5. Cost model

| Component | Base | Stress |
|---|---|---|
| Spot taker, per side | 10.0 bps | 10.0 |
| Perp taker, per side | 5.5 bps | 5.5 |
| Slippage, per side | 2.0 bps | 4.0 |
| Market impact, per side | 1.0 bps | 2.0 |
| **Round trip (4 legs)** | **43.0 bps** | **60.0 bps** |
| Extra stress | — | 80.0 bps |

Spot fee is an assumption pending account-tier verification; it is parameterised, not hardcoded.

## 6. Metrics — all mandatory, none optional

Per policy, per symbol and pooled:

1. net total return and **net APY on committed capital**;
2. decomposition: carry, basis PnL, fees — reported separately, summing to the total;
3. number of round trips, mean and median hold;
4. **% of completed round trips net-positive**;
5. max drawdown of the daily marked-to-market hedged equity;
6. worst rolling 30-day drawdown;
7. % of calendar months net-positive; worst rolling 90-day return;
8. minimum liquidation distance and count of breaches below 15%;
9. results at 43, 60 and 80 bps;
10. funding sign-flip stress (30 days at the historical worst sign) and −50% funding haircut;
11. bootstrap (10,000 resamples of round-trip returns, seed 12345): 5th percentile total return.

## 7. Pass criteria (fixed)

A policy is **feasible** only if **all** hold:

| # | Criterion | Threshold |
|---|---|---|
| 1 | Net APY on committed capital, 43 bps | ≥ 8.0% |
| 2 | Net total return at 60 bps | > 0 |
| 3 | Completed round trips net-positive | ≥ 70% |
| 4 | Max drawdown of hedged equity | ≤ 5.0% |
| 5 | Worst rolling 30-day drawdown | ≤ 3.0% |
| 6 | Months net-positive | ≥ 80% |
| 7 | Rolling 90-day windows negative | none |
| 8 | Liquidation-distance breaches below 15% | 0 |
| 9 | Worst liquidation distance | ≥ 20% |
| 10 | Funding sign-flip stress, net | ≥ 0 |
| 11 | Funding −50% haircut, net | > 0 |
| 12 | Bootstrap 5th-percentile total return | > 0 |

Criterion 3 is where the owner's ≥65% objective is honoured: as **% of completed round trips
net-positive**, not as a per-bar hit rate. At 7 days the measured expectation is 72%; the 70%
threshold leaves two points of margin, which is deliberate.

## 8. Decision rule

- **Any policy passes §7** → proceed to D2 (engine core) and D3 (risk/execution), then re-run the
  same criteria through the real event-driven simulator at GATE-3′.
- **No policy passes** → **stop**. Do not build the async client, ledger, execution or risk layers.
  Write up the failure, keep the sealed slice sealed, and treat the directive as a research note.
- **A policy passes only at 43 bps and fails at 60 bps** → fail. Criterion 2 is not conditional.

## 9. Reporting rules

- Every number is rendered from `analysis/gate3prime-feasibility.json`; no hand-typed tables.
- Anything not computed reads **not computed** and fails its criterion.
- Hypotheses are labelled `HYPOTHESIS`; measured values state the command and range.
- The report states the exact commit-free file state and the commands run.
- No result may be described as "risk-free". The measured basis tail alone (−39/−42 bps over 7
  days) is the same order as a week of carry.

## 10. What would make this pre-registration invalid

- Any modification of the thresholds after a result is observed.
- Any evaluation that reads the sealed slice.
- Any parameter fitted on the evaluation window (threshold, hold, rebalance band, margin).
- Any report that omits the decomposition or a failing criterion.

If any of these occurs, the result is void and must be re-run under a new pre-registration.
