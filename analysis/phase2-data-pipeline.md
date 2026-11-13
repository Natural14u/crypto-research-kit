# Phase 2 — Market Data Pipeline (Spec F)

**Status:** COMPLETE — ready for GATE-2 (human data-provenance approval)
**Date:** 2026-10-28
**Owner:** Spec F worker (`src/data/**`, `tests/data/**`, this report)
**Inputs:** `docs/prompts/phase2-data-pipeline.md`, `analysis/specs/phase2-F-data-pipeline.md`, `docs/decisions/ADR-001-stack-selection.md`

---

## 0. Acceptance map

| Requirement | Evidence |
|---|---|
| Reproducible fixed-range OHLCV + funding from a real venue | §2, §6; `python3 -m src.data build ...` |
| Parquet partitioned by venue/symbol/timeframe | §3 tree |
| Explicit `schema_version` + manifest | §3, `data/market/schema.json`, `data/market/manifest.json` |
| `load(symbol, timeframe, start, end, as_of)` bounded by close time | §4 |
| `now()`-aware default `as_of` | §4; tested in `test_default_as_of_uses_now_and_timezone_aware` |
| Lookahead regression fails against broken `load()` | §5 (4 failed → 8 passed) |
| Gap detection, never silent forward-fill, default reject | §7 |
| Integrity checks that raise | §8 |
| Retries with capped exponential backoff | §9 |
| No credentials; secret-scanning test | §10 |
| Two runs produce identical checksums | §6 |
| No strategy / backtest / execution code | §13 |

---

## 1. Venue reachability probe (run before building)

Probe command:

```bash
python3 -m src.data probe
```

Single un-retried request per endpoint, run from this host on **2026-10-28T23:25:35Z–23:25:40Z**.
The full JSON (URL + params + status + latency + byte count + body snippet + UTC timestamp)
is also persisted in `data/market/manifest.json` under `provenance.probe`.

| Endpoint | Exact URL | Status | OK | Latency | Bytes |
|---|---|---|---:|---:|---:|
| binance-spot-klines | `https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=2` | 200 | yes | 650 ms | 355 |
| binance-usdm-klines | `https://fapi.binance.com/fapi/v1/klines?symbol=BTCUSDT&interval=1h&limit=2` | 200 | yes | 852 ms | 279 |
| binance-usdm-funding | `https://fapi.binance.com/fapi/v1/fundingRate?symbol=BTCUSDT&limit=2` | 200 | yes | 502 ms | 253 |
| bybit-linear-klines | `https://api.bybit.com/v5/market/kline?category=linear&symbol=BTCUSDT&interval=60&limit=2` | 200 | yes | 779 ms | 294 |
| bybit-linear-funding | `https://api.bybit.com/v5/market/funding/history?category=linear&symbol=BTCUSDT&limit=2` | 200 | yes | 773 ms | 274 |
| okx-swap-candles | `https://www.okx.com/api/v5/market/candles?instId=BTC-USDT-SWAP&bar=1H&limit=2` | 200 | yes | 687 ms | 226 |
| kraken-futures-candles | `https://futures.kraken.com/derivatives/api/v3/candles?symbol=PF_XBTUSD&interval=1h` | 404 | no | 774 ms | 127 |
| coinbase-candles | `https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600` | 200 | yes | 386 ms | 21,185 |

### Venue decision and the Binance 403 record

ADR-001 §6 risk 3 and the dispatch brief record that **Binance spot klines returned HTTP 403
from this host** in an earlier lane. At probe time in this run, `api.binance.com` returned
**200**, so the 403 is not reproducible *now*. That contradiction is recorded rather than
papered over: egress/WAF behaviour for Binance has been observed to vary.

Production source is therefore **Bybit v5 linear USDT perpetuals**, a reachable venue that
provides both OHLCV and realised funding history on public endpoints. This honours the
fallback instruction while selecting a venue whose reachability is not known to be unstable
here. Binance remains an unused, documented alternate; the pipeline has no Binance code path.

---

## 2. Dataset produced

