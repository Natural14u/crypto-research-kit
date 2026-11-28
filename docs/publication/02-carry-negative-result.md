# Case study 02 — a carry program that stopped before the engine

**Status: closed at GATE-3′ FAIL.** This is a negative result with one recorded positive anomaly.
The thresholds were fixed **before** any feasibility result existed, and when no policy cleared
them the owner honoured the pre-registered stop. **No engine was built.**

## The pre-registration came first

[`analysis/gate3prime-preregistration.md`](../../analysis/gate3prime-preregistration.md) was
registered on 2026-11-10, before any engine or feasibility result existed. It fixed the venue
(Bybit spot + linear USDT perp), symbols (BTCUSDT, ETHUSDT), 1h close-time visibility, the
calibration and evaluation windows, the position model (long N spot / short N perp, committed
capital 1.33 N at 3× leverage), four policies, three cost tiers and **twelve criteria that a
policy must clear in full**. Thresholds may not be changed after a result is seen; a change needs
a new dated pre-registration stating what was already observed.

The evaluation window was `2024-01-01 .. 2025-07-01` (validation). The sealed test slice
`2025-07-01 .. 2026-10-01` was **not read**. The validation slice had already been used for
opportunity sizing, so this was a confirmation run, not a fresh hold-out — and that is disclosed
in the pre-registration rather than hidden.

## The four fixed policies

| ID | Policy | Purpose |
|---|---|---|
| A | Static carry: enter at evaluation start, hold to evaluation end, no rotation | best-case carry |
| B | Min-hold 7d: enter when annualized funding > 25% after cost, hold ≥ 7d, exit on cost-adjusted decay or hard exits | primary candidate |
| C | Min-hold 14d: same floor, longer | low-turnover variant |
| D | As-written rotation: rotate to any higher-yielding asset immediately | control — must reproduce the measured loss |

Policy D is the harness-validity check: the funding-only arithmetic had already measured
**−1,047 bps over 146 BTC spells**. If D had made money, the study would have been wrong.

## Result at 43 bps (pooled 50/50 BTC + ETH)

| Policy | Net APY | Round trips | Trips net-positive | Max DD | Criteria |
|---|---|---|---|---|---|
| A — static carry | **+11.06%** | 2 | 100.0% | −0.30% | **10/12** |
| B — min-hold 7d | −0.68% | 32 | 34.4% | −1.58% | 3/12 |
| C — min-hold 14d | −0.64% | 32 | 34.4% | −1.54% | 3/12 |
| D — as-written rotation | −6.84% | **72** | 11.1% | −12.35% | 0/12 |

Cost sensitivity, net APY at the pre-registered tiers: A 11.06% / 11.03% / 10.99% at
43 / 60 / 80 bps; B −0.68% / −35.19% / −1.14%; C −0.64% / −41.72% / insolvent at 80 bps;
D −6.84% / −13.29% / −21.21%. B/C trip counts are unstable across tiers (32 → 221 → 11 for B,
32 → 262 → 545 for C) because the policies have no re-entry cooldown after a 3σ stop. That
instability is a failure independent of the APY floor.

## Why policy A failed despite the headline number

A earned **+11.06% net APY on committed capital with a −0.30% max drawdown**, every month
positive and no negative rolling 90-day window. It failed **exactly criteria 8 and 9** — the
pre-registered **isolated-margin** liquidation tests: 2 breaches below the 15% threshold, and a
worst liquidation distance of **−49.58%** against a ≥ 20% requirement. The 3× isolated short perp
was liquidated by the 2024–2025 rally. On portfolio margin the same book's worst distance is
59.10% with zero breaches, but that is a diagnostic, not a rescue: it was not pre-registered and
cannot change the verdict.

The one-round-trip-per-symbol caveat is recorded too: A's criteria 3 and 12 rest on two trips and
a bootstrap that resamples two observations, not on a large sample. Its strength is the carry
decomposition and the daily equity path, not trade count. Nothing here is described as
"risk-free" — the measured basis tail is the same order as a week of carry.

## Why B and C were uneconomic, and what D proved

B/C fail on economics, not only on the basis stop. Only about **9% of hours** clear the 25% entry
threshold, and the cost-adjusted decay exit turns them into one-week trades that barely cover
43 bps. Even with the 3σ basis exit disabled (a diagnostic **not** part of the gate) they reach
only **1.97% / 2.22% APY**, far below the 8% floor. The Phase-D1 level-based 3σ detector fires on
**186 BTC / 187 ETH hours in validation (≈1.4% of hours)** — roughly three times the 0.41% rate
quoted in the fit assessment — so a detector firing about every three days is incompatible with a
7-day minimum hold and functioned as a churn engine.

D churned **72 round trips** and lost **−6.84% APY**, reproducing the cost-dominated loss the
control was designed to find. The harness was therefore measuring the system, not manufacturing
profit.

## The stop, and what was not built

**No policy passed.** The pre-registration's decision rule is explicit: *no policy passes →
stop; do not build the async client, ledger, execution or risk layers.* Gate
`gate_b6b3c2e81cfe` resolved **`stop-per-preregistration`** on 2026-11-13. The owner was offered
a v2 pre-registration, honouring the stop, or returning to directional work, and chose to honour
the stop. [`docs/decisions/ADR-003-close-trading-rnd.md`](../decisions/ADR-003-close-trading-rnd.md)
records that trading R&D is closed; the `engine/` layout in
[`docs/decisions/ADR-002-delta-neutral-engine.md`](../decisions/ADR-002-delta-neutral-engine.md)
remains a design record and was **never implemented**. No keys, testnet probes or orders exist.

Any future re-examination requires a new, dated pre-registration that discloses what was
observed: the 2024–2025 isolated-liquidation path, the ~1.4%-of-hours 3σ firing rate, and the
B/C trip-count instability across cost tiers. The twelve thresholds are not moved here.

## Provenance

All figures come from
[`analysis/gate3prime-feasibility.md`](../../analysis/gate3prime-feasibility.md), rendered from
[`analysis/gate3prime-feasibility.json`](../../analysis/gate3prime-feasibility.json) by
`python3 -m scripts.gate3prime_report`; the fixed rules come from the pre-registration above,
the ADRs and [`../../README.md`](../../README.md). Related reading:
[`index.md`](index.md), [`01-directional-negative-result.md`](01-directional-negative-result.md),
[`../../templates/gate-criteria.md`](../../templates/gate-criteria.md).
