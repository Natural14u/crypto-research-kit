# Phase 5 — Paper Trading

**Blocked by:** GATE-3 resolved (a candidate strategy has PASSed). **Gates:** produces
GATE-4 (human).

**Target**
`src/execution/**` (new package) and `analysis/phase5-paper-trading.md`.

**Change**
Implement the **execution engine** and run the PASSing strategy in **paper mode** against
a real venue's live market data, in real time, with a real clock.

Paper mode must be one of two things, and the report must state which:
- **Exchange testnet** — orders go to the venue's testnet. Highest fidelity, but many
  venues have thin testnet liquidity and different fee schedules.
- **Live market data + simulated fills** — real market data from the live venue, but
  orders are filled by a local simulation using the real order book. Lower fidelity on
  fills, but real market data and real clock.

The engine must implement: order placement (limit and market), a **fill model**, a
**position state machine**, **position sizing** from the strategy, **stop-loss and
take-profit** handling, and a **kill switch**.

**Constraints**
- **NO REAL ORDERS.** Real money must be impossible to place from this phase. Enforce
  this in code with an explicit venue flag that must be set to `paper` and a test that
  asserts a real-order call raises when the venue is in paper mode. This is a hard
  safety requirement; do not implement a "just in case" live path.
- **No API keys that can trade** in this phase. If a key is needed for market data, use
  a read-only key. Document the key's permissions.
- **The fill model must be conservative**, not optimistic. A limit fill requires the
  price to trade through the limit, not merely touch it. Include at minimum: fee,
  slippage, and a partial-fill probability model. State every assumption in the report.
- **Every order must be recorded** with a full audit trail: decision, size, price,
  reason, fill, PnL. Write to an append-only log (JSONL) plus a SQLite/Parquet summary.
- **Risk limits are enforced in code, not by convention**: max position size, max
  daily loss, max drawdown halt, max open positions, and a cooldown after a loss streak.
  When a limit trips, the engine halts and alerts — it does not resize silently.
- **Reconciliation**: compare the engine's internal position against the venue's
  reported position at least hourly, and on every order. Any mismatch is an alert, and
  the run continues only with an explicit, logged decision.
- **The strategy must run from the Phase 4 signal interface** — no reimplementation of
  the strategy logic inside the execution engine. If you find yourself copying indicator
  code into `src/execution/`, the boundary is wrong; stop and report it.
- **Idempotence and crash safety**: on restart, the engine must recover its position
  state and not double-place orders. Test this.
- Do not touch `candidates/`.

**Ownership**
You own `src/execution/**`, `analysis/phase5-paper-trading.md`, and
`tests/execution/**`. You may read `src/data/**`, `src/strategy/**`, `src/backtest/**`.
You may not modify them.

**Observable acceptance**
- `src/execution/` implements the engine with the safety limits above.
- A test asserts that a real-order attempt **raises** in paper mode, and a second test
  asserts the kill switch and each risk limit trip. These are real regression tests —
  show them failing against a broken implementation.
- A crash-recovery test exists: kill the process mid-run, restart, assert no duplicate
  orders and correct position state.
- `analysis/phase5-paper-trading.md` contains:
  1. `## Mode` — paper mode type (testnet or live-data + simulated fills) and why.
  2. `## Venue and permissions` — venue, key permissions, rate limits encountered.
  3. `## Fill model` — every assumption, stated as an assumption.
  4. `## Risk limits` — the configured values and the code path that enforces each.
  5. `## Run log` — start time, end time, uptime, orders placed/filled/rejected, and
     the realized metrics.
  6. `## Realized vs backtest` — the **required comparison table**:
     `Metric | Backtest (OOS) | Paper (realized) | Gap | Within tolerance?`
     covering win rate, expectancy, profit factor, trade count, and payoff. A sign flip
     in expectancy or a >30% relative gap in expectancy is a **material divergence** and
     must be explained in a `## Divergence analysis` section before GATE-4 can be
     considered.
  7. `## Operational issues` — every alert, halt, reconciliation mismatch, and outage,
     with the resolution.
- The run must cover **at least 30 calendar days** before GATE-4 is raised. If the run
  cannot complete in this phase, report the partial run honestly and say the gate is
  not ready.
- `worker_done` is sent with `--report-path analysis/phase5-paper-trading.md`.

**GATE-4 (human)**
The coordinator raises GATE-4: *"Paper results confirm backtest (expectancy gap=…%,
sign flip=yes/no). Approve live trading? approve | approve-with-changes | reject"*.