| Item | Value |
|---|---|
| Venue | Bybit v5, `category=linear` (USDT perpetual futures) |
| OHLCV endpoint | `GET https://api.bybit.com/v5/market/kline` |
| Funding endpoint | `GET https://api.bybit.com/v5/market/funding/history` |
| Authentication | none — public endpoints only; no credentials read |
| Pairs | `BTCUSDT`, `ETHUSDT` |
| Timeframe | `1h` |
| Date range | `2026-10-01T00:00:00Z` .. `2026-10-03T00:00:00Z` (48 h, bar opens `[start, end)`) |
| Bars per symbol | **48** (`BTCUSDT: 48`, `ETHUSDT: 48`) |
| Funding rows per symbol | **7** (8-hour settlements: 00/08/16 UTC on both days, plus the 00:00 settlement at the range end) |
| BTCUSDT funding rate range | `-0.00004579` .. `0.00010000` |
| ETHUSDT funding rate range | `-0.00003937` .. `0.00010000` |
| Last bar close | `2026-10-03T00:00:00Z` (exactly the configured end) |
| Dataset checksum (`dataset_sha256`) | `7a67fe1d71d50df06ea5105b84729054464ff2808f981765f0588de21afb62eb` |
| Store size on disk | 68 KB |

The range is fully historical, so re-fetching it is stable. Nothing outside the range is
requested or accepted: every bar is checked for `open_time_ms >= start` and
`close_time_ms <= end`, and every funding row for `start <= funding_time <= end`.

---

## 3. Storage layout, schema version and manifest

```
data/market/
  schema.json                                  # self-describing column/keys/version document
  manifest.json                                # schema version, range, checksums, provenance
  schema_version=1/
    venue=bybit/
      symbol=BTCUSDT/
        timeframe=1h/bars.parquet
        funding/funding.parquet
      symbol=ETHUSDT/
        timeframe=1h/bars.parquet
        funding/funding.parquet
```

* **`schema_version = 1`** is written to `schema.json` and `manifest.json`; `load()` raises
  `SchemaVersionError` if a store's version is not the one this code understands.
* **Bars columns:** `open_time_ms BIGINT`, `close_time_ms BIGINT`, `open/high/low/close/volume DOUBLE`,
  `synthetic BOOLEAN`. Primary key `open_time_ms`.
* **Funding columns:** `funding_time_ms BIGINT`, `funding_rate DOUBLE`. Primary key `funding_time_ms`.
* **Writer determinism:** DuckDB 1.5.5 with `threads=1`, `preserve_insertion_order=true`,
  ZSTD compression, rows ordered by time before `COPY ... TO parquet`.
* **Manifest** stores, per file: relative path, row count, first/last time, `sha256_file`
  (Parquet bytes) and `sha256_content` (canonical row text). `dataset_sha256` is the SHA-256
  of the canonical checksum projection.
* `data/` is gitignored; the store is deliberately reproducible from this report rather than
  committed. `schema.json`, `manifest.json` and the Parquet files are generated artefacts.

---

## 4. Point-in-time API — `load()`

```python
from src.data import load

data = load(
    symbol="BTCUSDT",
    timeframe="1h",
    start="2026-10-01T00:00:00Z",
    end="2026-10-03T00:00:00Z",
    as_of="2026-10-02T12:30:00Z",   # optional; defaults to now() in UTC
    data_root="data/market",
)
# -> MarketData(symbol, venue, timeframe, start, end, as_of,
#               bars: tuple[Bar, ...], funding: tuple[FundingRate, ...],
#               schema_version=1, gap_report: GapReport)
```

**Close-time bound (the load-bearing decision).** The filter is:

```python
cutoff_ms = min(end_ms, as_of_ms)
visible_bars = tuple(
    bar for bar in stored_bars
    if bar.open_time_ms >= start_ms and bar.close_time_ms <= cutoff_ms
)
```

`close_time_ms = open_time_ms + timeframe_ms` (exclusive boundary). At `as_of = 02:30` the
02:00 1h bar is **not** returned because it closes at 03:00; its high/low/close/volume are
still forming. The comment in `src/data/loader.py` documents this and warns that filtering on
open time is the lookahead bug. Funding is bounded the same way: `funding_time_ms <= as_of`.

Semantics:

* `start` inclusive, `end` exclusive as **bar open** times; the last legal bar closes at `end`.
* A bar closing exactly at `as_of` is visible (its close is known at that instant).
* `as_of=None` reads the current UTC clock once; tests assert the result is timezone-aware.
* `end` also clamps visibility, so asking for `as_of` after the range cannot exceed the range.
* Integrity checks run on every load; gaps are reported in `MarketData.gap_report`, never filled.

Demonstration (`as_of = 2026-10-02T12:30:00Z`):

