## Spec D — Exchange connectivity & execution infrastructure

**Target**
`candidates/ccxt/`, `candidates/StockSharp/`

**Change**
Produce `analysis/phase0-D-exchange-connectivity.md`: an evaluation of these two as the
**exchange connectivity and order-execution layer**. For each repository answer every
question in *Required questions* below with cited evidence, then assign a verdict of
`backbone` / `supporting-library` / `reject` with a one-sentence reason.

**Constraints**
- `candidates/` is **read-only**. Do not modify, format, or run any tool that writes there.
- Do not `pip install`, do not authenticate to any exchange, do not place any order, do
  not call a public API. This is a static source reading task.
- Every factual claim cites `path:line` relative to the repo root. A claim you cannot
  cite must be labeled `HYPOTHESIS:` in the text.
- `ccxt` is a large generated/uniform codebase — cite the **exchange implementation
  file** for each claim about a specific exchange, not a generic README statement.
- Note the license file and quote the license identifier.
- Do not analyze repositories outside your two.

**Ownership**
You own exactly one file: `analysis/phase0-D-exchange-connectivity.md`. You may create no
other file, modify no source, and touch no other repo.

**Observable acceptance**
- `analysis/phase0-D-exchange-connectivity.md` exists and contains:
  1. A comparison table with columns:
     `Repo | Language | License | Exchange count | Perp support | Order types | WebSocket | Rate limit handling | Testnet support | Verdict`
  2. A `## Required questions` section answering every question below with at least one
     `path:line` citation each.
  3. A `## Evidence` subsection per repository (minimum 5 citations each).
  4. A `## Recommendation` naming the preferred connectivity layer and the single
     strongest reason, plus the one risk that would disqualify it.
  5. A `## Exchange coverage for our intended universe` table: for the exchanges this
     project plausibly targets (Binance, Bybit, OKX, Coinbase, Kraken, Hyperliquid,
     dYdX), mark each as `implemented / partial / absent` with the implementing file
     path as evidence.
- `worker_done` is sent with `--report-path analysis/phase0-D-exchange-connectivity.md`.

**Required questions** (answer all)
1. How many exchanges are implemented, and how is that list maintained? Cite the
   directory or registry.
2. Are **perpetual futures** (swap contracts) supported, and can funding rate and
   mark/index price be fetched? Cite it.
3. What **order types** are supported (market, limit, stop, stop-limit, OCO, reduce-only,
   post-only)? Cite the unified API method names.
4. Is **WebSocket** streaming available, and is it used for order-book/trade updates or
   only for tickers? Cite the streaming module.
5. How are **rate limits** handled — per-exchange limit maps, retry, backoff? Cite the
   mechanism.
6. Is **testnet** support per-exchange, and how is it selected? Cite the configuration
   path.
7. How is a **new or custom exchange** added — is there a base class to subclass, or is
   it codegen? This decides whether we can support a venue the library does not ship.
8. What is the **error/exception model** — typed errors, a generic exception, or raw
   dicts? Cite the exception hierarchy. This determines how much defensive code our
   execution layer needs.
9. What is the **latency and architecture** of order placement — synchronous REST,
   async, batched? Cite the implementation.
10. What is the maintenance posture — release cadence, CI, and whether a stale exchange
    implementation is a realistic risk?
