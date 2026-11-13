# Phase 3 — Strategy Lab

**Blocked by:** Phase 2 exit criteria met. **Gates:** none of its own (Phase 4 gates).

**Target**
`src/strategy/**` (new package) and `analysis/phase3-strategy-lab.md`.

**Change**
Build a **strategy lab**: a small, well-factored set of candidate strategies, each
combining multiple indicators, plus a comparison harness that scores every candidate
under the Phase 2 data contract.

A candidate strategy must be composed of **at least three independent signal sources**
(e.g. trend + momentum + volatility-regime filter + volume confirmation), because the
project goal is a *combination* of strategies and indicators, and single-indicator
systems are the usual source of the 60%→65% illusion. Each candidate must declare, in
code, which indicator family each signal comes from, so the comparison report can show
that the winning strategy is not a disguised single indicator.

Deliver **at least 3 structurally different** candidates, for example:
- A trend-following candidate (e.g. moving-average/Donchian regime + breakout entry).
- A mean-reverting candidate (e.g. z-score deviation + volatility-normalized entry,
  regime-gated to range-bound periods).
- A volatility-breakout candidate (e.g. ATR expansion + volume confirmation).

**Constraints**
- **The lab is for research, not production.** Strategies must be **vectorized** enough
  to sweep parameters in reasonable time, but must also be runnable bar-by-bar later by
  the execution engine. Provide both: a vectorized research function and a bar-by-bar
  stateful interface, and prove they produce **identical** signals on the same data.
  This equality test is a hard requirement — it is the main source of backtest/live
  divergence if it is wrong.
- **No parameter fitting on the evaluation data.** Split data into train/validation/test
  *before* writing any strategy. Only the train slice may be used to choose parameters.
  Record the split boundaries in a file that the Phase 4 worker can read.
- **No lookahead.** Signal for bar *i* may only use data up to the close of bar *i*, and
  may only be acted on at bar *i+1*. This must be enforced by construction (compute
  signals from a shifted series) and proven by a test.
- **Costs must be parameterized** at the strategy level (fee bps, slippage bps, funding
  handling) so Phase 4 can stress them. Defaults come from the ADR-001 venue.
- **No tuning loops that search for a winner.** Do not run an exhaustive parameter
  search in this phase. One small, documented, train-slice-only sweep per candidate is
  acceptable; anything larger belongs to Phase 4's robustness work and is out of scope.
- **Do not** implement live execution, API calls, or order management.
- Do not touch `candidates/`.

**Ownership**
You own `src/strategy/**`, `analysis/phase3-strategy-lab.md`, and test files under
`tests/strategy/**`. You may read `src/data/**`. You may not modify `src/data/**`
(raise a gate instead), and you may not create `src/execution/**`.

**Observable acceptance**
- `src/strategy/` contains at least 3 candidate strategies, each with a documented
  indicator composition (≥3 independent families) declared in code.
- A **vectorized-vs-bar-by-bar equivalence test** exists and passes on real data from
  the Phase 2 pipeline. Show the test failing if the two implementations disagree.
- A **lookahead test** exists: perturbing future bars must not change past signals.
  Demonstrate it failing against a deliberately broken implementation.
- `analysis/phase3-strategy-lab.md` contains:
  1. A table: `Candidate | Signal families | Params (train slice) | Train metrics | Validation metrics`.
  2. For each candidate: the entry rule, the exit rule, the position-sizing rule, and
     the regime filter — each in plain language and in the exact code location.
  3. A `## Train/validation/test split` section with explicit date boundaries.
  4. A `## Which signals actually fire` section: the frequency of each signal family
     and an observation on whether some families are dead weight (fires <5% of bars).
- **The test slice must not have been read** by this phase. State in the report which
  slice you used and confirm the test slice boundaries were respected.
- `worker_done` is sent with `--report-path analysis/phase3-strategy-lab.md`.
