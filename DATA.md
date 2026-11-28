# DATA.md — local data dictionary

These are the three local Bybit stores used by the research record. They are **source data for
audits, not a distributable dataset**. Bybit's redistribution terms were checked on 2026-11-28;
the conclusion is recorded in the dated review below. This document does not authorise publication.
Raw Parquet is not copied into documentation, reports or templates.

Manifests and schemas are the authority: [`data/history/manifest.json`](data/history/manifest.json),
[`data/spot/manifest.json`](data/spot/manifest.json), [`data/market/manifest.json`](data/market/manifest.json),
and the shared [`data/history/schema.json`](data/history/schema.json) (byte-identical to
`data/spot/schema.json` and `data/market/schema.json`).

## Stores

| Store | Category | Symbols | Bars (BTC / ETH) | Funding settlements (BTC / ETH) | `dataset_sha256` | `gap_policy` |
|---|---|---|---|---|---|---|
| `data/history` | linear USDT perp | BTCUSDT, ETHUSDT | 56,976 / 48,624 | 7,123 / 6,513 | sha256: `cddf42af1561a5551c62155b42b2b40e633469f675abb3a3e0544d9230e02563` | `report` |
| `data/spot` | spot | BTCUSDT, ETHUSDT | 45,924 / 45,924 | none (spot store) | sha256: `0ad9da77c4654b42c1a916627310b1330ef7e13d8b61df022058c13b6efd2609` | `report` |
| `data/market` | linear USDT perp | BTCUSDT, ETHUSDT | 48 / 48 | 7 / 7 | sha256: `7a67fe1d71d50df06ea5105b84729054464ff2808f981765f0588de21afb62eb` | `reject` |

`data/history` and `data/spot` carry full history; `data/market` is a short incremental window
whose range begins where the history range ends. All three are Bybit v5 public REST data with no
authentication and no credentials read. Bar interval is 1h; funding is recorded at settlement.
`dataset_sha256` is the store-level checksum; per-file content and file checksums are below.

### Per-file checksums

| Store | Kind | Symbol | Rows | `sha256_content` |
|---|---|---|---|---|
| `data/history` | bars | BTCUSDT | 56,976 | sha256: `4249e69a6b6862a526ea5c640a0e345c2c64748f4c42ba2ffb5007353c5432a7` |
| `data/history` | funding | BTCUSDT | 7,123 | sha256: `0fc2bf087f29c2a10c81f40be15c219cac0c2665cdd62cfb3c2425ca2b6b24a2` |
| `data/history` | bars | ETHUSDT | 48,624 | sha256: `511bc021238c98ef76d54f464682ce8da3c6dbff66369d38d95c6ecab8ce6aa1` |
| `data/history` | funding | ETHUSDT | 6,513 | sha256: `621e39d4c3cb55d0027551c109bf53e92cc84245aae11b90247ab8b47339481a` |
| `data/spot` | bars | BTCUSDT | 45,924 | sha256: `4ae83abff82011a582638daf4138bd1ad7f04882aafab8407f55d7df1ac48a65` |
| `data/spot` | bars | ETHUSDT | 45,924 | sha256: `b820a8cfd2c5bdc14bbe21d723adf12ca8adca8bd7a493de9ccf4332b36f13a6` |
| `data/market` | bars | BTCUSDT | 48 | sha256: `de534e85079df18efa84a95790918ecdfb3dd188a71a108f4eee55db81586cb4` |
| `data/market` | funding | BTCUSDT | 7 | sha256: `a90e53ce85177769cd0d7caa8062a38b5e5296a5a3c0393a940d1ee434a30ee6` |
| `data/market` | bars | ETHUSDT | 48 | sha256: `824ab5f751ec6449cd117bb597f486e54d0115e6aee5aef65fdb7587f8befd5f` |
| `data/market` | funding | ETHUSDT | 7 | sha256: `43742bd00725832f23213ac2d3c1eeb98612d90b4abaafc7388c629e6afbca3b` |