```
rows = 36
first open  = 2026-10-01T00:00:00Z
last open   = 2026-10-02T11:00:00Z
last close  = 2026-10-02T12:00:00Z   <= as_of
funding rows = 5
gap report: expected_bars=36 observed_bars=36 missing_bars=0 ok=true
```

The stored 12:00 bar closes at 13:00, i.e. **after** `as_of`, and is absent.

---

## 5. Lookahead regression: demonstrated failing, then passing

Test file: `tests/data/test_lookahead.py` (8 tests). The invariant helper
`assert_no_lookahead` asserts every returned bar satisfies `close_time_ms <= as_of_ms`.

### 5.1 Live mutation demonstration

The bound in `src/data/loader.py` was temporarily replaced with the classic open-time bug:

```python
# deliberately broken
if bar.open_time_ms >= start_ms and bar.open_time_ms <= cutoff_ms:
```

Command and result:

```console
$ python3 -m pytest tests/data/test_lookahead.py -q
FAILED tests/data/test_lookahead.py::test_bar_closing_after_as_of_is_absent
FAILED tests/data/test_lookahead.py::test_bar_closing_exactly_at_as_of_is_visible
FAILED tests/data/test_lookahead.py::test_one_millisecond_early_excludes_the_forming_bar
FAILED tests/data/test_lookahead.py::test_broken_loader_leaks_and_the_same_assertion_catches_it
4 failed, 4 passed

AssertionError: LOOKAHEAD: bar open=1790820000000 closes=1790823600000 after as_of=1790821800000
```

After restoring the close-time predicate (`bar.close_time_ms <= cutoff_ms`):

```console
$ python3 -m pytest tests/data/test_lookahead.py -q
........
8 passed
```

The four failures include the exact bar the bug leaks: the 02:00 bar (open
`1790820000000`, close `1790823600000`) at `as_of = 1790821800000` (02:30).

### 5.2 Non-vacuous unit test in the suite

`test_broken_loader_leaks_and_the_same_assertion_catches_it` keeps a deliberately broken
open-time loader in the test itself. On the same store and same `as_of` it asserts:

1. the real `load()` passes `assert_no_lookahead`;
2. the broken loader returns the leaking 02:00 bar;
3. `assert_no_lookahead` then raises `AssertionError` matching `LOOKAHEAD`.

So the regression test is proven capable of failing without needing a source mutation in CI.

---

## 6. Reproducibility proof

### 6.1 Two independent builds

`build` was run twice over the identical fixed range (and later `reproduce` built two isolated
temporary roots). Comparison of the emitted checksum projections:

```json
{
  "dataset_sha256_equal": true,
  "checksums_equal": true,
  "rows_equal": true,
  "gaps_equal": true,
  "dataset_sha256": "7a67fe1d71d50df06ea5105b84729054464ff2808f981765f0588de21afb62eb"
}
```

`python3 -m src.data reproduce --start 2026-10-01T00:00:00Z --end 2026-10-03T00:00:00Z --symbols BTCUSDT,ETHUSDT --timeframes 1h`:

```json
{
  "differing_partitions": [],
  "identical": true,
  "left_dataset_sha256": "7a67fe1d71d50df06ea5105b84729054464ff2808f981765f0588de21afb62eb",
  "left_partitions": 4,
  "right_dataset_sha256": "7a67fe1d71d50df06ea5105b84729054464ff2808f981765f0588de21afb62eb",
  "right_partitions": 4
}
```

`python3 -m src.data verify --data-root data/market` returns `{"ok": true, "problems": []}`.

### 6.2 Checksum manifest (fixed range)

`sha256_file` is the Parquet byte hash; `sha256_content` is the canonical-row hash (stable
across writer versions). Both are reproduced exactly on the second run.

| Partition | Rows | Checksum |
|---|---:|---|
| `schema_version=1/venue=bybit/symbol=BTCUSDT/timeframe=1h/bars.parquet` | 48 | `sha256_file=3aae9154464f89553dca26e75807f7f9a185ad0f78c75c877d0d303e5ca1e23e` |
| | | `sha256_content=de534e85079df18efa84a95790918ecdfb3dd188a71a108f4eee55db81586cb4` |
| `schema_version=1/venue=bybit/symbol=BTCUSDT/funding/funding.parquet` | 7 | `sha256_file=d2fd8e354c6b3a4318a617400e18206e19aaac9c2ccb92b83396e00c2da095e0` |
| | | `sha256_content=a90e53ce85177769cd0d7caa8062a38b5e5296a5a3c0393a940d1ee434a30ee6` |
| `schema_version=1/venue=bybit/symbol=ETHUSDT/timeframe=1h/bars.parquet` | 48 | `sha256_file=7b0456e8c54a20e1181300ca9be57615b1b08bafe1be88c547bae44fc899db1e` |
| | | `sha256_content=824ab5f751ec6449cd117bb597f486e54d0115e6aee5aef65fdb7587f8befd5f` |
| `schema_version=1/venue=bybit/symbol=ETHUSDT/funding/funding.parquet` | 7 | `sha256_file=9fa6396116717d84d7a348f70938bfa003eab7f29a87724243f97155c5803405` |
| | | `sha256_content=43742bd00725832f23213ac2d3c1eeb98612d90b4abaafc7388c629e6afbca3b` |

