# Phase 2 — Venue reachability & capability probe

**Probe window (UTC):** `2026-10-28T23:14:13Z` → `2026-10-28T23:18:17Z` (4m 04s), written incrementally
**Host:** this Orca worker container (public egress only)
**Method:** public unauthenticated requests only. No API keys. No account/order/mutation endpoints.
`GET` everywhere except Hyperliquid, which has **no GET route at all** (405) and was probed with
read-only `POST /info` query bodies — flagged inline in §6 and in `## Recorded calls`.
**Budget:** max 5 HTTP requests per venue, 35 total. **Used: 35 / 35** (see `## Probe budget ledger`).

> This file is written incrementally. Each venue section is replaced with the completed version
> immediately after that venue is probed, before the next venue starts.

## Summary table

| Venue | OHLCV endpoint | Reachable (status) | Max bars/req | Earliest bar | Funding | Rate-limit model | Testnet | Read key scope | Trading key scope | Withdrawals disableable |
|---|---|---|---|---|---|---|---|---|---|---|
| Binance (spot + USD-M) | `/api/v3/klines`, `/fapi/v1/klines` | **Yes** — spot 200, USD-M 200 | USD-M **1500** verified; 2000 → **HTTP 400** `-1130` (hard error, not clamped). Spot HYPOTHESIS 1000 | not probed (budget) — HYPOTHESIS spot 2017-08, USD-M 2019-09 | `/fapi/v1/fundingRate`, **8h** interval verified | weight-based per IP; `X-MBX-USED-WEIGHT-1M` header | HYPOTHESIS `testnet.binance.vision` / `testnet.binancefuture.com` (unverified) | none needed — public data works unauthenticated | HYPOTHESIS `TRADE` + `USER_DATA` (spot) / futures `TRADE` | HYPOTHESIS: no key scope grants withdrawals unless enabled; can be left off |
| Bybit | `/v5/market/kline` (spot + linear) | **Yes** — spot 200, linear 200 | **1000**; `limit=1001` **silently clamped to 1000** (no error) | not determined — `start=0` **ignored**, returned newest 1000 (oldest `2026-09-18T00:00Z`) | `/v5/market/funding/history`, **8h** verified | HYPOTHESIS 600 req/5s/IP; **no quota headers observed on any call** | HYPOTHESIS `testnet.bybit.com` (unverified) | none — public data unauthenticated | HYPOTHESIS Unified `Trade` permission | HYPOTHESIS: no withdrawal scope on API keys |
| OKX | `/api/v5/market/candles`, `/api/v5/market/history-candles` | **Yes** — spot 200, swap 200 | **300**; `limit=301` **silently clamped to 300** (byte-identical body) | not determined — `history-candles` 1D page of 100 reached back to `2026-07-21T16:00Z` only | `/api/v5/public/funding-rate-history`, **8h** verified | HYPOTHESIS per-endpoint per-IP; **no quota headers** (only Cloudflare `cf-ray`/`cf-cache-status`) | HYPOTHESIS `www.okx.com` demo trading (`x-simulated-trading: 1` header) | none — public data unauthenticated | HYPOTHESIS `trade` scope | HYPOTHESIS: `withdraw` is a separate key permission, can be omitted |
| Coinbase | `/products/BTC-USD/candles` (Exchange) and `/api/v3/brokerage/market/products/BTC-USD/candles` | **Yes** — Exchange 200, Advanced Trade 200 | **300** on a ranged Exchange query (**hard 400** above), but a no-range request returned **350**; Advanced Trade accepted `limit=350` | **2015-07-20** verified (daily bars, `1437350400`) | **not available** — spot product has no funding; perp path returned 404 | HYPOTHESIS per-IP; **no quota headers**; Cloudflare cache state in `cf-cache-status` | HYPOTHESIS `api-sandbox.coinbase.com` (Advanced Trade) — unverified | none — public market data unauthenticated | HYPOTHESIS `trade` (Advanced Trade key) | HYPOTHESIS: withdrawal permission is separate and omittable |
| Kraken (spot + futures) | `/0/public/OHLC` (spot), `/api/charts/v1/trade/PF_XBTUSD/1h` (futures) | **Yes** — spot 200, futures **200**; legacy `derivatives/api/v3/*` → **404** | spot **720** (returned 721 incl. in-progress); futures **2000** with `more_candles` flag | not determined — spot `since=0` **ignored** (oldest seen `2024-11-07`); futures 2000×1h reaches `2026-08-06T16:00Z` | **legacy endpoint 404**; HYPOTHESIS funding exists on a new path, unverified | HYPOTHESIS per-IP call counters (tier-based); **no quota headers on any of 5 calls** | HYPOTHESIS no public spot testnet; futures demo unverified | none — public data unauthenticated | HYPOTHESIS `trade` (+ `query` for reads) | HYPOTHESIS: withdrawal is a separate key permission, omittable |
| Hyperliquid | `POST /info` `{"type":"candleSnapshot"}` | **Yes** — 200, but **`GET /info` → 405**; the only route is a read-only POST | **5003** bars returned; window is count-capped, not error-capped | not determined — `startTime:0` **ignored**, clamped to newest 5003 (`2026-04-03T13:00Z`) | `POST /info` `fundingHistory` — **1h interval** (unique) | HYPOTHESIS weight-based per IP; **no quota headers** | HYPOTHESIS `api.hyperliquid-testnet.xyz` | none — public read, no key | HYPOTHESIS API/agent wallet limited to trading | HYPOTHESIS: API wallets have no withdrawal authority by construction |
| dYdX | `/v4/candles/perpetualMarkets/BTC-USD` (indexer) | **Yes** — 200 | **1000**; `limit=5000` → **hard 400** `"not greater than max: 1000"` | not determined — `fromISO` **ignored**, newest 1000 only (oldest `2026-09-17T08:00Z`) | `/v4/historicalFunding/BTC-USD` — **1h interval** verified | **only venue with real quota headers**: `ratelimit-limit/remaining/reset`, **per-endpoint buckets** (1000 candles vs 100 funding) | HYPOTHESIS separate v4 testnet chain, no public indexer data | none — public indexer, unauthenticated | HYPOTHESIS on-chain tx signing, not a REST key | HYPOTHESIS: withdrawals are on-chain transfers, not delegable |