Each manifest also records `sha256_file` over the Parquet bytes; use the manifest when verifying
files rather than trusting this table. Checksums are `sha256` over canonical row text (content)
and over the Parquet file bytes (file).

## Schema (schema_version 1, all three stores)

Partition layout: `schema_version=<v>/venue=<venue>/symbol=<symbol>/timeframe=<timeframe>`.

| Dataset | Column | Type | Meaning |
|---|---|---|---|
| bars | `open_time_ms` | BIGINT | primary key; one OHLCV bar per open time |
| bars | `close_time_ms` | BIGINT | `open_time_ms + timeframe_ms` (exclusive boundary) |
| bars | `open`, `high`, `low`, `close` | DOUBLE | OHLC prices |
| bars | `volume` | DOUBLE | base units |
| bars | `synthetic` | BOOLEAN | marks a forward-filled bar; check it, never assume |
| funding | `funding_time_ms` | BIGINT | primary key; one realised rate per settlement |
| funding | `funding_rate` | DOUBLE | funding rate at that settlement |

Time semantics: a bar is visible at `as_of` iff `close_time_ms <= as_of_ms` — deliberately not the
venue's inclusive last-trade millisecond. A funding row is visible iff
`funding_time_ms <= as_of_ms`. The default gap policy is `reject`: gaps are reported and the build
fails; forward-fill is opt-in only. The spot store was built with `gap_policy: report` and **zero
synthetic bars**; `data/history` also records `report`, while `data/market` records `reject`.

## Known gap and seal state

Spot records start `2021-07-05T12:00Z` against a requested `2021-06-01`, a documented **34.5-day
leading listing gap**. It is **reported, not filled** (`gap_policy: report`, zero synthetic bars).
Because the default is `gap_policy=reject`, the byte-identity `reproduce` check cannot run on that
leading gap; the spot build is verified by `verify` plus content checksums instead. Spot and perp
partition checksums differ for both symbols, so the earlier category-plumbing defect is not
present on disk.

Authoritative splits ([`README.md`](README.md),
[`analysis/STATUS.md`](analysis/STATUS.md)):

| Split | Window | State |
|---|---|---|
| train | `2021-06-01 .. 2024-01-01` | calibration |
| validation | `2024-01-01 .. 2025-07-01` | evaluation in both closed programs |
| test | `2025-07-01 .. 2026-10-01` | **sealed — never read** |

## Publication warning

Bybit redistribution terms were checked on 2026-11-28; until written Bybit consent is obtained, no
Parquet from these stores may be published or shared. Keep Parquet gitignored, ship manifests and
checksums rather than raw files, and do not copy raw Parquet into reports, templates or the
validation-service deliverables. The measured results that use these stores are published as
negative results:
[`docs/publication/01-directional-negative-result.md`](docs/publication/01-directional-negative-result.md)
and [`docs/publication/02-carry-negative-result.md`](docs/publication/02-carry-negative-result.md).

## Redistribution review (2026-11-28)

A read-only check of Bybit's official terms was completed on 2026-11-28:

- [Bybit API Terms & Conditions](https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf)
  — §5.1 grants a limited, non-exclusive, non-sublicensable licence with no rights over content IP;
  §6.7 prohibits repackaging or reselling API/Service Data; §6.9 prohibits commercial exploitation
  of the APIs.
- [Bybit General Terms & Conditions](https://www.bybit.com/common-static/compliance/legal/BYBIT/865a7c292f3e8f9ef497ea2b75e119bf.pdf)
  — §7.1(b) provides that Material is for the user only and is not to be further distributed
  without written consent.

**Conclusion:** Parquet from these stores stays private. No Parquet publication, dataset sale or
redistribution is authorised without written Bybit consent; only manifests, schemas and checksums
are shared. The published case studies contain sourced aggregates and no raw Parquet. This is a
read-only operational summary, not legal advice.
