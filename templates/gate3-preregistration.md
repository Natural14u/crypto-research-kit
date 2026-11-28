# GATE-3′ pre-registration — blank reusable template

**Registered:** `<DATE — before any engine or feasibility result exists>`
**Run:** `<RUN_ID>` · **ADR:** `<ADR_PATH_OR_ID>`
**Status:** binding. These thresholds may not be changed after a result is seen. A change requires a
new dated pre-registration that states what was already observed.

> **Threshold rule — optional harder, easier not allowed.** A future, dated pre-registration may
> tighten (make harder) any threshold below, but must **not** lower it, raise a ceiling, add an
> exemption, reorder it, or otherwise make it easier. Thresholds are never moved after a result is
> observed. Optional harder is allowed; relaxation is not. The twelve thresholds below are the
> fixed baseline: copy them unchanged into each new registration.

Fill every `<...>` field before the measurement starts. Do not begin data work with placeholders
still present. An unfilled or altered criterion voids the run.

---

## 1. Why this document exists

State here, before measuring anything, why the criteria need to be fixed in advance and what
temptation to relax them is expected. *_<fill in>_*

## 2. Scope and data

| Item | Value |
|---|---|
| Venue | `<VENUE — spot and linear perp>` |
| Symbols | `<SYMBOLS>` |
| Bar interval | `<INTERVAL>`, close-time visibility (`close_time_ms <= as_of_ms`) |
| Funding | realised settlements from `<FUNDING_STORE>`, `<INTERVAL>` |
| Spot | `<SPOT_STORE>` |
| Calibration window | `<TRAIN_START> .. <TRAIN_END>` |
| Evaluation window | `<EVAL_START> .. <EVAL_END>` |
| Sealed test | `<TEST_START> .. <TEST_END>` — **not read** in this phase |

Disclose any prior use of the evaluation window (opportunity sizing, exploration, parameter
search) and state explicitly whether any parameter was fitted. *_<fill in>_*

## 3. Position model

- Long `N` `<SPOT_INSTRUMENT>` notional, short `N` `<PERP_INSTRUMENT>` notional. Equal notional at entry.
- Delta drift from price divergence is **not** rebalanced `<FREQUENCY>`; report the maximum
  unhedged delta reached. Any rebalancing policy must itself be pre-registered before measurement.
- Capital base: `N` spot + initial margin `m·N`. Base case `m = <MARGIN_FRACTION>`
  (`<LEVERAGE>× leverage`), so capital = `<1 + m> N`. Report APY on **committed capital**, and
  show notional alongside.
- Isolated-margin liquidation model: maintenance margin `<MMR>`, liquidation when
  `(mark − entry·(1 + mmr/lev))` crosses the buffer; the buffer is `distance / entry`.
  If the model cannot be computed from available data, the metric reads **not computed** and the
  policy **fails** (it is not skipped).

## 4. Policies under test

| ID | Policy | Purpose |
|---|---|---|
| A | `<STATIC_POLICY_DEFINITION>` | best-case carry |
| B | `<MIN_HOLD_POLICY_DEFINITION>` | primary candidate |
| C | `<LOW_TURNOVER_VARIANT_DEFINITION>` | low-turnover variant |
| D | `<AS_WRITTEN_ROTATION_DEFINITION>` | control — must reproduce the measured loss |

State the control's expected loss from prior arithmetic and the exact path to the evidence.
*_<fill in>_*

## 5. Cost model

| Component | Base | Stress |
|---|---|---|
| Spot taker, per side | 10.0 bps | 10.0 |
| Perp taker, per side | 5.5 bps | 5.5 |
| Slippage, per side | 2.0 bps | 4.0 |
| Market impact, per side | 1.0 bps | 2.0 |
| **Round trip (4 legs)** | **43.0 bps** | **60.0 bps** |
| Extra stress | — | 80.0 bps |

State which fee inputs are assumptions and how they are parameterised rather than hardcoded.
*_<fill in>_*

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

State where the owner's win-rate objective is honoured and why. *_<fill in>_*

## 7. Pass criteria (fixed — do not lower or move)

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

Criterion 3 is where the owner's ≥65% win-rate objective is honoured: as **% of completed round
trips net-positive**, not as a per-bar hit rate.

## 8. Decision rule

- **Any policy passes §7** → proceed to the engine phases, then re-run the same criteria through
  the real event-driven simulator at GATE-3′.
- **No policy passes** → **stop**. Do not build the async client, ledger, execution or risk layers.
  Write up the failure, keep the sealed slice sealed, and treat the directive as a research note.
- **A policy passes only at 43 bps and fails at 60 bps** → fail. Criterion 2 is not conditional.

## 9. Reporting rules

- Every number is rendered from `<JSON_ARTIFACT_PATH>`; no hand-typed tables.
- Anything not computed reads **not computed** and fails its criterion.
- Hypotheses are labelled `HYPOTHESIS`; measured values state the command and range.
- The report states the exact commit-free file state and the commands run.
- No result may be described as "risk-free". State the measured basis tail explicitly.
- Record the stop decision when the gate fails. A failed gate is a result, not an omission.

## 10. What would make this pre-registration invalid

- Any modification of the thresholds after a result is observed.
- Any evaluation that reads the sealed slice.
- Any parameter fitted on the evaluation window (threshold, hold, rebalance band, margin).
- Any report that omits the decomposition or a failing criterion.

If any of these occurs, the result is void and must be re-run under a new pre-registration.

---

Baseline source: [`../analysis/gate3prime-preregistration.md`](../analysis/gate3prime-preregistration.md).
Scorecard companion: [`gate-criteria.md`](gate-criteria.md).
Negative result: [`../docs/publication/02-carry-negative-result.md`](../docs/publication/02-carry-negative-result.md).