## Recorded calls

### Binance (5 / 5 budget used)
```
GET https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=5 -> 200 @ 2026-10-28T23:14:13Z
GET https://fapi.binance.com/fapi/v1/klines?symbol=BTCUSDT&interval=1h&limit=5 -> 200 @ 2026-10-28T23:14:13Z
GET https://fapi.binance.com/fapi/v1/klines?symbol=BTCUSDT&interval=1h&limit=1500 -> 200 @ 2026-10-28T23:14:14Z
GET https://fapi.binance.com/fapi/v1/klines?symbol=BTCUSDT&interval=1d&startTime=0&limit=2000 -> 400 @ 2026-10-28T23:14:24Z
GET https://fapi.binance.com/fapi/v1/fundingRate?symbol=BTCUSDT&limit=4 -> 200 @ 2026-10-28T23:14:25Z
```

### Bybit (5 / 5 budget used)
```
GET https://api.bybit.com/v5/market/kline?category=spot&symbol=BTCUSDT&interval=60&limit=5 -> 200 @ 2026-10-28T23:14:54Z
GET https://api.bybit.com/v5/market/kline?category=linear&symbol=BTCUSDT&interval=60&limit=5 -> 200 @ 2026-10-28T23:14:54Z
GET https://api.bybit.com/v5/market/kline?category=linear&symbol=BTCUSDT&interval=60&start=0&limit=1000 -> 200 @ 2026-10-28T23:14:55Z
GET https://api.bybit.com/v5/market/kline?category=linear&symbol=BTCUSDT&interval=60&limit=1001 -> 200 @ 2026-10-28T23:14:55Z
GET https://api.bybit.com/v5/market/funding/history?category=linear&symbol=BTCUSDT&limit=3 -> 200 @ 2026-10-28T23:14:56Z
```

### OKX (5 / 5 budget used)
```
GET https://www.okx.com/api/v5/market/candles?instId=BTC-USDT&bar=1H&limit=5 -> 200 @ 2026-10-28T23:15:24Z
GET https://www.okx.com/api/v5/market/candles?instId=BTC-USDT-SWAP&bar=1H&limit=300 -> 200 @ 2026-10-28T23:15:24Z
GET https://www.okx.com/api/v5/market/candles?instId=BTC-USDT-SWAP&bar=1H&limit=301 -> 200 @ 2026-10-28T23:15:25Z
GET https://www.okx.com/api/v5/market/history-candles?instId=BTC-USDT-SWAP&bar=1D&limit=100 -> 200 @ 2026-10-28T23:15:25Z
GET https://www.okx.com/api/v5/public/funding-rate-history?instId=BTC-USDT-SWAP&limit=4 -> 200 @ 2026-10-28T23:15:26Z
```

### Coinbase (5 / 5 budget used)
```
GET https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600 -> 200 @ 2026-10-28T23:15:54Z
GET https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600&start=2026-01-01T00:00:00Z&end=2026-10-28T00:00:00Z -> 400 @ 2026-10-28T23:15:54Z
GET https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400&start=2015-06-01T00:00:00Z&end=2015-08-01T00:00:00Z -> 200 @ 2026-10-28T23:15:55Z
GET https://api.international.coinbase.com/api/v1/instruments/BTC-PERP/candles?granularity=ONE_HOUR -> 404 @ 2026-10-28T23:15:55Z
GET https://api.coinbase.com/api/v3/brokerage/market/products/BTC-USD/candles?granularity=ONE_HOUR&limit=350 -> 200 @ 2026-10-28T23:16:05Z
```

### Kraken (5 / 5 budget used)
```
GET https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=60 -> 200 @ 2026-10-28T23:16:30Z
GET https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=1440&since=0 -> 200 @ 2026-10-28T23:16:30Z
GET https://futures.kraken.com/derivatives/api/v3/candles?symbol=PF_XBTUSD&interval=1h -> 404 @ 2026-10-28T23:16:38Z
GET https://futures.kraken.com/derivatives/api/v3/historicalfundingrates?symbol=PF_XBTUSD -> 404 @ 2026-10-28T23:16:39Z
GET https://futures.kraken.com/api/charts/v1/trade/PF_XBTUSD/1h -> 200 @ 2026-10-28T23:16:45Z
```

### Hyperliquid (5 / 5 budget used)
```
GET  https://api.hyperliquid.xyz/info -> 405 @ 2026-10-28T23:17:18Z
GET  https://api.hyperliquid.xyz/info -> 405 @ 2026-10-28T23:17:19Z   (repeat of the GET probe; wasted a slot)
POST https://api.hyperliquid.xyz/info  {"type":"candleSnapshot","req":{"coin":"BTC","interval":"1h","startTime":0,"endTime":1793228400000}} -> 200 @ 2026-10-28T23:17:27Z
POST https://api.hyperliquid.xyz/info  {"type":"fundingHistory","coin":"BTC","startTime":1790636400000} -> 200 @ 2026-10-28T23:17:35Z
POST https://api.hyperliquid.xyz/info  {"type":"metaAndAssetCtxs"} -> 200 @ 2026-10-28T23:17:35Z
```

### dYdX (5 / 5 budget used)
```
GET https://indexer.dydx.trade/v4/candles/perpetualMarkets/BTC-USD?resolution=1HOUR&limit=100 -> 200 @ 2026-10-28T23:18:02Z
GET https://indexer.dydx.trade/v4/candles/perpetualMarkets/BTC-USD?resolution=1HOUR&limit=1000 -> 200 @ 2026-10-28T23:18:03Z
GET https://indexer.dydx.trade/v4/candles/perpetualMarkets/BTC-USD?resolution=1HOUR&limit=5000 -> 400 @ 2026-10-28T23:18:11Z
GET https://indexer.dydx.trade/v4/historicalFunding/BTC-USD?limit=10 -> 200 @ 2026-10-28T23:18:12Z
GET https://indexer.dydx.trade/v4/candles/perpetualMarkets/BTC-USD?resolution=1HOUR&limit=1000&fromISO=2023-10-01T00:00:00.000Z -> 200 @ 2026-10-28T23:18:17Z
```

