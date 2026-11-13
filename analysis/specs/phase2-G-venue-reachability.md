# Spec G — Venue reachability & capability probe (owner of one report file)

**Assigned to:** one opencode worker. **Parallel with Spec F, no file overlap.**

**Why this exists.** A previous attempt at this lane failed twice: once when the host app
crashed mid-report, once when the agent over-probed and never wrote the deliverable. The
corrective rules below are mandatory and are the main point of the task.

**Target**
The public REST APIs of: `Binance` (spot + futures), `Bybit`, `OKX`, `Coinbase`,
`Kraken` (spot + futures), `Hyperliquid`, `dYdX`. Only what Phase 2 actually needs.

**Change**
Produce `analysis/phase2-venue-reachability.md` answering, per venue:

1. Is the OHLCV/klines endpoint reachable **from this host right now**? Record the exact URL,
   HTTP status, and UTC timestamp. A 403/451/geo-block is a *finding*, not a failure.
2. Max bars per request, and what happens when you exceed it (clamped? error?).
3. Earliest available bar (how far back history goes).
4. Funding rate: endpoint, history depth, funding interval — or "not available".
5. Rate-limit model, and the response headers that report remaining quota.
6. Testnet base URL, if any.
7. The minimal API key scope for read-only market data, and separately for trading; state
   whether withdrawals can be disabled.

**Hard rules (these exist because this lane failed twice — follow them exactly)**
- **WRITE INCREMENTALLY.** Create `analysis/phase2-venue-reachability.md` **first**, with all
  seven venue headings and `_(pending)_` bodies. After **each** venue, rewrite the file with
  that venue's completed section before probing the next one. Never hold results only in
  memory or in `/tmp`. If you are killed mid-task, the file must still be worth reading.
- **Hard probe budget:** at most **5 HTTP requests per venue**, **35 total**. When the budget
  is exhausted, stop probing and finish the report with what you have.
- **Read-only.** `GET`/public endpoints only. No orders, no account mutation, no key creation.
  No API keys for market-data calls.
- **Do not fabricate.** Anything not backed by a recorded call must be prefixed `HYPOTHESIS:`.
  An unreachable endpoint reported honestly is worth more than a plausible guess.
- Every claim needs a `## Recorded calls` entry: `METHOD URL -> STATUS @ UTC_TIMESTAMP`.
- Do not analyze repositories. Do not modify `candidates/`. Do not touch `src/**`.

**Ownership**
You own exactly one file: `analysis/phase2-venue-reachability.md`. Nothing else.

**Observable acceptance**
- The file exists and is non-empty **before** the probing finishes (incremental writes).
- Contains a table with one row per venue and the columns: `Venue | OHLCV endpoint | Reachable
  (status) | Max bars/req | Earliest bar | Funding | Rate-limit model | Testnet | Read key
  scope | Trading key scope | Withdrawals disableable`.
- A `## Recorded calls` section listing every call made, grouped by venue.
- A `## Blocked / unreachable` section, including the known Binance spot 403 from this host.
- A `## Data quirks` section with at least 3 concrete pipeline-breaking quirks, each tied to a
  recorded call.
- A `## Recommendation` naming the best 2 venues for Phase 2 and the disqualifying risk for each.
- `worker_done` with `--outcome succeeded --report-path analysis/phase2-venue-reachability.md`.
