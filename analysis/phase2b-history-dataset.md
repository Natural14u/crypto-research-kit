# Phase 2b — Full-history dataset + pagination defect fix

**Date:** 2026-10-29
**Status:** COMPLETE — expanded dataset verified; defect fixed with regression tests
**Supersedes (does not replace):** the 3-day dataset at `data/market` approved at GATE-2

---

## 1. Why this phase exists

GATE-2 approved a deliberate 3-day slice (`2026-10-01..2026-10-03`, 48 bars/symbol) as a
**pipeline proof**. That is sufficient to prove the pipeline is reproducible and
lookahead-proof, but it cannot support Phase 3's train/validation/test split, and it is
nowhere near Phase 4's compound gate (≥70% positive months, purged walk-forward, ≥95% Monte
Carlo, ≥80% parameter-grid survival).

The owner was asked whether to expand the range and did not answer. The non-destructive
path was taken: the GATE-2-approved slice stays untouched at `data/market`, and the
expanded history is built into a **new** data root, `data/history`. Nothing approved was
overwritten or deleted.

## 2. Venue history depth (measured, not assumed)

Bybit v5 linear `BTCUSDT` 1h history was bisected with timestamped probes:

| Probe `end` | Result |
|---|---|
| 2022-01-01 | bars returned (oldest 2021-12-31T20:00Z) |
| 2021-01-01 | bars returned |
| 2020-07-01 | bars returned |
| 2020-04-01 | bars returned |
| 2020-03-26 | **earliest available bar** |
| 2020-03-20 | empty (`retCode=0`) |
| 2020-01-01 | empty |

Deep backward pagination via `end` works. `ETHUSDT` listed later: the expanded build
reports a single leading gap of **8,352 bars (348 days)** ending at `1615762800000`
(2021-03-15T03:00Z), i.e. ETH has no linear-perp history before that.

## 3. Defect found and fixed (post-acceptance)

Building 6.5 years exposed a pagination bug that the Phase 2 suite could not see, because
its fixtures used 4-bar ranges and asserted only request *bounds*, never request *count*.

### 3.1 Root cause

`BybitClient.fetch_ohlcv` advanced the cursor with:

```python
cursor = oldest_open + step
```

Bybit returns bars **newest-first**, and for a `start`+`end` window it serves the
**latest `limit` bars inside that window**. The loop set the window to exactly
`PAGE_LIMIT` (1000) slots, so `oldest_open` was always equal to `cursor`. The cursor
therefore advanced **one bar per request**.

Measured before the fix: **7 days → 168 requests for 168 bars** (~84 rows re-downloaded
each time). Extrapolated to the full range: ~57,000 requests per symbol, i.e. hours.

### 3.2 Fix

1. Track `newest_open` and advance `cursor = newest_open + step` (one page per request).
2. Do **not** treat a short page as end-of-data — that silently truncated the remaining
   range instead of letting gap detection report the hole.
3. Do **not** treat an empty page as end-of-data either: that aborted the whole build for
   `ETHUSDT` (`venue returned zero bars`) because the requested start predated listing.
   An empty page now skips forward by exactly one requested window — provably safe,
   because a full 1000-slot window came back empty — and the pre-listing period is left to
   gap detection as a reported leading gap.

An exponential leap was tried first and **rejected**: it overshot the listing date and
skipped real data. The one-window skip is safe by construction.

### 3.3 Regression tests added (`tests/data/test_venues.py`)

| Test | Guards |
|---|---|
| `test_bybit_pagination_advances_by_page_not_by_bar` | 2,500 bars must cost ≤3 requests |
| `test_bybit_short_page_does_not_silently_truncate` | a 100-bar outage must yield 2,400 bars, not 1,000 |
| `test_bybit_pre_listing_window_does_not_abort_the_build` | a late-listed symbol must still build |

All three were verified to **fail against the old implementation** in an isolated copy
(the truncation test returned 1,000 bars instead of 2,400) and pass after the fix.

Measured after the fix: **7 days → 1 request**, **90 days → 3 requests**.
Suite: **64 passed**.

## 4. Dataset produced

| Item | Value |
|---|---|
| Venue | Bybit v5 `category=linear` (USDT perpetuals), public/unauthenticated |
| Endpoints | `/v5/market/kline`, `/v5/market/funding/history` |
| Range | `2020-04-01T00:00:00Z` .. `2026-10-01T00:00:00Z` |
| Timeframe | 1h |
| BTCUSDT | **56,976 bars**, **7,123** funding rows, **0 gaps** |
| ETHUSDT | **48,624 bars**, **6,513** funding rows, leading gap 8,352 bars (pre-listing) |
| Gap policy | `report` — data written **unfilled**, never forward-filled by default |
| Store | `data/history/`, Parquet partitioned by `venue/symbol/timeframe`, `schema_version=1` |
| Size | 2.4 MB |
| `dataset_sha256` | `cddf42af1561a5551c62155b42b2b40e633469f675abb3a3e0544d9230e02563` |

## 5. Verification performed by the coordinator

| Check | Result |
|---|---|
| `python3 -m src.data verify --data-root data/history` | `{"ok": true, "problems": []}` |
| Two independent builds, `2021-06-01..2026-10-01`, gap-policy report | `identical=true`, `differing_partitions=[]`, both `dataset_sha256=d7238451b5868d189f04b48c23b556a491cd8a5c99dc82ca4c94918e37df3057` |
| Adversarial `as_of` sweep — 1,560 probes, **36,702,623 bar reads**, ±1 ms boundaries | **0 lookahead violations** |
| Full integrity pass, both symbols (46,752 bars each over the audited window) | **OK** |
| `ETHUSDT` pre-listing window read (2020-04..2020-12) | **0 bars returned** — reported, not filled |
| Test suite | **64 passed** |

## 6. Suggested split for Phase 3 (post-listing, gap-free)

| Slice | Range | Approx. |
|---|---|---|
| Train | 2021-06-01 .. 2023-12-31 | 2.6 y |
| Validation | 2024-01-01 .. 2025-06-30 | 1.5 y |
| **Test (sealed)** | **2025-07-01 .. 2026-10-01** | **1.3 y** |

The test slice must not be read until Phase 4. Any split must start at or after
2021-06-01 to avoid the ETH pre-listing gap.

## 7. Open items carried forward

* Bybit **testnet** URLs and API-key/trading scopes remain `HYPOTHESIS` (never probed).
  They must be established before any *live*-trading gate.
* `reproduce` on a range containing a leading gap fails under the default
  `gap_policy=reject`. That is correct-but-surprising: either document it or teach
  `reproduce` to tolerate a leading gap. Not blocking Phase 3 (use `--gap-policy report`
  or a post-listing range).
* Tampered Parquet is rejected by a raw DuckDB `InvalidInputException` rather than a
  package `StoreError`. Fails closed, but the message is poor.