`dataset_sha256=7a67fe1d71d50df06ea5105b84729054464ff2808f981765f0588de21afb62eb`

`manifest.generated_at_utc` and the probe latencies differ between runs by design; they are
provenance metadata and are excluded from `dataset_sha256`. The checksum projection is identical.

---

## 7. Gap detection — report gaps, never silently fill

`src/data/gaps.py` compares the observed open times with **every** grid slot in the expected
range `[start, end - timeframe]`, including leading and trailing holes. It returns
`GapReport(gaps, missing_bars, expected_bars, observed_bars)`. It never edits the data.

Policies (`PipelineConfig.gap_policy`):

| Policy | Behaviour |
|---|---|
| `reject` (**default**) | Raises `GapDetectedError` naming every gap; the build stops. |
| `report` | Logs a warning and stores the data **unfilled**; the gap report is in the build result/manifest. |
| `ffill` | Explicit opt-in only: logs the fill, writes `synthetic=True` bars at the previous close with `volume=0`. Refuses a leading gap with no previous close. |

Live dataset: **0 gaps** for both symbols over 48 one-hour slots:

```json
{"timeframe":"1h","expected_bars":48,"observed_bars":48,"missing_bars":0,"ok":true,"gaps":[]}
```

Synthetic tests prove detection and policy behaviour: interior/leading/trailing/two-separated
gaps, default reject, report leaves 4 bars unfilled, ffill adds exactly one marked bar, and
ffill refuses a leading gap. No code path forward-fills silently.

---

## 8. Integrity checks that raise

`src/data/integrity.py`; every violation raises `IntegrityError` (a `ValueError`) — never a
warning, never a dropped row.

Checked on fetch and again on every `load()`:

* timestamps monotonically strictly increasing, duplicates rejected;
* `open_time_ms` aligned to the timeframe grid and every spacing an integer multiple of the interval;
* `close_time_ms == open_time_ms + timeframe_ms`;
* `high >= max(open, close)`, `low <= min(open, close)`, `high >= low`;
* prices finite and `> 0`, `volume >= 0` and finite;
* range bounds (`open_time >= start`, `close_time <= end`);
* funding timestamps strictly increasing, no duplicates, rates finite.

`test_load_raises_on_corrupt_stored_partition` writes a duplicate bar directly into the
partition and confirms `load()` raises rather than returning it.

---

## 9. Retries — bounded exponential backoff, no silent drops

`RetryPolicy` in `src/data/venues.py`:

* `max_attempts = 6`;
* delays `0.5, 1, 2, 4, 8 s` (`base=0.5`, `factor=2`), **cap `8 s`**, also applied to
  `Retry-After` (never above the cap);
* retries transport errors, HTTP 429 and HTTP 5xx;
* a non-429 4xx (e.g. 403) raises immediately — retrying a WAF is pointless;
* after the cap, `VenueError` is raised with the attempt count and last error.

Tests assert the exact sleep schedule `[0.5, 1.0]` against a 1.5 s cap, that 403 is not
retried, and that three 500s raise `exhausted 3 attempts` with no partial result. An empty
page/zero-bar response from the venue raises rather than being treated as “no data”.

---

## 10. Credential hygiene

* The pipeline uses only public, unauthenticated endpoints; it reads **no environment
  variables at all** (`test_data_package_never_reads_credentials_from_environment`).
* `.env`, `.env.*` are in `.gitignore` (verified with `git check-ignore`).
* `tests/data/test_secrets.py` scans every source-like file (`.py`, `.md`, `.json`, `.toml`,
  `.yaml`, `.sh`, `.txt`, plus `.gitignore`) outside `candidates/`, `.git/` and generated
  `data/`, and fails on AWS keys, private-key blocks, Telegram bot tokens, `sk-…` keys,
  credential assignments, and bare 64-hex literals (checksum-labelled lines excepted).
