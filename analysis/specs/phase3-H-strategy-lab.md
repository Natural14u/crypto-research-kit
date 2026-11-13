# Spec H — Phase 3 strategy lab (owner of `src/strategy/**`)

**Assigned to:** one opencode worker.
**Read first:** `docs/prompts/phase3-strategy-lab.md` (source of truth),
`analysis/phase2b-history-dataset.md` (dataset + split), `docs/decisions/ADR-001-stack-selection.md`.

## Data you must use

`data/history` — Bybit v5 linear USDT perpetuals, 1h, `2020-04-01..2026-10-01`.
BTCUSDT has 56,976 bars and 0 gaps. **ETHUSDT has a leading gap: no data before
2021-03-15T03:00Z.** Never forward-fill it.

Read through the existing API only:

```python
from src.data import load
md = load(symbol="BTCUSDT", timeframe="1h", start=..., end=..., as_of=...,
          data_root="data/history")
```

## Fixed split — do not invent your own

| Slice | Range |
|---|---|
| **Train** | `2021-06-01T00:00:00Z` .. `2023-12-31T23:00:00Z` |
| **Validation** | `2024-01-01T00:00:00Z` .. `2025-06-30T23:00:00Z` |
| **Test (SEALED)** | `2025-07-01T00:00:00Z` .. `2026-10-01T00:00:00Z` |

* The equal-priority target is the **compound gate** in `docs/prompts/gates-and-acceptance.md`.
  A ≥65% win rate is **not** a standalone objective; do not tune toward it directly.
* Write the boundaries to a machine-readable file that Phase 4 can read, e.g.
  `analysis/phase3-splits.json`.
* **You must not read the sealed test slice.** Enforce it in code: a helper that raises if
  asked for a range overlapping the test window, and a test proving it raises.

## What to build

`src/strategy/**` plus `analysis/phase3-strategy-lab.md`, tests under `tests/strategy/**`.

1. **≥3 structurally different candidates**, each composed of **≥3 independent signal
   families declared in code** (trend, momentum, volatility regime, volume, mean
   reversion, ...). Suggested shapes: trend/breakout, mean-reversion, volatility-breakout.
   A single-indicator strategy in disguise is a failure.
2. For **each** candidate provide both:
   * a **vectorized** research function, and
   * a **bar-by-bar stateful** implementation,
   and prove they emit **identical** signals on real Phase 2/2b data. This equality test is
   a hard requirement.
3. **No lookahead by construction**: signals for bar *i* use data only up to the close of
   *i*, and are acted on at *i+1*. Prove it with a test that perturbs future bars and
   asserts past signals are unchanged — and demonstrate that test failing against a
   deliberately broken implementation.
4. **Costs parameterized** at strategy level (fee bps, slippage bps, funding handling).
   Defaults must come from Bybit in ADR-001; state the values you used.
5. **One small train-only sweep per candidate.** No exhaustive search — that belongs to
   Phase 4. Report grid size and selection rule.

## Hard rules

* Do **not** read, load, or score the sealed test slice. There is a paywalled gate before
  that and Phase 4 owns it.
* Do **not** modify `src/data/**`. If the pipeline is wrong, stop and raise a gate.
* Do **not** create `src/execution/**`, place orders, or call authenticated endpoints.
* Do not touch `candidates/`, `analysis/specs/**`, or `docs/**`.
* Report metrics honestly, including losers. A candidate that fails is a *result*, not a
  thing to hide. Do not report validation metrics as if they were test metrics.

## Ownership

You own exactly: `src/strategy/**`, `tests/strategy/**`, `analysis/phase3-strategy-lab.md`,
`analysis/phase3-splits.json`. Nothing else.

## Observable acceptance

* `tests/strategy/` passes; paste the command and counts.
* Vectorized-vs-bar-by-bar equality test passes on real `data/history` data, and is shown
  **failing** when the two implementations are made to disagree.
* Lookahead test passes and is shown **failing** against a broken implementation.
* The sealed-test guard raises when asked for the test window, and a test proves it.
* Report contains: the candidate table (`Candidate | Signal families | Params (train) |
  Train metrics | Validation metrics`); per candidate the entry rule, exit rule, sizing
  rule and regime filter in plain language **and** the code location; a
  `## Train/validation/test split` section; and a `## Which signals actually fire` section
  with per-family fire frequency and a dead-weight observation (<5% of bars).
* State explicitly: "the test slice was not read".
* `worker_done --outcome succeeded --report-path analysis/phase3-strategy-lab.md`.

## Reporting

Incremental writes are mandatory: create `analysis/phase3-strategy-lab.md` with all
section headings and `_(pending)_` bodies **before** writing any strategy, and rewrite it
after each candidate. If you are killed mid-task the file must still be worth reading.
