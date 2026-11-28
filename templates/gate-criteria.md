# Gate scorecard — twelve criteria, three cost tiers

Blank companion to [`gate3-preregistration.md`](gate3-preregistration.md). Fill one column per
registered policy, per symbol and pooled. Copy the criteria and thresholds verbatim; do not lower
or move them. A future registration may make a threshold harder, never easier.

## Rules of use

1. **All twelve criteria are mandatory.** A policy is feasible only if every one passes. Any
   failure is a FAIL, including a metric that reads **not computed**.
2. **The report must be rendered from JSON.** Every number on this scorecard comes from the
   machine-readable artifact `<JSON_ARTIFACT_PATH>`; no hand-typed tables, no assertions in place
   of measurements. State the render command.
3. Anything not computed reads **not computed** and fails its criterion.
4. Hypotheses are labelled `HYPOTHESIS`; measured values state the command and range.
5. The sealed slice is never read during the gate. The decision is recorded even when it is
   **stop**.

## Twelve-criterion scorecard

| # | Criterion | Fixed threshold | `<POLICY_A>` | `<POLICY_B>` | `<POLICY_C>` | `<POLICY_D>` |
|---|---|---|---|---|---|---|
| 1 | Net APY on committed capital, 43 bps | ≥ 8.0% |  |  |  |  |
| 2 | Net total return at 60 bps | > 0 |  |  |  |  |
| 3 | Completed round trips net-positive | ≥ 70% |  |  |  |  |
| 4 | Max drawdown of hedged equity | ≤ 5.0% |  |  |  |  |
| 5 | Worst rolling 30-day drawdown | ≤ 3.0% |  |  |  |  |
| 6 | Months net-positive | ≥ 80% |  |  |  |  |
| 7 | Rolling 90-day windows negative | none |  |  |  |  |
| 8 | Liquidation-distance breaches below 15% | 0 |  |  |  |  |
| 9 | Worst liquidation distance | ≥ 20% |  |  |  |  |
| 10 | Funding sign-flip stress, net | ≥ 0 |  |  |  |  |
| 11 | Funding −50% haircut, net | > 0 |  |  |  |  |
| 12 | Bootstrap 5th-percentile total return | > 0 |  |  |  |  |
| | **Score (of 12)** | **all 12 required** |  |  |  |  |
| | **Verdict** | **PASS / FAIL** |  |  |  |  |

Criterion 3 records the owner's ≥65% objective as *% of completed round trips net-positive*, not a
per-bar hit rate. Criterion 12 uses 10,000 bootstrap resamples of round-trip returns, seed 12345.

## Cost tiers

| Component | Base | Stress |
|---|---|---|
| Spot taker, per side | 10.0 bps | 10.0 |
| Perp taker, per side | 5.5 bps | 5.5 |
| Slippage, per side | 2.0 bps | 4.0 |
| Market impact, per side | 1.0 bps | 2.0 |
| **Round trip (4 legs)** | **43.0 bps** | **60.0 bps** |
| Extra stress | — | 80.0 bps |

| Policy | 43 bps: net APY [round trips] | 60 bps: net APY [round trips] | 80 bps: net APY [round trips] |
|---|---|---|---|
| `<POLICY_A>` |  |  |  |
| `<POLICY_B>` |  |  |  |
| `<POLICY_C>` |  |  |  |
| `<POLICY_D>` |  |  |  |

A policy that passes only at 43 bps and fails at 60 bps is a **fail**: criterion 2 is not
conditional. Unstable round-trip counts across tiers are recorded, not smoothed over.

## Decision

- Any policy passes all twelve → proceed to the engine phases, then re-run these same criteria in
  the event-driven simulator at GATE-3′.
- No policy passes → **stop**. Do not build the async client, ledger, execution or risk layers;
  keep the sealed slice sealed; write up the failure as a result.

Worked examples of this scorecard, both failed gates:
[`../docs/publication/01-directional-negative-result.md`](../docs/publication/01-directional-negative-result.md)
and [`../docs/publication/02-carry-negative-result.md`](../docs/publication/02-carry-negative-result.md).
Original fixed criteria: [`../analysis/gate3prime-preregistration.md`](../analysis/gate3prime-preregistration.md).