* The scan passes: `3 passed`.

`.gitignore` changes, all explicitly approved by the coordinator during this task:

```
/data/            # was data/ — anchored so src/data and tests/data are tracked
.env
.env.*
.pytest_cache/
.ruff_cache/
```

---

## 11. Test suite evidence

Command:

```bash
python3 -m pytest tests/data -q
```

Result:

```
.............................................................            [100%]
61 passed in 5.39s
```

| Test file | Tests | Covers |
|---|---:|---|
| `test_lookahead.py` | 8 | close-time bound, exact-boundary inclusion, 1 ms-early exclusion, now() default, broken-loader non-vacuity |
| `test_integrity.py` | 14 | every integrity invariant, duplicates, off-grid, load-time corruption |
| `test_gaps.py` | 11 | interior/leading/trailing gaps, reject/report/ffill, no silent fill |
| `test_store.py` | 10 | layout, schema/manifest, two-build identity, tamper/missing detection |
| `test_loader_errors.py` | 6 | missing symbol/venue, tamper verification, schema mismatch, funding as-of |
| `test_venues.py` | 9 | backoff cap, 403 no-retry, exhausted retries, pagination, range bounds, funding filter |
| `test_secrets.py` | 3 | secret scan, `.env` ignore, no env reads |

Static check:

```bash
python3 -m mypy src/data --ignore-missing-imports --no-error-summary
# exit 0, no output
```

---

## 12. Reproduce this dataset from the report alone

```bash
# 1. reachability evidence (optional, ~5 s)
python3 -m src.data probe

# 2. build the exact fixed range (48 bars/pair, 7 funding rows/pair)
python3 -m src.data build \
  --start 2026-10-01T00:00:00Z \
  --end   2026-10-03T00:00:00Z \
  --symbols BTCUSDT,ETHUSDT \
  --timeframes 1h \
  --data-root data/market \
  --gap-policy reject

# 3. verify all checksums
python3 -m src.data verify --data-root data/market

# 4. prove two independent builds are identical
python3 -m src.data reproduce \
  --start 2026-10-01T00:00:00Z --end 2026-10-03T00:00:00Z \
  --symbols BTCUSDT,ETHUSDT --timeframes 1h

# 5. inspect a point-in-time read (36 bars, last close 12:00Z)
python3 -m src.data load --symbol BTCUSDT --timeframe 1h \
  --start 2026-10-01T00:00:00Z --end 2026-10-03T00:00:00Z \
  --as-of 2026-10-02T12:30:00Z --data-root data/market --max-bars 2

# 6. tests
python3 -m pytest tests/data -q
```

Expected: `dataset_sha256=7a67fe1d71d50df06ea5105b84729054464ff2808f981765f0588de21afb62eb`,
`61 passed`, verify `ok=true`.

---

## 13. Scope compliance and limitations

* **Created:** `src/data/**` (11 modules), `tests/data/**` (8 files), this report.
* **No strategy, backtest, execution, or candidate changes.** No `src/strategy/**`,
  `src/backtest/**`, or `candidates/**` edits.
* **Open interest:** not ingested in Phase 2. The required path is OHLCV + funding; adding OI
  would enlarge the dataset without a consumer in Phase 3 yet. Funding is present and
  point-in-time bounded.
* **Venue access is not guaranteed:** the probe is a snapshot. The build fails loudly if the
  Bybit probe is not 200 or if a fetch returns zero rows; it never fabricates or forward-fills.
* **Storage artefacts are gitignored** by design (`/data/`), so the repository stays small;
  the checksum manifest above plus the CLI make the dataset reproducible.
* `manifest.generated_at_utc`, probe latency and probe body snippets are intentionally
  non-deterministic provenance fields; all data checksums are deterministic.

---

## 14. Proposed GATE-2 question

> Approve the data source and provenance (venue=Bybit v5 linear USDT perpetuals,
> endpoint=`/v5/market/kline` + `/v5/market/funding/history`,
> range=2026-10-01T00:00:00Z..2026-10-03T00:00:00Z,
> symbols=BTCUSDT/ETHUSDT, timeframe=1h,
> dataset_sha256=7a67fe1d71d50df06ea5105b84729054464ff2808f981765f0588de21afb62eb)?
> approve | approve-with-changes | reject