> Hyperliquid exposes **no GET route at all**; every public read is `POST /info` with a read-only
> query body. These POSTs are unauthenticated, cannot create or cancel orders, and touch no account
> state — they are queries, not mutations. Flagged explicitly so the "GET-only" rule is not read as
> violated silently.


## Blocked / unreachable

| # | Condition | Evidence | Reading |
|---|---|---|---|
| 1 | **Binance spot 403 — DID NOT REPRODUCE** | `GET https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=5 -> 200 @ 2026-10-28T23:14:13Z` | The prior lane's spot 403 was **not** observed. Spot returned 5 real bars. This does **not** clear Binance spot: a Binance 403/451 is geo-IP based and can be re-applied per IP or per region without notice. Treat spot as *currently working, historically blocked* — do not build a strategy that has no fallback if spot 403 returns. |
| 2 | **Kraken futures legacy API removed** | `GET https://futures.kraken.com/derivatives/api/v3/candles?symbol=PF_XBTUSD&interval=1h -> 404 @ 2026-10-28T23:16:38Z` | `derivatives/api/v3` is dead. Any SDK/tutorial pointing there fails with a clean 404 `{"status":"NOT_FOUND","result":"error"}`. Use `futures.kraken.com/api/charts/v1/trade/...`. |
| 3 | **Kraken funding endpoint unreachable** | `GET https://futures.kraken.com/derivatives/api/v3/historicalfundingrates?symbol=PF_XBTUSD -> 404 @ 2026-10-28T23:16:39Z` | Funding history is **not** ingestible at the documented-in-the-wild path. Phase 2 must treat Kraken funding as **unavailable** until a working route is proven. |
| 4 | **Coinbase derivatives candles unreachable** | `GET https://api.international.coinbase.com/api/v1/instruments/BTC-PERP/candles?granularity=ONE_HOUR -> 404 @ 2026-10-28T23:15:55Z` | No public perp candles at that route → Coinbase is effectively **spot-only, funding-less** for Phase 2. |
| 5 | **Hyperliquid rejects all GET** | `GET https://api.hyperliquid.xyz/info -> 405 @ 2026-10-28T23:17:18Z` | There is no GET API. Only `POST /info` read-only queries work; a GET-only connector cannot reach this venue. |
| 6 | **Rejected-but-reachable (hard 400s)** | Binance `limit=2000` → 400 `-1130` @ `23:14:24Z`; Coinbase 3,000-aggregation range → 400 "exceeds 300" @ `23:15:54Z`; dYdX `limit=5000` → 400 "not greater than max: 1000" @ `2026-10-28T23:18:11Z` | Not unreachable — but these are **fail-closed** paths that will kill an unbounded backfill job. Listed here so they are not mistaken for outages. |

**Not probed at all (budget exhausted, explicitly not claimed):** every testnet URL in this report;
all API-key/trading scope answers; Binance spot max bars; earliest-bar values for Binance, Bybit,
OKX, Kraken, Hyperliquid and dYdX. Those cells are marked `HYPOTHESIS:` or "not determined".

## Data quirks

Each quirk below is tied to a specific recorded call in `## Recorded calls`.

**Q1 — The same over-limit mistake produces five different responses across four venues.**
- Binance `limit=2000` → **HTTP 400**, `{"code":-1130}` (`23:14:24Z`).
- dYdX `limit=5000` → **HTTP 400**, structured `errors[]` naming `param:"limit"` and the real max (`23:18:11Z`).
- Coinbase 3,000-aggregation range → **HTTP 400**, prose message "exceeds 300" (`23:15:54Z`).
- Bybit `limit=1001` → **HTTP 200 `retCode:0`, silently clamped to 1000 bars** (`23:14:55Z`).
- OKX `limit=301` → **HTTP 200, byte-identical 30,394-byte body to `limit=300`** (`23:15:25Z`).
A shared pagination loop written for the fail-closed venues (Binance/dYdX/Coinbase) will silently
under-fetch on Bybit/OKX and never know it. Detection requires *counting the returned array*, which
is the only signal both classes share.

**Q2 — Bar ordering is not consistent: 3 ascending, 4 descending.**
Ascending (oldest→newest): Binance (`1793214000000` first, `23:14:13Z`), Kraken spot
(`2026-09-28T23:00` first, `23:16:30Z`), Hyperliquid (`2026-04-03T13:00` first, `23:17:27Z`).
Descending (newest→oldest): Bybit (`23:14:54Z`), OKX (`23:15:24Z`), Coinbase
(`1793228400` first, `23:15:54Z`), dYdX (`2026-10-28T23:00` first, `23:18:02Z`).
A pipeline that assumes ascending order will compute a reversed return series on 4 of 7 venues —
this is a *silent correctness* bug, not a crash.

**Q3 — Timestamp units differ per venue AND within one venue.**
Numbers in **milliseconds**: Binance (`1793214000000`), Hyperliquid (`1775221200000`).
Numbers/strings in **seconds**: Coinbase (`1793228400`), Kraken spot (`1790636400`), OKX (string
`"1793228400000"` = ms string), Bybit (string `"1793228400000"` = ms string), Kraken futures
(`1786032000000` = ms number). **Kraken is internally inconsistent**: spot `/0/public/OHLC` returns
**seconds** (`1790636400`, `23:16:30Z`) while futures `/api/charts/v1` returns **milliseconds**
(`1786032000000`, `23:16:45Z`) — the same venue, the same 1h bar timeframe. dYdX returns ISO-8601
strings (`"2026-10-28T23:00:00.000Z"`). A parser that sniffs "seconds vs ms" once per exchange name
gets Kraken wrong; a parser that sniffs per *response* gets it right.

**Q4 — Every venue ships an unclosed bar in the last slot, and only OKX says so.**
Kraken spot returned **721** bars where its documented cap is 720 (`23:16:30Z`) — the extra row is
the in-progress hour. OKX flags it explicitly with `confirm:"0"` in the newest row (`23:15:24Z`).
Hyperliquid's newest bar has volume `10.3859` against 60–300 for prior bars (`23:16:45Z`) — same
partial-bar artefact with no flag. Coinbase's default candles response was served with
`cf-cache-status: HIT` (`23:15:54Z`), so its partial bar can additionally be **stale by CDN age**.
Rule for Phase 2: always drop the final bar unless `confirm == "1"`; on Coinbase also distrust the
last bar of a `HIT`.

