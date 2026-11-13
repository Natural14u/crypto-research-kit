# Spec I2 — Phase 4 closeout + Phase 4b (v2 through the same gate)

**Status:** the reworked harness is accepted in substance. Coordinator independently reproduced
`python3 -m src.backtest.cli`: all numeric fields identical to the committed JSON (only
`generated_at_utc` differs), and the five §A contradictions from the first delivery are resolved.
Three loose ends remain, plus one new job that is now unblocked.

**Do not re-tune strategies. Do not read the sealed test slice.**

---

## Task 1 — Fix the stale test file (blocking)

`tests/backtest/test_harness.py` still calls `disqualification_audit()` with no arguments and
fails with:

```
TypeError: disqualification_audit() missing 3 required positional arguments:
           'candidate', 'series_by_symbol', and 'engine'
```

Rewrite it against the current API and add the coverage that Spec I1 §E required but never
landed:

1. **Sealed-slice guard** — `load_slice("test", ...)` raises `SealedSliceError`.
2. **Monthly bucketing is real** — a synthetic trade set spanning 3 known calendar months must
   produce 3 buckets with the correct per-month trades and expectancies, *not* one
   `"aggregate"` row. This is the regression test for the original fabrication.
3. **Lookahead injection is caught** — build a deliberately leaking candidate (peeks one bar
   ahead) and assert the audit reports `violated`/caught, not `clean`. Then assert the clean
   candidates report clean. This is the regression test that stops §D from silently reverting
   to a hardcoded list.
4. **Funding is actually charged** — `charge_funding=True` vs `False` must produce different
   equity on real `data/history` data.
5. **Purge correctness** — every fold satisfies `train_end + max(embargo, max_holding) <=
   val_start`, and every fold has `val_start >= 2024-01-01`.

Paste the command and counts.

## Task 2 — Remove the superseded root runner (blocking)

`run_phase4.py` still sits at the repo root even though the report's `## Changes made during
this rework` claims it was moved. Delete it; `src/backtest/cli.py` is the only entry point.

## Task 3 — Let the harness evaluate any registry (enabler)

`src/backtest/cli.py` hardcodes `from src.strategy.candidates import CANDIDATES`, so the three
new v2 candidates cannot be judged by the gate. Add selection without breaking reproducibility:

```
python3 -m src.backtest.cli                    # cohort-1, unchanged, byte-identical output
python3 -m src.backtest.cli --registry v2 --out-suffix -v2
python3 -m src.backtest.cli --registry all --out-suffix -all
```

* `--registry {cohort1,v2,all}`, default `cohort1`.
* `--out-suffix` appends to the artifact names so runs do not clobber each other
  (`analysis/phase4_results-v2.json`, etc.).
* The default invocation must still reproduce `analysis/phase4_results.json` exactly
  (only `generated_at_utc` may differ). Prove it.

## Task 4 — Phase 4b: judge the v2 candidates

Run the same compound gate over `src/strategy/candidates/v2/**` (read it, never edit it) and
write:

* `analysis/phase4b-v2-evaluation.md` (rendered from JSON, same sections as Phase 4)
* `analysis/phase4b_results.json`, `analysis/phase4b_audit.json`

The three candidates are `regime-switch`, `asym-trend`, `funding-fade`. Their Phase-3b
validation numbers (from `analysis/phase3b-redesign.md`) are **single-split** figures; your job
is to test whether they survive the full gate — folds, Monte Carlo, ±20% stability, 2× cost,
monthly consistency, regimes, §D audit.

Expect mostly FAIL again. `asym-trend` is the interesting one: it achieves the design goal on
payoff (1.80/1.88) with validation expectancy roughly flat (+0.03% BTC / −0.03% ETH) and maxDD
20.6%. Report the measured value that decides it. If it fails only narrowly, say exactly which
criterion and by how much — that is the most useful output of this task.

## Task 5 — Update the Phase 4 report header

`analysis/phase4-backtest-robustness.md` currently says "Spec I" and does not mention that the
first delivery was rejected and reworked. Correct the header so the audit trail is honest:
first delivery rejected (report contradicted its own artifacts; three sections fabricated),
reworked, coordinator-reproduced.

## Rules

* Own exactly: `src/backtest/**`, `tests/backtest/**`, `analysis/phase4*`.
* Do **not** modify `src/strategy/**` — including `src/strategy/candidates/v2/**`. Read-only.
* Do **not** read the sealed test slice.
* Every number in every table rendered from JSON. Anything uncomputed reads **not computed**.
* End with `worker_done --outcome succeeded --report-path analysis/phase4b-v2-evaluation.md`.
