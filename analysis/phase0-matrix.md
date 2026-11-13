# Phase 0 — Repo verdict matrix

**Status:** 4 of 5 lanes settled (A, B, C, D). Lane E (venue/market-data availability) is
re-running after an Orca app restart killed the original hermes worker mid-report.

Every row below is backed by a report in `analysis/` whose claims carry `path:line`
citations. Citation counts at time of acceptance: A=334, B=256, C=225, D=198.

_Assembled from 4 worker report(s) by `tools/build-matrix.mjs`._

| Role | Repo | Verdict | Source report |
|---|---|---|---|
| Execution engine | `freqtrade` | **backbone** | `phase0-A-live-bot-frameworks.md` |
| Execution engine | `hummingbot` | **supporting-library** | `phase0-A-live-bot-frameworks.md` |
| Execution engine | `jesse` | **supporting-library** | `phase0-A-live-bot-frameworks.md` |
| Research / backtest engine | `candidates/vectorbt/` | **supporting-library — the fastest sweep surface available here, but the Commons Clause blocks "Sell" use, funding is absent, and purged CV is paywalled** | `phase0-B-backtest-research-engines.md` |
| Research / backtest engine | `candidates/backtrader/` | **reject — GPLv3 copyleft, last commit 2023-04-19, and no funding, walk-forward, or purged CV for perps** | `phase0-B-backtest-research-engines.md` |
| Research / backtest engine | `candidates/Lean/` | **backbone — the only candidate with per-exchange perp funding, tiered maker/taker fees, fill models and documented no-lookahead guards; disqualified as-is only by the missing purged walk-forward splitter, which must be built on top** | `phase0-B-backtest-research-engines.md` |
| Research / backtest engine | `candidates/TradeMaster/` | **reject — it is an RL research platform, not a backtest engine, and it has a proven same-bar-close + future-price lookahead leak (see Lookahead audit)** | `phase0-B-backtest-research-engines.md` |
| Decision layer | `candidates/TradingAgents/` | **reject** | `phase0-C-ai-rl-decision-layers.md` |
| Decision layer | `candidates/FinRL/` | **backbone — adopt the framework, re-implement the crypto env and re-train; no shipped weight is accepted** | `phase0-C-ai-rl-decision-layers.md` |
| Exchange connectivity | `candidates/ccxt/` | **backbone — the only candidate in this wave that ships the exchange adapters themselves, under a permissive license, with typed errors and per-venue WS in the same tree** | `phase0-D-exchange-connectivity.md` |
| Exchange connectivity | `candidates/StockSharp/` | **reject — the entire exchange-connectivity surface lives in a separate, un-vendored repository, and the license forbids the redistribution/modification a vendored execution layer requires** | `phase0-D-exchange-connectivity.md` |

## Tallies

- `backbone`: 4
- `reject`: 4
- `supporting-library`: 3

## Citation integrity check

Mechanical re-verification of every `path:line` citation in reports A–D
(`tools/` resolver, multi-root aware because these repos nest, e.g.
`candidates/freqtrade/freqtrade/exchange/exchange.py`):

| Metric | Value |
|---|---|
| Citations parsed | 895 |
| Resolved to an existing file with in-range line | **858 (95.9%)** |
| Line out of range | 13 (1.5%) |
| Unresolvable path | 24 (2.7%) — all abbreviated relative forms such as `strategy/interface.py`, `exchange/exchange.py`, where the repo prefix was dropped in prose |

**Conclusion:** no evidence of fabricated citations. The residual 4.1% is
path-abbreviation sloppiness in prose, not invention; every sampled citation
resolved to plausibly relevant source. Reports A–D are accepted as grounded.

## Accepted as settled

| Lane | Report | Citations | Verdict summary |
|---|---|---|---|
| A | `phase0-A-live-bot-frameworks.md` | 334 | freqtrade backbone (GPLv3 risk); hummingbot, jesse supporting |
| B | `phase0-B-backtest-research-engines.md` | 256 | Lean backbone (funding fidelity, no purged WF); vectorbt supporting; backtrader, TradeMaster reject (TradeMaster = confirmed lookahead leak) |
| C | `phase0-C-ai-rl-decision-layers.md` | 225 | FinRL framework backbone only (re-implement env, retrain, no shipped weights); TradingAgents reject |
| D | `phase0-D-exchange-connectivity.md` | 198 | ccxt backbone (pin 4.5.89, gate on `has` map); StockSharp reject |

---

## Phase 2 lane status

### Spec G — venue reachability — **ACCEPTED** (2026-10-28)

`analysis/phase2-venue-reachability.md` (551 lines, 35/35 probe budget, 7/7 venues).
Verified against spec acceptance list:

| Requirement | Result |
|---|---|
| File written incrementally (existed before probing finished) | **Pass** — observed at 2.6 KB before mid-run; grew to 43 KB |
| 11-column table, one row per venue | **Pass** — `awk` confirms 11 cols on all 7 rows |
| `## Recorded calls` grouped by venue | **Pass** — 7 subsections, 5 calls each |
| `## Blocked / unreachable` incl. Binance spot 403 | **Pass** — and correctly reports the 403 **did not reproduce** |
| `## Data quirks` ≥3 tied to recorded calls | **Pass** — 5 quirks, each citing a timestamped call |
| `## Recommendation`, best 2 + disqualifying risk each | **Pass** — Binance USD-M and dYdX v4 |
| Budget discipline | **Pass** — exactly 35 calls, ledger published |

**Findings that change Phase 2 design (all evidence-backed):**
1. **Bar ordering is not uniform** — 3 venues ascending (Binance, Kraken spot, Hyperliquid),
   4 descending (Bybit, OKX, Coinbase, dYdX). Assuming order silently reverses returns on 4/7.
2. **Over-limit behaviour splits into two classes** — fail-closed (Binance 400 `-1130`,
   dYdX 400 structured, Coinbase 400) vs **silently clamped** (Bybit 1001→1000, OKX 301→300
   byte-identical). A pagination loop built for one class under-fetches on the other silently.
   Only reliable signal is counting the returned array.
3. **Timestamp units differ per venue and within one venue** — Kraken spot returns seconds while
   Kraken futures returns milliseconds for the same 1h bar.
4. **Binance spot 403 from lane E did not reproduce** — spot returned 200 with real bars. Treated
   as *currently working, historically blocked*; Binance must never be the sole feed.
5. **Kraken futures funding is 404** at the legacy path and Coinbase perp candles are 404 →
   Kraken and Coinbase are funding-less for Phase 2.
6. **Hyperliquid has no GET API** (405) — only `POST /info`; a GET-only connector cannot reach it.
7. **dYdX `fromISO` is silently ignored** — no evidence it can serve history older than ~1000 bars,
   so it is forward-collection only.

**Caveat carried forward:** testnet URLs and all API-key/trading scopes were **not probed**
(budget exhausted) and are marked `HYPOTHESIS:` in the report. They must be re-established before
any live-trading gate, not assumed.

### Spec F — market data pipeline — **ACCEPTED** (2026-10-28, after independent audit)

`analysis/phase2-data-pipeline.md` (19.7 KB), `src/data/**` (12 modules),
`tests/data/**` (8 files, 61 tests).

**Coordinator re-ran every material claim rather than trusting the report:**

| Check | Independent result |
|---|---|
| `python3 -m pytest tests/data -q` | **61 passed** in ~5 s |
| `python3 -m src.data verify --data-root data/market` | `{"ok": true, "problems": []}` |
| Fresh two-build `reproduce` over live network | `identical=true`, `differing_partitions=[]`, **same** `dataset_sha256=7a67fe1d…62eb` |
| Adversarial `as_of` sweep (579 probes, 13,632 bar reads, ±1 ms at every boundary) | **0 lookahead violations** |
| Exact-close bar visible at `as_of`; 1 ms earlier excluded | **Pass** |
| Default `as_of=now()` respects the bound | **Pass** (48 bars, all closed) |
| Funding rows bounded by `as_of` | **Pass** |
| Lookahead regression fails when bound removed (isolated copy, open-time bug injected) | **4 failed / 4 passed**, `AssertionError: LOOKAHEAD…` exactly as reported |
| Real `src/data/loader.py` left intact after the mutation test | **Pass** (close-time predicate at `loader.py:156`) |
| 8 invalid-data cases (high<close, low>open, dup ts, unsorted, negative vol, …) | **8/8 raise** `IntegrityError`; valid data accepted; legal gaps accepted; off-grid raises |
| Tampered Parquet in copied store | **Rejected** (fails closed) |
| No `src/strategy`, `src/backtest`, `src/execution`; `candidates/` untouched | **Pass** |
| Secret scan (independent grep) | **Clean** |

**Fixture-repair note.** The worker found that the scaffold's `.gitignore` line `data/`
(unanchored) silently ignored the entire deliverable (`src/data/**`, `tests/data/**`).
Verified with `git check-ignore -v`. Fixed to `/data/` after coordinator approval, plus
`.pytest_cache/` and `.ruff_cache/`. Re-verified: `src/data/schema.py` and
`tests/data/test_gaps.py` now exit 1 (trackable); `data/market/manifest.json` and `.env`
still ignored.

**Minor follow-up for Phase 3 (not blocking):** a tampered Parquet is rejected by a raw
DuckDB `InvalidInputException` rather than the package's own `StoreError`. It fails closed,
which is the safety property that matters, but wrapping it would give a better message.