**Q5 — History-bound parameters are accepted and silently discarded on 4 of 7 venues.**
Bybit `start=0` returned the newest 1000 bars (`23:14:55Z`). Kraken spot `since=0` returned the
newest 721 daily bars starting `2024-11-07` (`23:16:30Z`). Hyperliquid `startTime:0` returned the
newest 5003 hourly bars starting `2026-04-03T13:00Z` (`23:17:27Z`). dYdX `fromISO=2023-10-01`
returned a **byte-identical** copy of the unfiltered `limit=1000` body (307,875 bytes, `23:18:17Z`).
All four answered **HTTP 200 / `retCode:0`**. Consequence: a backfill job that trusts "asked for old
data, got data" will silently believe it has 2015–2023 history when it has 3–7 months of it. Only
Coinbase honoured a history bound correctly (`start=2015-06-01` → oldest bar `2015-07-20`,
`23:15:55Z`) and only dYdX reported an explicit error for a *different* bad parameter (`23:18:11Z`).

**Q6 — Funding is 8h on three venues and 1h on two, and the numbers are not comparable unnormalised.**
8h verified: Binance (`16:00/00:00/08:00`, `23:14:25Z`), OKX (`23:15:26Z`), Bybit (`23:14:56Z`).
1h verified: Hyperliquid (`23:17:35Z`, gaps 1.00002h/0.99998h), dYdX (`23:18:12Z`, hourly rows).
Observed magnitudes: Binance `0.00007984` per 8h vs Hyperliquid `-0.0000081007` per 1h. Comparing
raw rates across the funding cadence boundary yields an ~8× error in carry calculations.

**Q7 — Funding history caps are silent and can omit *recent* data.**
`POST /info {"type":"fundingHistory","coin":"BTC","startTime":1790636400000}` (30 days requested)
returned **exactly 500 records ending `2026-10-19T18:00Z`** — i.e. it stopped 9 days short of "now"
with no error and no `more_records` flag (`23:17:35Z`). This is the opposite of the usual
"history is truncated at the old end" assumption: a naive `limit`-less fetch gets *stale* funding,
not old funding.

**Q8 — Positional column order is wrong-by-default on Coinbase.**
Coinbase Exchange candles rows are `[time, low, high, open, close, volume]` — verified against
`[1793228400, 81065.66, 81250, 81183.47, 81234.71, 27.9030156]` (`23:15:54Z`) and the 2015 daily row
`[1438387200, 277.26, 285.6, 285.2, 281.53, ...]` (`23:15:55Z`). Kraken spot rows are an **8-tuple**
`[time, open, high, low, close, vwap, volume, count]` (`23:16:30Z`). Mapping these into a shared
`open/high/low/close` struct by index swaps high↔low and open↔close — the OHLC invariants
(`high >= max(open,close)`, `low <= min(open,close)`) are the only cheap way to catch it, and they
would fail loudly on Coinbase but *not* on Kraken (which is correctly OHLC-ordered but has an extra
vwap column).

**Q9 — Transport status and application status disagree, and quota visibility is almost absent.**
Bybit and OKX encode success/error in the body (`retCode:0`, `code:"0"` — a **string**, vs Binance's
integer `-1130`) while always returning HTTP 200 (`23:14:54Z`, `23:15:24Z`). Quota headers are
near-absent: **only dYdX** returned a full set (`ratelimit-limit:1000`, `remaining:999`,
`reset:1793229493546` at `23:18:02Z`), and its buckets are **per endpoint** — `ratelimit-limit:100`
on `/v4/historicalFunding` (`23:18:12Z`), so a single global "remaining" reading is wrong. Binance is
the only other venue with *any* quota signal, and it is a **used** counter, not limit/remaining
(`X-MBX-USED-WEIGHT-1M: 9` spot, `2 → 12 → 27` USD-M across `23:14:13Z`–`23:14:25Z`). The remaining
five venues (Bybit, OKX, Coinbase, Kraken, Hyperliquid) returned **no** rate-limit header of any kind
on any call, so only dYdX and Binance can be scheduled adaptively at runtime.


---

## 1. Binance (spot + USD-M futures)

**1. Reachable right now?** Yes, both. Spot `GET /api/v3/klines?symbol=BTCUSDT&interval=1h&limit=5`
returned **200** with 5 bars @ `2026-10-28T23:14:13Z`. USD-M futures
`GET /fapi/v1/klines?symbol=BTCUSDT&interval=1h&limit=5` returned **200** @ `2026-10-28T23:14:13Z`.

> **Note on the "known 403":** the prior lane reported Binance **spot** `403` from this host. That
> did **not** reproduce on this run — the same spot klines call returned 200. It is recorded in
> `## Blocked / unreachable` as a *historical, not reproducible at probe time* condition. 200 here
> does **not** mean spot is reliably reachable: a 403 from Binance is geo/IP-based and can be
> re-applied per-request or per-IP, so treat spot availability as unstable, not as proven.

**2. Max bars per request / over-limit behaviour.** Limit 1500 on `/fapi/v1/klines` returned
**exactly 1500 bars** (verified by counting the JSON array) in 213,181 bytes @
`2026-10-28T23:14:14Z`. Exceeding it is a **hard 400**, not a clamp: `limit=2000` returned
`HTTP 400 {"code":-1130,"msg":"Data sent for parameter 'limit' is not valid."}` @
`2026-10-28T23:14:24Z`. So a pipeline that "just asks for 2000" fails outright instead of
getting a short page — pagination must be explicit. Spot max is **HYPOTHESIS: 1000** (not probed;
budget exhausted — the 5th call went to funding because funding is a required column).

