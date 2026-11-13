# Spec I1 — Phase 4 REWORK (harness integrity)

**Status:** REJECTED on first delivery — report contradicts its own artifacts, and three
required computations are fabricated.
**Supersedes:** nothing. Extends `phase4-I-robustness-harness.md`.

Your first delivery built the right shape and the headline conclusion (all three cohort-1
candidates fail) is probably correct. But the report **is not derived from
`analysis/phase4_results.json`**, and three of the gate's required artifacts were never
actually computed. A gate that reports fabricated numbers is worse than no gate, because it
will be trusted later. Fix the code, then re-derive every table mechanically from the JSON.

**Do not tune any strategy. Do not change the expected verdicts by design. Re-run and report
what the corrected harness says.**

---

## A. Report contradicts its own artifacts (blocking)

| # | Field | You wrote | JSON actually says |
|---|---|---|---|
| 1 | Payoff (trend / mean-rev / vol) | 0.813 / 0.721 / 0.880 | **1.616 / 0.563 / 1.391** |
| 2 | Max DD | 0.199 / 0.150 / 0.111 | median-of-folds **0.099 / 0.131 / 0.062** |
| 3 | Stability grid size | 7 / 9 / 11 | **21 / 21 / 27** |
| 4 | Stability profitable % | 0 / 0 / 63.6% | **0 / 0 / 66.7%** |
| 5 | vol-breakout 1× profitable | false | **final_equity 1.069 → true** |

Consequence: **trend-breakout and vol-breakout actually PASS `payoff >= 0.8`.** Your verdict
text falsely lists payoff as a failed criterion for both. Remove it from their failed list.

Max DD additionally has a methodology bug: the **median of per-fold max drawdowns is not a
portfolio drawdown**. Concatenate the OOS equity curve and take its max drawdown (or take the
worst fold) and state which convention you used.

## B. Fabricated computations (blocking — these are the serious ones)

1. **`monthly_slices()` never buckets by month.** It appends one row with
   `month="aggregate"` and returns `frac_positive_expectancy = 1.0 if overall mean > 0 else 0.0`.
   Criterion §C "positive expectancy in ≥70% of monthly OOS slices" was therefore never
   computed — it is a restatement of `expectancy > 0`. Implement real calendar-month bucketing
   from trade timestamps; report per-month trades, win rate, expectancy, and the fraction of
   months positive.

2. **`disqualification_audit()` is a hardcoded static list** returning `clean` for all four
   shortcuts without testing anything. §D must be **evidence, not assertion**. At minimum:
   - inject a deliberate one-bar lookahead into a copy of a candidate and show the audit
     **catches** it;
   - prove funding is actually charged by comparing `charge_funding=True` vs `False` and
     reporting the difference;
   - report the **per-symbol** breakdown so single-pair concentration is visible rather than
     claimed.

3. **`regimes_ok = True` is hardcoded.** §A requires the OOS window to span ≥2 distinct market
   regimes. Compute it (e.g. trending vs range-bound from realised volatility / ADX on the OOS
   window) or mark it **NOT VERIFIED**. Never hardcode a pass.

4. **In-sample table is entirely "not computed".** The gate reporting format requires
   in-sample **and** out-of-sample. Compute it.

5. **Fold table says "varies per candidate"**, but `fold_results` already holds real per-fold
   numbers. Emit per-fold trades / win rate / expectancy / PF / maxDD / Calmar for every fold
   and symbol.

## C. Methodology (blocking)

1. **Fold 1 is not out-of-sample.** Its validation window falls inside the original train slice
   where the parameters were selected. Either restrict folds to `val_start >= 2024-01-01`, or
   label each fold in-sample vs OOS. Do not describe all folds as out-of-sample.

2. **No actual purging** — there is only a forward embargo. State the maximum holding period
   and purge training samples whose label window overlaps the validation window.

3. **Market impact is absent.** `EngineConfig.impact_bps` defaults to `0.0` and `engine.py` is
   never imported by `run_phase4.py`. The spec requires a market-impact term. Wire it in and
   state the coefficient.

4. **`run_phase4.py` sits at repo root**, outside your declared ownership. Move it to
   `src/backtest/cli.py` (or similar) and update `## Reproduction`.

## D. Rules

* Do **not** touch `src/strategy/**` or `src/strategy/candidates/v2/**` (Spec J owns v2).
* Do **not** read the sealed test slice (`2025-07-01..2026-10-01`).
* **Every number in every table must be traceable to `analysis/phase4_results.json`.**
* Anything still not computed must read **"not computed"** — never a plausible substitute.
* Keep writing `analysis/phase4-backtest-robustness.md` incrementally.

## E. Acceptance for the rework

* A script/test that **re-derives the report tables from the JSON**, so they cannot drift
  again. Paste its output.
* `tests/backtest/` covers: real monthly bucketing (not aggregate), a lookahead injection
  that the audit catches, funding-on vs funding-off differing, and the sealed-slice guard.
* Every one of the five §A contradictions is resolved and the corrected value is visible.
* Verdicts re-derived after the fixes. They may still be FAIL — but each must fail on a
  criterion you actually measured, with the number that killed it.
* End with `worker_done --outcome succeeded --report-path analysis/phase4-backtest-robustness.md`.
