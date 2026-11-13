# Phase 2 — Market Data Pipeline

**Blocked by:** GATE-1 resolved. **Gates:** creates GATE-2 (human, data provenance).

**Target**
`src/data/` (new package) and `analysis/phase2-data-pipeline.md`.

**Change**
Build a **reproducible, lookahead-proof** market data pipeline for the venues and
instrument types selected in ADR-001, plus a report documenting its provenance.

The pipeline must:
1. Fetch historical OHLCV (+ funding rate, and open interest if available) for the
   selected venues/pairs at a fixed granularity, over a configured date range.
2. Store it in a **local, versioned, self-describing** format (Parquet partitioned by
   `venue/symbol/timeframe`, with a schema version and a manifest).
3. Provide a single `load(symbol, timeframe, start, end, as_of)` API that returns data
   **strictly bounded by `as_of`**, and a `now()`-aware default.
4. Produce a **reproducibility proof**: for a fixed date range, the pipeline must emit a
   checksum manifest, and re-running it must reproduce the same checksums.

**Constraints**
- **No lookahead, ever.** `load()` must be unable to return a bar whose close time is
  after `as_of`. Implement the bound as a filter on the *close time* of the bar, not the
  open time, and document this decision explicitly. Add a unit test that asserts a bar
  closing after `as_of` is absent.
- **Venue reality.** Use the venue's real REST/WS API for the selected venue. Do not use
  a third-party aggregated dataset as the source of truth for the production path.
- **No credentials in the repo.** Read API keys from environment variables only. Add
  `.env` to `.gitignore` and add a test that fails if a key literal appears in tracked
  source.
- **Rate limits and retries** must be implemented with exponential backoff and a
  documented cap. A pipeline that silently drops bars is worse than one that fails.
- **Gap detection is mandatory.** Missing bars must be detected and reported, never
  silently forward-filled. Provide an explicit, opt-in, logged resample/forward-fill
  policy that defaults to *reject*.
- **Data integrity checks** must run on load: monotonic timestamps, no duplicates,
  expected interval, `high >= max(open, close)`, `low <= min(open, close)`, `volume >= 0`.
  Violations raise, not warn.
- **Do not** download more than the configured range. Do not build a data lake. The
  budget for this phase is a small local dataset, not a warehouse.
- **Do not** begin any strategy work in this phase.

**Ownership**
You own `src/data/**` and `analysis/phase2-data-pipeline.md`, and you may add test
files under `tests/data/**`. You may not create `src/strategy/**`,
`src/backtest/**`, or any execution code. You may not modify `candidates/`.

**Observable acceptance**
- `src/data/` is an importable package with the `load()` API above, a typed result
  object, and a documented schema version.
- A test suite exists that **fails if the lookahead bound is removed** — i.e. it is a
  real regression test, not a vacuous one. Demonstrate this by showing the test
  failing against a deliberately broken `load()` and passing against the correct one.
- A test suite exists for the integrity checks and for gap detection.
- A secret-scanning test exists and passes.
- The report `analysis/phase2-data-pipeline.md` states: venue, endpoint used, pairs,
  timeframes, date range, row counts per symbol, gap report, storage format, and the
  **reproducibility checksum manifest** for a fixed range.
- Running the pipeline twice over the same fixed range produces **identical checksums**.
- `worker_done` is sent with `--report-path analysis/phase2-data-pipeline.md`.

**Phase exit criteria (also the GATE-2 evidence)**
- The report names the venue, the endpoint, and the exact date range.
- A reader can reproduce the checksum manifest from the report alone.
- The lookahead regression test is demonstrated failing-then-passing.
- The coordinator then raises GATE-2: *"Approve the data source and provenance (venue=…,
  range=…, checksums=…)? approve | approve-with-changes | reject"*.