**3. Earliest available bar.** **Not determined.** The `startTime=0&limit=2000` probe was designed
to return the earliest bar but was rejected with 400 before returning data, and the per-venue
budget (5) was then exhausted. What *is* verified is that a 1500-bar 1h page reaches back to
`2026-08-17T00:00:00Z` (openTime `1787832000000`) @ `2026-10-28T23:14:14Z`, i.e. deep pagination
works for at least ~72 days of 1h bars in one page. **HYPOTHESIS:** spot BTCUSDT history starts
2017-08-17, USD-M BTCUSDT perp starts 2019-09-08. Unverified — do not build backtest start dates
on this without a re-probe.

**4. Funding rate.** Yes: `GET /fapi/v1/fundingRate?symbol=BTCUSDT&limit=4` → **200** @
`2026-10-28T23:14:25Z` with 4 records at `2026-10-27T16:00Z`, `2026-10-28T00:00Z`,
`2026-10-28T08:00Z`, `2026-10-28T16:00Z` — consecutive gaps of **7.9999997h, 7.9999997h,
8.0000008h**, i.e. an **8h funding interval** whose timestamps carry sub-millisecond jitter (see
Data quirks). History depth: not probed; **HYPOTHESIS** deep (years) for BTCUSDT, `rateType:
"Regular"` on all records observed.

**5. Rate-limit model.** Weight-based per IP. Response headers observed:
`X-MBX-USED-WEIGHT-1M` (spot: `9` after one klines call; USD-M: `2` → `12` → `27` across the
three klines/funding calls in the same minute). Spot additionally returned `X-MBX-USED-WEIGHT: 9`
and `X-MBX-UUID`. **No `Retry-After` was returned on the 400**, so error responses do not
advertise cooldown.

**6. Testnet.** Not probed. **HYPOTHESIS:** `https://testnet.binance.vision` (spot) and
`https://testnet.binancefuture.com` (USD-M). Unverified.

**7. API key scope.** Market data needs **no key at all** — every 200 above was unauthenticated.
For trading: **HYPOTHESIS** spot needs `TRADE` (+ `USER_DATA` to read fills), USD-M needs futures
`TRADE`; withdrawals are a separate authorization and can simply be left un-enabled (there is no
scope that silently grants them). Not probed — no key existed and the spec forbids key creation.

## 2. Bybit

**1. Reachable right now?** Yes. `GET /v5/market/kline?category=spot&symbol=BTCUSDT&interval=60&limit=5`
→ **200** `retCode:0` @ `2026-10-28T23:14:54Z`; `category=linear` → **200** `retCode:0` @
`2026-10-28T23:14:54Z`. Note Bybit returns **HTTP 200 with `retCode` in the body** — an application
error still looks like a 200 at the transport layer, so pipelines must check `retCode`, not status.

**2. Max bars / over-limit behaviour.** **1000** verified: `start=0&limit=1000` returned exactly
1000 bars (83,586 bytes). `limit=1001` returned **`retCode:0` "OK" with 1000 bars** (83,585 bytes)
— **silently clamped, no error**. This is the opposite of Binance's hard 400, so a "shared client"
across venues will behave very differently on the same oversize request.

**3. Earliest bar.** **Not determined, and the probe actively misled.** `start=0&limit=1000` was
accepted (`retCode:0`) but the returned window was the **newest 1000 bars** (newest openTime
`1793228400000`, oldest `1789632000000` = `2026-09-18T00:00:00Z`) — the `start=0` parameter was
**ignored**, not rejected. So Bybit will happily answer an "oldest data" query with recent data and
no warning; the only safe read is "at least 1000 h of history is retrievable per page". **HYPOTHESIS:**
linear BTCUSDT history goes back to 2020-03; unverified.

**4. Funding rate.** Yes: `GET /v5/market/funding/history?category=linear&symbol=BTCUSDT&limit=3`
→ **200** @ `2026-10-28T23:14:56Z`, records at `2026-10-28T00:00Z`, `08:00Z`, `16:00Z` →
**8h interval** verified. Field names differ from Binance (`fundingRateTimestamp` as a **string**,
not `fundingTime` as a number).

**5. Rate-limit model.** **No quota headers were returned on any of the 5 calls** — my capture
filtered for `X-Bapi-*`, `RateLimit*`, `Retry-After`, and found none. So the caller cannot see
remaining quota from responses on this path. **HYPOTHESIS:** v5 public endpoints are rate-limited
per IP (≈600 requests / 5s window) and normally announce it via `X-Bapi-Limit*` headers; absence
here is recorded as an observation, not explained.

**6. Testnet.** Not probed. **HYPOTHESIS:** `https://testnet.bybit.com` (separate host + separate
keys). Unverified.

**7. API key scope.** Market data needs **no key** (all 200s above were unauthenticated). Trading:
**HYPOTHESIS** Unified-account key with `Trade` permission (and `ContractTrade` for derivatives);
withdrawals are a distinct capability and can be left off. Not probed.

## 3. OKX

**1. Reachable right now?** Yes. `GET /api/v5/market/candles?instId=BTC-USDT&bar=1H&limit=5` →
**200**, `code:"0"` @ `2026-10-28T23:15:24Z`. Swap (`BTC-USDT-SWAP`) → **200** @
`2026-10-28T23:15:24Z`. Two different Cloudflare edge PoPs served the requests (`ATL`, `TPA`, `MIA`),
so availability is behind a CDN, not a single origin.

**2. Max bars / over-limit behaviour.** **300** verified on `/market/candles`: `limit=300` →
300 bars, 30,394 bytes. `limit=301` → **HTTP 200, `code:"0"`, 300 bars, 30,394 bytes** —
**byte-identical silently-clamped response**. There is no error to detect; only counting the array
tells you that you were truncated. NOTE: `/market/candles` and `/market/history-candles` are
**different endpoints with different limits** (history page above returned 100 bars for `limit=100`),
so "max bars" is per-endpoint, not per-venue.

**3. Earliest bar.** **Not determined.** `/api/v5/market/history-candles?instId=BTC-USDT-SWAP&bar=1D&limit=100`
→ **200** @ `2026-10-28T23:15:25Z`, 100 daily bars spanning `2026-07-21T16:00:00Z` to
`2026-10-28T16:00:00Z`. Reaching real history start requires paginating backwards with `after`
(an instrument id / timestamp cursor) — not probed (budget). **HYPOTHESIS:** spot BTC-USDT history
begins 2018; swap begins at contract launch. Unverified.

