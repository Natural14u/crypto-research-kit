# Spec F — Phase 2 market data pipeline (owner of `src/data/**`)

**Assigned to:** one opencode worker. **Parallel with Spec G, no file overlap.**

Read `docs/prompts/phase2-data-pipeline.md` and execute it verbatim. It is the source of
truth for this task; the summary below is only to fix ownership boundaries.

**Target**
- New package `src/data/`
- Tests under `tests/data/`
- Report `analysis/phase2-data-pipeline.md`

**Change**
Build a reproducible, lookahead-proof market data pipeline for the instrument set chosen in
`docs/decisions/ADR-001-stack-selection.md` (single spine: freqtrade; crypto perpetual
futures). Deliver:

1. Historical OHLCV (+ funding rate where the venue provides it) ingestion at a fixed
   granularity over a configured, small date range.
2. Local, versioned, self-describing storage: Parquet partitioned by `venue/symbol/timeframe`,
   with an explicit `schema_version` and a manifest.
3. A single API `load(symbol, timeframe, start, end, as_of)` that returns data **strictly
   bounded by `as_of`**, plus a `now()`-aware default. The bound must filter on the bar's
   **close time**, not its open time, and that decision must be documented in a comment.
4. A reproducibility proof: a checksum manifest over a fixed range, and a test that
   re-running the pipeline reproduces identical checksums.

**Constraints (non-negotiable)**
- **Lookahead:** `load()` must be structurally unable to return a bar whose close time is
  after `as_of`. Include a regression test that **fails if the bound is removed** — and
  demonstrate failing-then-passing against a deliberately broken `load()`.
- **Venue reality:** use the venue's real public REST endpoint. Before building, probe
  reachability and record the result; if the primary venue is blocked from this host
  (Binance spot klines returned HTTP 403 here), fall back to a reachable venue and say so
  explicitly in the report. Do not fake data.
- **No credentials in the repo.** Env vars only. `.env` in `.gitignore`. Add a test that
  fails if a key-like literal appears in tracked source.
- **Retries:** exponential backoff with a documented cap. Silently dropped bars are a bug.
- **Gap detection is mandatory.** Report gaps; never silently forward-fill. Any
  resample/forward-fill policy must be opt-in, logged, and default to *reject*.
- **Integrity checks on load:** monotonic timestamps, no duplicates, expected interval,
  `high >= max(open, close)`, `low <= min(open, close)`, `volume >= 0`. Violations **raise**.
- Do **not** download more than the configured range. Small local dataset, not a data lake.
- Do **not** start strategy or backtest work. You may not create `src/strategy/**`,
  `src/backtest/**`, or execution code. Do not modify `candidates/`.

**Ownership**
You own exactly: `src/data/**`, `tests/data/**`, `analysis/phase2-data-pipeline.md`.
No other file. Do not touch `analysis/specs/**` or `docs/**`.

**Observable acceptance**
- `src/data/` imports cleanly with the documented `load()` signature, a typed result object,
  and a stated schema version.
- Test suite covers: lookahead bound (demonstrated failing-then-passing), integrity checks,
  gap detection, secret scanning. State the command that runs them and paste the pass counts.
- `analysis/phase2-data-pipeline.md` states: venue, exact endpoint, pairs, timeframes, date
  range, row counts per symbol, gap report, storage layout, schema version, and the checksum
  manifest for the fixed range.
- Running the pipeline twice over the same range yields identical checksums.
- `worker_done` with `--outcome succeeded --report-path analysis/phase2-data-pipeline.md`.
