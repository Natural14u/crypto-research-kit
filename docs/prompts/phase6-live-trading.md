# Phase 6 — Live Trading

**Blocked by:** GATE-4 resolved. **Gates:** creates GATE-5 (human, capital-bearing).

**Target**
`src/live/**` (new package), `analysis/phase6-live-trading.md`, and
`runbooks/live-runbook.md`.

**Change**
Enable **real order transmission** on the selected venue, at a size the human
authorizes, behind the kill switches and reconciliation machinery built in Phase 5.

Live mode must:
1. Reuse the Phase 5 engine and state machine **unchanged** except for the venue
   transport. The live path must be the same code path as the paper path — if the live
   mode needs a separate branch, that is a design defect to be reported, not hidden.
2. Use **real credentials** read from the environment only, with a documented key
   permission scope (trade-only, withdrawals disabled).
3. Enforce the Phase 5 kill switches **before every order**, and additionally enforce a
   **daily loss cap** that halts trading for the rest of the session, and a **max
   drawdown** that halts trading and escalates to the human.
4. Provide a **single-command emergency stop** that cancels all open orders, flattens
   positions if configured to, and writes a terminal state to the journal. It must work
   even if the main loop is wedged.
5. Emit **alerts** (a channel chosen in ADR-001) on: order rejected, kill switch
   tripped, reconciliation mismatch, engine error, daily loss cap hit, drawdown limit
   hit, and heartbeat loss.
6. Log everything to the same append-only journal format as Phase 5, plus a separate
   immutable **audit log** that cannot be edited by the strategy code.

**Constraints**
- **Capital-bearing.** This phase may not start without GATE-5 resolved `approve` or
  `approve-small`, and the resolution must state: max position size, max daily loss,
  drawdown limit that halts, and the kill-switch owner. A resolution missing any of
  those is **not sufficient** — raise it back to the human.
- **Small size first.** Unless the human explicitly authorizes more, live trading
  starts at the **minimum** size that produces a measurable signal, and the report must
  state the size used and the reasoning.
- **No strategy changes in this phase.** If the strategy needs a change, that is a new
  Phase 3/4 cycle. A live strategy is frozen for the duration.
- **No withdrawals, ever.** The code must not contain a withdrawal capability, and a
  test must assert that the order-type allowlist excludes withdrawal-like operations.
- **No auto-scaling.** Position size is fixed by configuration at start. A strategy
  that wants to scale capital does it in a later, separately-gated phase.
- Every live action must be reproducible from the audit log.
- Do not touch `candidates/`.

**Ownership**
You own `src/live/**`, `runbooks/live-runbook.md`, and `analysis/phase6-live-trading.md`.
You may read every other `src/` package. **You may not modify `src/strategy/**`,
`src/data/**`, `src/backtest/**`, or `src/execution/**`** — a live run is frozen; a
change requires a new Phase 3/4 cycle and a new GATE-3.

**Observable acceptance**
- `src/live/` reuses the Phase 5 engine with no forked logic; a test asserts that the
  paper and live paths instantiate the same engine class.
- An **emergency-stop test** exists: given an engine with open orders and a wedged
  loop, the stop command cancels and records the terminal state.
- A **withdrawal-guard test** exists and passes.
- A **daily-loss-cap test** exists: the engine refuses to trade after the cap is hit.
- A **drawdown-halt test** exists.
- `runbooks/live-runbook.md` contains: start command, stop command, emergency-stop
  command, how to confirm the engine is alive, how to confirm the kill switch works,
  the alert channels, the escalation path, and a **credential rotation procedure**.
- `analysis/phase6-live-trading.md` reports, per session: `Trades | Win rate |
  Expectancy | Realized fees | Funding paid | Slippage realized vs modeled | Max DD |
  Reconciles | Kill-switch activations | Alerts fired` plus a `## Backtest vs live`
  comparison.
- `worker_done` is sent with `--report-path analysis/phase6-live-trading.md`.

**Stopping condition**
Live trading continues only while the rolling-window metrics still satisfy the Phase 4
criteria. If a rolling 30-day window fails any criterion, the run halts, the failure
is reported, and the strategy returns to Phase 3 for a new cycle. Failing the
criteria is a normal, expected outcome of this project — it is the reason the gates
exist.