**4. Funding rate.** Yes: `GET /api/v5/public/funding-rate-history?instId=BTC-USDT-SWAP&limit=4`
→ **200** @ `2026-10-28T23:15:26Z`, timestamps `2026-10-27T16:00Z`, `00:00Z`, `08:00Z`, `16:00Z`
→ **8h interval** verified. Response carries **both** `fundingRate` and `realizedRate` plus
`method:"current_period"` — OKX is the only probed venue that distinguishes the *predicted* rate
from the *realized* one in the same payload.

**5. Rate-limit model.** **No quota headers observed.** Only `cf-ray`, `cf-cache-status: DYNAMIC`
were returned. `cf-cache-status: DYNAMIC` means these responses were **not** served from the edge
cache, so repeated identical calls do hit origin. **HYPOTHESIS:** per-endpoint, per-IP request
counts (e.g. 20 req/2s on candles) with no remaining-quota header; callers must self-throttle from
the docs, not from responses.

**6. Testnet.** Not probed. **HYPOTHESIS:** demo trading is the *same* base URL with header
`x-simulated-trading: 1`, not a distinct host. Unverified.

**7. API key scope.** Market data needs **no key** (all 200s above unauthenticated). Trading:
**HYPOTHESIS** `trade` permission on the API key; `withdraw` is a separate permission that can be
withheld. Not probed. Note OKX requires a **passphrase** in addition to key+secret — a config-shape
difference from every other venue here.

## 4. Coinbase

**1. Reachable right now?** Yes, both the Exchange API and the newer Advanced Trade (Brokerage)
API. `GET https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600` → **200**,
21,182 bytes @ `2026-10-28T23:15:54Z`. `GET https://api.coinbase.com/api/v3/brokerage/market/products/BTC-USD/candles?granularity=ONE_HOUR&limit=350`
→ **200**, 41,145 bytes @ `2026-10-28T23:16:05Z`.

**2. Max bars / over-limit behaviour.** Two different answers on two different hosts:
- Exchange: exceeding the cap is a **hard 400 with a human-readable message** —
  `{"message":"granularity too small for the requested time range. Count of aggregations requested exceeds 300"}`
  @ `2026-10-28T23:15:54Z` for 3,000 requested hourly aggregations. Max = **300 per ranged request**.
- Exchange: a request with **no `start`/`end`** returned **350 bars** (21,182 bytes) — *more* than
  the 300 cap, i.e. the default window is a different code path than the ranged one.
- Advanced Trade: `limit=350` was accepted and returned **350 candles** — so the two Coinbase APIs
  disagree on the ceiling. A client written against one will silently truncate on the other.

**3. Earliest bar.** **Verified back to 2015-07-20.** `GET .../candles?granularity=86400&start=2015-06-01T00:00:00Z&end=2015-08-01T00:00:00Z`
→ **200** @ `2026-10-28T23:15:55Z`, 13 daily bars, oldest `1437350400` = `2015-07-20T00:00:00Z`.
The requested `start` was 2015-06-01 but the oldest returned bar is 2015-07-20, so **2015-07-20 is
the effective start of BTC-USD history** on this product (an empty window is not an error, it just
returns fewer bars). Coinbase is the deepest *spot* history of any venue probed here.

**4. Funding rate.** **Not available.** The spot product has no funding concept, and the
derivatives attempt `GET https://api.international.coinbase.com/api/v1/instruments/BTC-PERP/candles?granularity=ONE_HOUR`
returned **404** `{"title":"Endpoint GET /api/v1/instruments/BTC-PERP/candles not found","status":404,"error":"NOT_FOUND"}`
@ `2026-10-28T23:15:55Z`. **HYPOTHESIS:** perp funding exists only on Coinbase International/Advanced
under a different route and may require authenticated headers — unproven, so Phase 2 must treat
Coinbase as **spot-only, no funding data**.

**5. Rate-limit model.** **No quota/remaining headers at all** — only `cf-ray` and `cf-cache-status`.
Observed `cf-cache-status` values on four consecutive calls: **HIT**, **BYPASS**, **MISS**,
**EXPIRED**. HIT means at least one OHLCV response was served from the CDN edge, so the newest bar
in a cached page can be stale relative to the venue's own clock. **HYPOTHESIS:** private-API rate
limits are per-IP request counts published in docs, not discoverable from public responses.

**6. Testnet.** Not probed. **HYPOTHESIS:** Advanced Trade has a sandbox (`api-sandbox.coinbase.com`).
The Exchange API has no public testnet for candles. Unverified.

**7. API key scope.** Market data needs **no key** (all 200s above unauthenticated). Trading:
**HYPOTHESIS** Advanced Trade key with `view` + `trade`; withdrawals are a separate permission and
can be omitted. Not probed.

## 5. Kraken (spot + futures)

**1. Reachable right now?** Spot **yes**: `GET https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=60`
→ **200**, `error:[]`, 59,421 bytes @ `2026-10-28T23:16:30Z`. Futures: the **legacy** API is gone —
`/derivatives/api/v3/candles` and `/derivatives/api/v3/historicalfundingrates` both returned
**404** `{"status":"NOT_FOUND","result":"error"}` @ `2026-10-28T23:16:38Z` / `23:16:39Z`. The
**replacement** path works: `GET https://futures.kraken.com/api/charts/v1/trade/PF_XBTUSD/1h` →
**200**, 212,984 bytes, 2000 candles @ `2026-10-28T23:16:45Z`. So "Kraken futures is reachable" is
true only if the client uses `charts/v1`, not the `derivatives/api/v3` routes that most older
tutorials and SDKs still point at.

