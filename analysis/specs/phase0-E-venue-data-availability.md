# Spec E — Venue & Market Data Availability Audit

**Assigned to:** hermes worker. **Parallel with Specs A–D, no file overlap.**

**Target**
The public REST/WS APIs of the candidate crypto venues:
`Binance`, `Bybit`, `OKX`, `Coinbase`, `Kraken`, `Hyperliquid`, `dYdX`.

**Change**
Produce `analysis/phase0-E-venue-data-availability.md`: an empirical audit of what
market data each venue actually exposes, and how much of it we can rely on for the
data pipeline (Phase 2) and the paper/live phases.

For each venue, empirically verify — by calling the public endpoints — the following:

1. **OHLCV klines**: the exact REST path, the maximum bars per request, the maximum
   limit and the maximum lookback, and the response schema (field names, timestamp
   unit, whether the last bar is incomplete).
2. **Funding rate**: the endpoint, the history depth, and the funding interval.
3. **Open interest**: whether it exists, the endpoint, and the history depth.
4. **Mark price / index price**: whether they are separately available, and whether a
   perpetual contract's PnL must be computed from them.
5. **WebSocket channels**: the channel names for klines, trades, and order book, and
   the update cadence.
6. **Rate limits**: the limit model (fixed per-IP, weight-based, or tier-based), the
   headers that report remaining quota, and the ban behavior on violation.
7. **Testnet availability**: does a testnet exist, at what base URL, and is its market
   data or fee schedule different from production?
8. **Minimal API key scope**: the smallest permission set that supports read-only
   market data plus (separately) trading. State exactly which permissions trading
   requires and confirm that withdrawals can be disabled.

**Constraints**
- **Read-only.** Only `GET`/public market-data endpoints. **No order placement, no
  account mutation, no withdrawal, no API-key creation.** If a request would mutate
  state, do not make it.
- **Do not use API keys for the market-data calls** — public endpoints only. If you
  find that a documented endpoint needs a key, use the venue's *public* key or
  report it as requiring a key rather than using a real one.
- **Record the actual call.** For every claim, record the exact URL called, the HTTP
  status, and the timestamp (UTC). A claim without a recorded call is a `HYPOTHESIS:`.
- **Do not fabricate a response shape.** If an endpoint is unreachable, rate-limited,
  or geo-blocked from this host, **say so and report it as a finding** — that is
  valuable information for Phase 2, and it must never be papered over with a guess.
- Note the venue's ToS constraints on data redistribution if visible.
- Do not analyze the candidate repositories — Specs A–D own that. This spec is about
  the venues themselves.
- Do not modify anything under `candidates/`.

**Ownership**
You own exactly one file: `analysis/phase0-E-venue-data-availability.md`. You may
create no other file and modify no source. If you need scratch space for raw
responses, use `/tmp` only.

**Observable acceptance**
`analysis/phase0-E-venue-data-availability.md` exists and contains:
1. A table:
   `Venue | Kline endpoint | Max bars/req | Max history | Funding | Open interest | Mark/index | WS channels | Rate-limit model | Testnet | Trading key scope | Withdrawals disableable | Reachability from this host`
2. A `## Recorded calls` appendix: for every venue, the exact URL, method, status
   code, and UTC timestamp of the calls you made, plus a one-line response shape
   summary. Group by venue.
3. A `## Unreachable or blocked` section listing every endpoint that failed, with the
   failure mode (DNS, TLS, HTTP status, timeout, geo-block). This section may be long
   — a full accounting is the point.
4. A `## Data quirks` section: at least 3 concrete quirks that would break a naive
   pipeline (e.g. incomplete final bar, funding timestamps not aligned to candle
   closes, symbol naming differences, rate-limit counters resetting per endpoint
   family). Each quirk must cite the recorded call that reveals it.
5. A `## Recommendation` naming the best 2 venues for the Phase 2 data pipeline,
   with the single strongest reason for each, and the one disqualifying risk for each.
6. A `## Unknowns` section listing what you could not verify and what it would take
   to verify it.

`worker_done` is sent with `--report-path analysis/phase0-E-venue-data-availability.md`.