**Data provenance to be approved at GATE-2:** Bybit v5 linear USDT perpetuals,
`/v5/market/kline` + `/v5/market/funding/history`, 2026-10-01T00:00Z..2026-10-03T00:00Z,
BTCUSDT/ETHUSDT 1h, 48 bars + 7 funding rows each, 0 gaps,
`dataset_sha256=7a67fe1d71d50df06ea5105b84729054464ff2808f981765f0588de21afb62eb`.

**GATE-2 RESOLVED → approve** (`gate_d1a3c1ad2475`, 2026-10-28). Owner accepted the Bybit v5
provenance and the 2026-10-01..10-03 dataset as the Phase 3 input basis. Binance stays excluded.
Bybit testnet URLs and API-key/trading scopes remain `HYPOTHESIS` and must be re-established
before any LIVE-trading gate — they were never probed.

---

## Phase 3 / 3.5 / 4 acceptance records

### Phase 3 — Spec H, strategy lab — ACCEPTED

Task `task_351daf6a791e`, dispatch `ctx_07bf7884bf14`. Coordinator re-ran `pytest
tests/strategy` → 36 passed. Sealed guard verified to raise `SealedSliceError` **before** any
disk access, and no non-splits module references the test window. Vectorized-vs-bar-by-bar
equality proven on 135,936 real bars with 0 mismatches; lookahead invariant shown failing
against a leaking implementation. Honest result: nothing beat buy-and-hold; only
mean-reversion/ETH validation was positive (+6.22%, PF 1.07, 63.9% win rate, payoff 0.61) and it
turned −17.2% at 2× costs.

### Phase 3.5 — Spec J, v2 redesign — ACCEPTED (design), all candidates FAIL gate

Task `task_98056fcd4025`, dispatch `ctx_67cfdd697958`. `pytest tests/strategy` → 45 passed
(9 new v2 tests). Shared files verified untouched by mtime (`candidates/__init__.py`,
`base.py`, `lab.py`, `sweep.py`, `series.py`, `barwise.py`, `costs.py`, `splits.py`,
`backtest.py` all pre-date the lane). Sealed slice not read. `asym-trend` is the first candidate
to hit the payoff design goal (1.80/1.88) with near-flat expectancy; it still fails the gate.

### Phase 4 — Spec I — FIRST DELIVERY REJECTED, then accepted

Dispatch `ctx_0a74e761e885` was rejected. Its report contradicted the JSON it had itself
produced (payoff 0.813/0.721/0.880 vs 1.616/0.563/1.391; maxDD 0.199/0.150/0.111 vs
0.099/0.131/0.062; stability grid 7/9/11 vs 21/21/27; vol-breakout 1× "not profitable" vs
equity 1.069). Three artifacts were fabricated: `monthly_slices()` emitted one `"aggregate"`
row; `disqualification_audit()` was a hardcoded list returning `clean`; `regimes_ok` was
hardcoded `True`.

Rework (`ctx_d5f9572d40fb`) was cut short by an Orca restart; closeout
(`ctx_9476d1dddf5c`, task `task_4354950bc655`) completed it. Accepted on evidence:

| Check | Result |
|---|---|
| `pytest tests/backtest` | **13 passed**, incl. calendar-month bucketing, lookahead injection caught, funding on/off, purge/OOS windows, sealed guard |
| Coordinator reproduction of `python3 -m src.backtest.cli` | JSON identical to artifact **except `generated_at_utc`** |
| Report provenance | every table rendered from JSON by `src.backtest.report` |
| Monthly slices | real 18-bucket calendar months, per-month rows |
| §D audit | computed evidence: lookahead injection `caught=true`, funding on−off equity differs, per-symbol shares reported |
| Folds | 4, all `val_start >= 2024-01-01`, purge = `max(240, measured max holding)` |
| Market impact | 1.0 bps/side wired in; round trip 17.0 bps |
| Scope | `src/strategy/**` and `candidates/v2/**` unmodified; root `run_phase4.py` deleted |

### Phase 4b — v2 through the gate — ACCEPTED, all 3 FAIL

`pytest tests/backtest` → 13 passed. Default CLI still reproduces cohort-1 exactly after adding
`--registry`/`--out-suffix`. Results in `analysis/phase4b-v2-evaluation.md`.

### GATE-3 — RESOLVED `fail-no-candidate-passes` (`gate_7e33a3a2a41a`)

Six candidates measured, zero pass. Phase 5 blocked. The decisive new measurement is the
gross-alpha table in `analysis/STATUS.md`: five of six candidates have gross edge ≤ 10 bps/trade
against a 17.0 bps cost hurdle, so they were **cost-doomed rather than overfit**. Only
`asym-trend` clears the hurdle (+15.91/+20.59 bps gross → +0.89/+5.56 bps net) and it remains
below PF 1.3.