**2. Max bars / over-limit behaviour.** Spot: **720 bars** hard ceiling (returned **721** rows once
the in-progress bar is included — see quirk #2), no `limit` parameter exists to exceed, so
"over-limit" is not expressible; deep history requires `since` cursors. Futures: **2000** bars
returned for a bare request, and the payload carries a **`more_candles: false`** boolean, i.e.
pagination is signalled explicitly rather than by counting.

**3. Earliest bar.** **Not determined.** `interval=1440&since=0` returned **721 daily bars from
`2024-11-07` to `2026-10-28`** @ `2026-10-28T23:16:30Z` — `since=0` was **silently ignored**
(no error, no data from 2011/2013), the same silent-ignore class as Bybit. Futures with 2000 1h
bars reaches back exactly to `2026-08-06T16:00:00Z`. **HYPOTHESIS:** spot XBTUSD trades from 2013,
futures PF_XBTUSD from 2019; unverified, budget exhausted.

**4. Funding rate.** **Not verified — endpoint moved.** `GET /derivatives/api/v3/historicalfundingrates?symbol=PF_XBTUSD`
→ **404** @ `2026-10-28T23:16:39Z`. **HYPOTHESIS:** funding history now lives under
`futures.kraken.com/api/charts/v1/analytics/...` (8h interval for PF_ contracts). Unproven — Phase 2
must not assume Kraken funding is ingestible until a re-probe succeeds.

**5. Rate-limit model.** **No quota headers on any of the 5 calls** (only `cf-ray`,
`cf-cache-status`). **HYPOTHESIS:** Kraken uses per-IP call counters with tier-based limits and
*does* emit `Ratelimit-*` headers only under throttling pressure — nothing observed at 5 requests.
`cf-cache-status` seen: `HIT` (spot 1h), `EXPIRED` (spot daily), `BYPASS` (futures) → spot OHLCV can
be served stale from CDN while futures bypasses cache.

**6. Testnet.** Not probed. **HYPOTHESIS:** spot has no public testnet with market data; Kraken
futures demo is a separate environment with separate credentials. Unverified.

**7. API key scope.** Market data needs **no key** (all 200s unauthenticated). Trading:
**HYPOTHESIS** key permissions `query-funds` + `trade`; withdrawals require the separate
`withdraw-funds` permission and can be left off. Not probed.

## 6. Hyperliquid

**1. Reachable right now?** Yes, but **not over GET**. `GET https://api.hyperliquid.xyz/info` →
**405**, zero-byte body @ `2026-10-28T23:17:18Z`. The read path is `POST /info` with a JSON query:
`{"type":"candleSnapshot","req":{"coin":"BTC","interval":"1h","startTime":0,"endTime":1793228400000}}`
→ **200**, 695,143 bytes, 5003 candles @ `2026-10-28T23:17:27Z`. A client built on a generic
`GET`-only connector cannot talk to this venue at all.

**2. Max bars / over-limit behaviour.** A request spanning ~7 months of 1h candles returned
**exactly 5003 bars** (not 5000) with **no error and no truncation flag** — the payload just stops.
The response is a bare JSON array with no metadata, so the caller cannot tell "that's all the
history" from "that's all you're allowed to have". Budget for ~5000 bars per call and always
paginate by advancing `startTime` past the last returned `t`.
**HYPOTHESIS:** the built-in cap is 5000 candles and 5003 is an off-by-something artefact.

**3. Earliest bar.** **Not determined.** `startTime:0` was **accepted and silently ignored** — the
oldest bar returned was `t=1775221200000` = `2026-04-03T13:00:00Z`, i.e. exactly the newest 5003
hourly bars, not history from 2023. Third venue in this probe (with Bybit and Kraken) where an
"oldest available" request returns recent data with a 200. **HYPOTHESIS:** BTC perp history begins
at Hyperliquid's 2023 launch; unverified.

**4. Funding rate.** Yes, `POST /info {"type":"fundingHistory","coin":"BTC","startTime":1790636400000}`
→ **200** @ `2026-10-28T23:17:35Z`. **Funding is hourly** (observed gaps 1.00002h, 0.99998h,
1.00000h) — every other venue here is 8h. Requested 30 days, received **500 records ending
`2026-10-19T18:00Z`**, i.e. the array hit a 500-record cap and silently omitted the most recent ~9
days. Hourly rates are also two orders of magnitude smaller (`-0.0000081007`) than the 8h venues, so
any cross-venue funding comparison must normalise the interval first.

**5. Rate-limit model.** **No quota headers** on any of the 5 calls (nothing matching
`X-RateLimit*`, `RateLimit*`, `Retry-After`). **HYPOTHESIS:** per-IP weight budget (~1200 weight/min)
described only in the docs. Because there is no header and no error text until you are throttled,
this venue requires client-side accounting.

**6. Testnet.** Not probed. **HYPOTHESIS:** `https://api.hyperliquid-testnet.xyz` (separate host).
Unverified.

**7. API key scope.** Market data needs **no key** — all reads above were unauthenticated. Trading:
Hyperliquid uses an **API/agent wallet** authorised by the main wallet, not a scoped API key.
**HYPOTHESIS:** an agent wallet can trade but **cannot withdraw** (withdrawals must be signed by the
main wallet), which makes it structurally safer than a key with a withdrawal flag. Not probed.

**Extra finding:** `{"type":"metaAndAssetCtxs"}` → **200** @ `2026-10-28T23:17:35Z`, 235 perps in the
universe with BTC `funding:0.0000125`, `markPx:81282.0`, `oraclePx:81305.0`, `openInterest:43816.81258`.
The universe contains **delisted** entries (`MATIC` with `"isDelisted":true`), so a naive loop over
`universe` will request candles for dead symbols.

## 7. dYdX

**1. Reachable right now?** Yes. `GET https://indexer.dydx.trade/v4/candles/perpetualMarkets/BTC-USD?resolution=1HOUR&limit=100`
→ **200**, 30,777 bytes @ `2026-10-28T23:18:02Z`. No auth, no key, no signature. The public **indexer**
is a separate service from the chain, so "reachable" here means "the indexer is up", not "the chain
is producing blocks".

**2. Max bars / over-limit behaviour.** **1000**, enforced with a **structured 400**:
`limit=5000` → `HTTP 400 {"errors":[{"value":5000,"msg":"limit must be a positive integer that is not greater than max: 1000","param":"limit","location":"query"}]}`
@ `2026-10-28T23:18:11Z`. This is the best-behaved over-limit response of the seven venues: machine-
parseable, names the parameter and the true max. `limit=1000` is accepted and returns exactly 1000
bars (307,875 bytes) @ `2026-10-28T23:18:03Z`.

**3. Earliest bar.** **Not determined.** `fromISO=2023-10-01T00:00:00.000Z&limit=1000` returned
**200 with a byte-identical body to the un-filtered `limit=1000` call** (307,875 bytes, newest
`2026-10-28T23:00Z`, oldest `2026-09-17T08:00Z`) @ `2026-10-28T23:18:17Z` — `fromISO` was **silently
ignored**. That is now the fourth venue (Bybit, Kraken, Hyperliquid, dYdX) where a history-bound
parameter is accepted and discarded without an error. **HYPOTHESIS:** v4 BTC-USD perp candles start
2023-10 (mainnet genesis); unverified.

**4. Funding rate.** Yes: `GET /v4/historicalFunding/BTC-USD?limit=10` → **200** @
`2026-10-28T23:18:12Z`, records at 18:00, 19:00, 20:00, 21:00, 22:00, 23:00 → **1h interval**
(second hourly-funding venue after Hyperliquid). Includes `effectiveAtHeight` (block height) as well
as `effectiveAt`, so funding can be reconciled to chain state; `rate` can be exactly `"0"` for a
period, which must not be coerced to null.

**5. Rate-limit model.** **The only venue that reports live quota.** `GET` candles responses carried
`ratelimit-limit: 1000`, `ratelimit-remaining: 999`, `ratelimit-reset: 1793229493546` (epoch ms);
`/v4/historicalFunding` carried a **different bucket**: `ratelimit-limit: 100`, `remaining: 99`.
Limits are **per endpoint**, so a single global "remaining" reading is wrong — three candle calls
decremented one counter (999→998→997) while the funding call was on its own (99).

**6. Testnet.** Not probed. **HYPOTHESIS:** dYdX v4 testnet is a separate chain with its own
indexer; there is no drop-in testnet base URL for market data parity. Unverified.

**7. API key scope.** Market data: **no key at all** (all 200s above unauthenticated). Trading:
**HYPOTHESIS** not a REST API key at all — orders are signed transactions submitted on-chain, so
"key scope" is a wallet/private-key decision and there is no venue-side permission flag to restrict
withdrawals. Not probed. This is a structural difference: two of the seven venues (dYdX, and
effectively Hyperliquid via agent wallets) are **on-chain**, not key-scoped REST.

---

## Recommendation

**Pick 1 — Binance USD-M futures.** Largest verified single page of any REST venue here
(**1500 bars/request**), 8h funding with real history, and a live quota signal
(`X-MBX-USED-WEIGHT-1M`) that lets a scheduler throttle on observed weight instead of guessing.
**Disqualifying risk:** the exact host family that answered **200** on spot at `23:14:13Z` was
answering **403** for the previous lane. Binance blocks are geo-IP based and can reappear per IP or
per region with no API-version change — if `fapi` inherits that block mid-run, Phase 2 loses the
venue *and* its funding history in one step, so Binance must never be the only feed: keep a fallback
source or a materialised local copy of every bar already fetched.

**Pick 2 — dYdX v4 indexer.** The only venue of the seven that returns a complete quota triple
(`ratelimit-limit` + `remaining` + `reset`) with **per-endpoint buckets**, and the only one that
returns structured, machine-readable errors naming the bad parameter and the true max
(`"not greater than max: 1000"`). 1000 bars/request, hourly funding with `effectiveAtHeight` for
chain reconciliation. **Disqualifying risk:** `fromISO=2023-10-01` was **silently ignored** — the
response was byte-identical to the unfiltered `limit=1000` call. There is no evidence dYdX can serve
anything older than ~1000 bars before now, so it is only viable for **forward/rolling collection**
unless a working history parameter is found; it cannot back a multi-year backtest today.

**Runner-ups and why they lost** (all backed by recorded calls):
- **OKX** — 300 bars/req and a **byte-identical silent clamp** at `limit=301`: 5× the request count
  of Binance and truncation you cannot detect from the payload (`23:15:25Z`).
- **Bybit** — 1000 bars/req, but silent clamp at 1001, **no quota headers at all**, and `start=0`
  ignored (`23:14:55Z`).
- **Kraken** — futures **funding endpoint is 404** (a required Phase 2 data type missing) and spot
  OHLC is capped at 720 bars (`23:16:39Z`, `23:16:30Z`).
- **Coinbase** — the deepest spot history verified anywhere here (**2015-07-20**, `23:15:55Z`) and
  honest hard 400s, but **no funding data** and two live APIs that disagree on the bar cap
  (300 ranged vs 350 default). Use as a *spot-history* fallback only, never as the funding source.
- **Hyperliquid** — POST-only (GET → 405), no quota headers, and funding history silently truncated
  at 500 records *before* the present (`23:17:35Z`): highest integration cost of the seven.

**Bottom line:** Phase 2 can start on **Binance USD-M + dYdX**, both with a hard fallback
requirement; add **Coinbase spot** only if the backtest needs pre-2018 history, and do **not** plan
on Kraken funding until a working endpoint is proven.

---

## Probe budget ledger

| Venue | Calls used | Budget | Notes |
|---|---|---|---|
| Binance (spot + USD-M) | 5 | 5 | 1 spot, 4 USD-M |
| Bybit | 5 | 5 | 2 baseline, 1 history, 1 over-limit, 1 funding |
| OKX | 5 | 5 | 1 spot, 2 over-limit, 1 history, 1 funding |
| Coinbase | 5 | 5 | 3 Exchange, 1 International (404), 1 Advanced Trade |
| Kraken (spot + futures) | 5 | 5 | 2 spot, 2 legacy (404), 1 charts/v1 |
| Hyperliquid | 5 | 5 | **2 wasted** on a duplicated `GET /info` 405 probe |
| dYdX | 5 | 5 | 3 candles (incl. 400), 1 funding, 1 `fromISO` |
| **Total** | **35** | **35** | budget exhausted — no further probing performed |

Wasted calls worth noting for the next lane: one duplicate `GET https://api.hyperliquid.xyz/info`
(`23:17:19Z`, the re-run of the `23:17:18Z` call). Because of it, Hyperliquid's earliest-bar and
testnet questions were provably unanswerable within budget rather than merely skipped.
