# Paid pre-registered strategy-validation service

**Pricing: $750 per single-strategy audit.** The first three engagements are offered at $500 each
as launch pricing. Every engagement ends in a rendered report and an explicit PASS, FAIL, or
**stop** decision; none involves live keys, execution, or a promise of returns.

This service audits a strategy idea against a gate fixed **before** results are seen. It is built
from the reference implementation `crypto-research-kit`, the research record of two programs that
both ended at a failed pre-registered gate. The product is the evidence and the decision, not a
strategy: **a negative result is a complete deliverable**. Neither published case study found an
edge, and both are shown in full rather than edited into a success story.

See the [publication index](publication/index.md) and the two case studies:
[directional, GATE-3 FAIL](publication/01-directional-negative-result.md) and
[carry, GATE-3′ FAIL / stop honoured](publication/02-carry-negative-result.md).

## What the paid audit does

1. **Pre-registration.** A dated document fixes venue, symbols, data windows, position model,
   policies, cost model, metrics, all criteria and the decision rule before measurement starts.
   Thresholds may be made harder in a new registration, never easier, and never after a result is
   seen. Blank forms: [pre-registration](../templates/gate3-preregistration.md) and
   [scorecard](../templates/gate-criteria.md).
2. **Data verification.** Store manifests, schemas, row counts and content/file checksums are
   verified against the local stores before any evaluation; close-time visibility is enforced so a
   bar is visible only when `close_time_ms <= as_of_ms`. Gaps are reported, not silently filled.
   The data dictionary is [DATA.md](../DATA.md).
3. **Sealed slice.** Train and validation are used for evaluation; the test slice stays sealed and
   unread until a separate decision authorises it. The report states the seal state explicitly.
4. **Purged walk-forward.** Validation is split into folds with an embargo and a purge of training
   samples whose label window could overlap validation. No parameter is selected on evaluation
   folds.
5. **Bootstrap and stress.** Monte Carlo resampling of the out-of-sample trade sequence,
   parameter-stability scans, doubled-cost stress, cost tiers, monthly slices, regime coverage and
   a disqualification audit (lookahead injection, survivorship, funding on/off, single-pair
   concentration) are run as measurements, not assertions.
6. **JSON-rendered report.** Tables are rendered mechanically from the machine-readable artifact;
   anything not computed reads **not computed** and fails its criterion. No hand-typed numbers and
   no contradictory narrative.
7. **Evidence-based audit.** Every claim points to a command, an artifact or a stored checksum. A
   failed gate is recorded as a fail with the measured shortfall. The audit ends in an explicit
   decision, including **stop** when no candidate passes.

## What the paid audit explicitly does not do

- **No trade signals.** Nothing here is an entry, exit, sizing or allocation recommendation.
- **No guaranteed returns.** No result is described as proven, risk-free, or a tradeable edge.
  Measured net figures are historical measurements under the stated cost model, not forecasts.
- **No live keys.** No exchange credentials, API keys or account scopes are requested, created or
  probed; no testnet connection is made.
- **No execution.** No orders, bots, engine, ledger or risk/execution layer are built or operated
  under this service. The repository is a research base, not a trading system.
- **No relocation of the gate.** A failed criterion is not reworded, reordered or relaxed after the
  fact. Re-running requires a new dated pre-registration that discloses what was already observed.

## Deliverables

| Deliverable | Contents |
|---|---|
| Pre-registration | Dated, signed-off criteria and decision rule fixed before measurement |
| Verification record | Data-store checksums, schemas, row counts, gap policy, seal state |
| Machine-readable results | JSON artifact(s), schema version, commands and generated timestamps |
| Rendered report | All tables rendered from JSON; criteria pass/fail with measured values and shortfalls |
| Decision memo | PASS, FAIL, or **stop**, with the exact failed criteria and no claim beyond the data |
| Reusable templates | Blank pre-registration and scorecard for any separately authorised re-run |

Publication of any artifact remains subject to the data-terms gate in [DATA.md](../DATA.md); raw
Parquet is not copied or published as part of an engagement.

## Intake checklist

Before an engagement can be scoped, the requester supplies:

- [ ] A written strategy description: instrument, venue, horizon, and the policies to compare.
- [ ] The proposed cost model inputs (fee, slippage, impact) and the margin model to be tested.
- [ ] A statement of which data windows are calibration, evaluation, and sealed hold-out.
- [ ] Confirmation that no exchange credentials, live keys or execution access will be provided.
- [ ] Agreement that the gate is fixed before results, that harder is allowed and easier is not.
- [ ] Agreement that a negative result, including a **stop** decision, is an acceptable deliverable.
- [ ] Agreement on redistribution terms for any derived data artifact before publication.

Nothing in this page reopens the closed research programs. The canonical record is
[`analysis/STATUS.md`](../analysis/STATUS.md); the repository overview is
[`README.md`](../README.md). Engagement terms and pricing are as stated above and were approved by
the owner gate.
