# Spec J — Phase 3.5 strategy redesign (v2 candidates)

**Assigned to:** one opencode worker. **Runs in parallel with Spec I** (Phase 4 harness),
which owns `src/backtest/**`. Do not touch that directory.

**Read first:** `docs/prompts/phase3-strategy-lab.md` (the contract you must satisfy),
`analysis/phase3-strategy-lab.md` (what failed and why), `analysis/phase3-splits.json`,
`analysis/phase2b-history-dataset.md`.

## Why this lane exists

The first cohort failed out-of-sample. The failure is diagnostic, not mysterious:

1. **High win rate ≠ edge.** `mean-reversion` on ETH reached a **63.9% win rate** and still lost
   under cost stress, because its **payoff ratio was 0.61** (winners smaller than losers) and
   PF was only 1.07.
2. **Dead-weight filters.** Mean-reversion's volatility gate was true ~89% of bars; trend and
   momentum families sat at ~50% by construction. They added complexity, not information.
3. **Costs are first-order.** 15 bps round trip + funding against 39–284 trades per 1.5 y.
4. **Nothing beat buy-and-hold** (BTC validation +151.85%), and `vol-breakout` overfit
   spectacularly (train Calmar 1.01 → validation −0.16).

Your job is to design candidates that address these specific failure modes.

## What to build

A **new** subpackage `src/strategy/candidates/v2/` containing ≥3 structurally different
candidates. Each must satisfy everything `docs/prompts/phase3-strategy-lab.md` requires
(≥3 independent signal families declared in code, vectorized **and** bar-by-bar
implementations proven identical, no lookahead, parameterized costs, one train-only sweep),
**plus** these design constraints derived from the failure analysis:

* **Target payoff ratio ≥ 1.5, not win rate.** Design for positive skew: asymmetric exits,
  trailing stops, letting winners run. State the intended payoff/trade-count tradeoff and
  why you expect it to survive costs.
* **Every filter must earn its place.** If a family is true for >70% or <30% of bars, justify
  it explicitly or remove it. No 50/50 coin-flip families as "independence theatre".
* **Costs must be a design input.** Round trip is 15 bps. State the minimum edge per trade
  your design needs and show the trade frequency is compatible with it.
* **At least one candidate must be genuinely different in structure**, not a re-parameterised
  version of cohort 1 — e.g. regime-switching between trend and mean-reversion, volatility-
  targeted position sizing, or a funding-aware carry/fade design.
* **Minimum trade count**: each candidate must produce ≥100 out-of-sample validation trades
  per symbol, or state explicitly that it cannot and why. Low trade counts were a stated
  weakness of cohort 1 (39–171).

## Hard rules

* **Do not modify** `src/strategy/candidates/__init__.py`, `base.py`, `trend_breakout.py`,
  `mean_reversion.py`, `vol_breakout.py`, `lab.py`, `sweep.py`, `series.py`, `barwise.py`,
  `costs.py`, `splits.py`, or `backtest.py`. Read and reuse them; put new code in `v2/`.
  If a shared helper is genuinely broken, stop and raise a gate — do not edit it.
* Do **not** touch `src/backtest/**` (Spec I owns it), `src/data/**`, `candidates/`, `docs/**`,
  `analysis/specs/**`.
* **The sealed test slice (`2025-07-01..2026-10-01`) must not be read.** Train and validation
  only. Score validation **once** per candidate. Do not iterate against validation.
* Do not tune toward a win-rate number. The target is the compound gate: expectancy > 0 after
  costs, PF ≥ 1.3, payoff ≥ 0.8, maxDD ≤ 20%, Calmar ≥ 0.5.
* Report losers honestly. A negative result is a finding.

## Ownership

You own exactly: `src/strategy/candidates/v2/**`, `tests/strategy/test_v2_*.py`,
`analysis/phase3b-redesign.md`.

## Observable acceptance

* `tests/strategy/test_v2_*.py` passes; paste command and counts.
* Vectorized-vs-bar-by-bar equality proven on real `data/history` train data for every new
  candidate, with a test that fails when the two disagree.
* Lookahead invariance test for every new candidate, demonstrated failing on a broken variant.
* `analysis/phase3b-redesign.md` contains:
  1. A `## Design rationale` section mapping each design decision to a specific cohort-1
     failure mode.
  2. The candidate table: `Candidate | Signal families | Params (train) | Train metrics |
     Validation metrics`, with **payoff ratio and trade count** explicit.
  3. Per-family fire frequency with the >70% / <30% justifications.
  4. A `## Honest assessment` section stating whether each candidate would plausibly pass
     GATE-3, and which criterion is most at risk.
  5. Explicit statement: "the sealed test slice was not read".
* Write `analysis/phase3b-redesign.md` incrementally — headings first, then rewrite per
  candidate.
* End with `worker_done --outcome succeeded --report-path analysis/phase3b-redesign.md`.
