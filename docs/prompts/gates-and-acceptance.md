# Gates and Acceptance Criteria

A **gate** is a decision point that blocks the next phase until it is resolved. Gates are
implemented in Orca with `orchestration gate-create` / `gate-resolve` and are surfaced to
the human operator.

Two kinds of gate:

- **Human gate** (`GATE-1`, `GATE-2`, `GATE-4`, `GATE-5`) — requires an explicit decision
  from the user. Never auto-resolved by an agent.
- **Machine gate** (`GATE-3`) — a numeric criterion a worker can evaluate and prove from
  artifacts. Auto-resolvable, but the artifacts must exist and be reproducible.

---

## The performance target, stated honestly

The project target is **≥65% win rate**. Taken alone that number is a trap, and a
team optimizing only for it will produce something that loses money while looking
successful on paper. The classic construction: take a tiny profit per trade, accept a
rare catastrophic loss, and the win rate goes to 90% while expectancy is negative.

So win rate is scored **only as one term of a compound criterion**. A candidate strategy
passes only if **all** of the following hold on the **out-of-sample** set:

### A. Statistical power
- **≥ 200 trades** in the out-of-sample window. Below 200, a 65% win rate is
  statistically indistinguishable from a coin flip (95% CI on 200 trades at 65% is
  roughly ±6.7 points, and on 50 trades it is roughly ±13).
- The out-of-sample window must span **at least two distinct market regimes** (e.g. a
  trending regime and a choppy/range-bound regime). One regime is a curve fit.

### B. Edge quality
- **Expectancy per trade > 0** (mean PnL per trade, after fees, slippage, and funding).
- **Profit factor ≥ 1.3** (gross profit / gross loss).
- **Payoff ratio ≥ 0.8** (average win / average loss). This is the term that stops the
  "many tiny wins, one big loss" construction — with a 65% win rate you can afford an
  average loss of 1.25× the average win, but no worse.
- **Maximum drawdown ≤ 20%** of equity, and **Calmar ratio ≥ 0.5**.

### C. Robustness (this is where overfit dies)
- **Walk-forward, not a single split.** Purged walk-forward with an embargo. A single
  train/test split is not evidence.
- **Monte Carlo resilience:** ≥ **95%** of resampled trade sequences remain profitable
  (bootstrap the trade sequence, recompute max drawdown, report the distribution).
- **Parameter stability:** the profitable region must not be a knife-edge. At least
  **80%** of a ±20% perturbation grid around the chosen parameters must remain
  profitable. A single sharp peak is an overfit.
- **Fee/slippage stress:** the strategy must remain profitable at **2×** the modeled
  fees and slippage. If it dies at 2×, it is a fee artifact.
- **Data-slice consistency:** positive expectancy in **≥70%** of monthly out-of-sample
  slices, not concentrated in one good month.

### D. Prohibited shortcuts
The following disqualify a result outright, regardless of how good the numbers look:
- Any lookahead, survivorship bias, or use of data timestamped after the decision time.
- Parameters chosen on the evaluation set.
- A result produced by a single pair or a single coin that is not representative.
- A backtest that omits funding for perpetual contracts while trading perps.
- A win rate produced by a strategy that can exit at an unrealized mark without a
  fill model.

### Reporting format
Every strategy report must state, in one table, for **in-sample** and **out-of-sample**
separately:

`Trades | Win rate | Expectancy | Profit factor | Payoff | Max DD | Sharpe | Calmar | MC profitability % | 2× fee profitable | Verdict`

---

## Gate definitions

### GATE-1 — Architecture decision (human)
**Blocks:** Phase 2 onward.
**Question:** Approve the chosen backbone for execution, research, decision, and
connectivity, from the Phase 0 matrix and Phase 1 decision record.
**Evidence required:** the four Phase 0 reports, the Phase 1 architecture decision
record, and the final architecture diagram.
**Resolution options:** `approve`, `approve-with-changes`, `reject`.

### GATE-2 — Data provenance (human)
**Blocks:** any backtest whose result depends on it.
**Question:** Approve the market data source and its provenance (venue, coverage,
storage, refresh cadence, and the reproducibility of a historical snapshot).
**Why human:** data provenance determines whether every later number is real.
**Resolution options:** `approve`, `approve-with-changes`, `reject`.

### GATE-3 — Robustness criteria (machine)
**Blocks:** Phase 5.
**Criterion:** the compound criteria in sections A–D above, all satisfied on the
out-of-sample set, proven by artifacts in `analysis/`.
**Auto-resolution:** a worker may resolve this gate **only** by producing the table in
the reporting format plus the Monte Carlo, parameter-stability, and fee-stress artifacts.
A claim without artifacts does not resolve it.

### GATE-4 — Paper results confirm backtest (human)
**Blocks:** Phase 6.
**Question:** Approve moving from paper trading to live trading, given the paper
results.
**Evidence required:** paper-trading report comparing realized paper metrics to
backtest metrics for the same period. A material divergence (expectancy sign flip, or
>30% relative gap in expectancy) blocks the gate until explained.
**Resolution options:** `approve`, `approve-with-changes`, `reject`.

### GATE-5 — Live trading authorization (human, capital-bearing)
**Blocks:** placing any real order.
**Question:** Authorize live trading with real funds at a stated size and stated
venue.
**Why human:** this is the only gate where a mistake costs money.
**Resolution options:** `approve-small`, `approve`, `reject`.
**Required on approval:** maximum position size, maximum daily loss, maximum
drawdown at which trading halts, and the kill-switch owner must all be stated in the
resolution text before the gate is considered satisfied.

---

## Phase exit criteria

| Phase | Exits when |
|---|---|
| 0 | Four reports exist, each with the required table, citations, and a recommendation |
| 1 | Architecture decision record exists and GATE-1 is resolved `approve*` |
| 2 | Data pipeline reproduces a known checksum for a fixed date range; GATE-2 resolved |
| 3 | ≥3 distinct candidate strategies exist, each with a walk-forward report |
| 4 | GATE-3 resolved — compound criteria met on out-of-sample |
| 5 | Paper run ≥ 30 days; GATE-4 resolved |
| 6 | Live run continues to satisfy the criteria over a rolling window; GATE-5 resolved |
