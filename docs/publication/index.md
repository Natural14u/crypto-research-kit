# Publication — pre-registered validation, including the failures

Two research programs were run to a pre-registered stop and closed at failed gates. Neither
produced a trading system. This page collects the negative results as evidence: what was fixed in
advance, what was measured, where the stop was honoured, and the blank forms used to do it again
without moving the thresholds.

## Case studies

- [01 — Directional program: GATE-3 FAIL, no edge found](01-directional-negative-result.md) —
  six candidates, a 17.0 bps round trip, `asym-trend` at +0.89 / +5.56 bps net with PF ≈ 1.0,
  and a 59.3% win rate that still lost.
- [02 — Carry program: GATE-3′ FAIL, stop honoured](02-carry-negative-result.md) — twelve fixed
  criteria, policies A–D, static carry at +11.06% APY / −0.30% max DD but 10 of 12, B/C
  uneconomic, D churning 72 trips, and no engine built.

## Reusable templates

- [Blank pre-registration form](../../templates/gate3-preregistration.md) — structure and all
  twelve thresholds, with the harder-allowed / easier-not-allowed rule.
- [Gate scorecard](../../templates/gate-criteria.md) — twelve-criterion scorecard, 43 / 60 / 80
  bps cost tiers, and the rule that the report is rendered from JSON.

## Service

- [Paid pre-registered strategy-validation service](../validation-service.md) — scope, explicit
  non-scope, deliverables and intake checklist. Launch pricing: $750 per single-strategy audit,
  $500 for the first three engagements.
- [Data dictionary](../../DATA.md) — the three local stores, schemas, checksums and the
  redistribution warning.

Canonical state remains [`../../analysis/STATUS.md`](../../analysis/STATUS.md) and
[`../../README.md`](../../README.md). Nothing here claims profitability, a tradeable edge, or a
proven result; the sealed test slice was never read.
