# Fit assessment — Delta-Neutral Funding & Basis Arbitrage Engine

**Date:** 2026-11-10
**Question:** can the new project directive be run on the current Orca setup, or does it need a fresh start?
**Status:** decision support. No new strategy code was written. Every number below is measured from
`data/history` (Bybit linear perps, BTC/ETH) or from a live Bybit spot pull, with the sealed test
window (`>= 2025-07-01`) deliberately excluded.

---

## 1. Verdict

**Reuse the setup. Do not start from a fresh repo.** Use a **new Orca run** and a **new engine
package** inside the existing workspace.

The directive is a different strategy family, not a different project. It shares the venue
(Bybit), the funding dataset, the cost-accounting problem, the split/sealed-slice discipline and
the same binding constraint the last four phases found: **cost per round trip versus edge per
trade**. Rebuilding that infrastructure from zero would throw away the only credible harness in
the workspace and the audit trail that justifies trusting it.

What must be genuinely new: the async exchange layer, the two-leg ledger, the execution router,
the risk manager, the event-driven simulator, the spot dataset, and the gate criteria.

What must change before any of that is trustworthy: **one real defect** (§4.1) that makes
`--category spot` silently produce perp data.

---

## 2. What transfers

| Asset | Path | Evidence it works | Use in the new engine |
|---|---|---|---|
| Partitioned store, sha256 manifest, gap detection | `src/data/store.py`, `gaps.py`, `integrity.py` | 64 tests; two builds byte-identical (`d7238451…3057`); 1,560-probe sweep, 0 violations | **Direct reuse** for spot + funding partitions |
| Lookahead-safe loader (`as_of` bound on close time) | `src/data/loader.py` | lookahead regression fails when the bound is removed | **Direct reuse** |
| Funding history paging | `src/data/venues.py:393` | 7,123 / 6,513 settlements, 0 gaps | Reuse logic; port to async |
| OHLCV pagination | `src/data/venues.py:302` | 1 request per 90 days after the cursor fix | Reuse logic; port to async |
| Sealed-slice guard | `src/strategy/splits.py` | raises `SealedSliceError` before disk access | **Direct reuse** |
| Cost model (fee / slippage / impact) | `src/strategy/costs.py` | used by every Phase-3/4 result | Extend with spot fee tier |
| Robustness + report machinery | `src/backtest/{metrics,robustness,walkforward,report,trades}.py` | report rendered from JSON; coordinator reproduced it exactly | **Reuse the reporting/robustness half**; engine is single-leg and vectorized, so the simulator is new |
| Gate/ADR/prompt discipline | `docs/prompts/`, `docs/decisions/` | 3 gates resolved with evidence | Reuse the *process*, re-derive the *criteria* (§4.4) |

Rough split: ~2,470 lines of accepted data-layer code and ~2,000 lines of tests transfer;
the ~3,050-line backtest package transfers partially (metrics/report/robustness), and the
~2,100-line strategy package does not (single-leg directional signals).

---

## 3. What is net-new

| Directive module | Status | Why it cannot be reused |
|---|---|---|
| `core/exchange_client.py` (async, WS, reconnect) | **new** | The entire codebase is synchronous `requests`. `grep -r "async def\|await \|asyncio" src tests` returns nothing. |
| `core/ledger.py` (spot inventory + perp margin + funding cash flow) | **new** | Existing funding is a *return adjustment* (`funding_by_bar`), not a cash flow against margin. No spot inventory exists. |
| `strategies/funding_arb.py` (scanner, rotation) | **new** | No scanner, no universe, no rotation. |
| `strategies/basis_arb.py` | **new** | No spot series at all in `data/history` (category is `linear`). |
| `risk/manager.py` | **new** | No liquidation-distance, margin-buffer or basis-stop logic anywhere. |
| `execution/router.py` (post-only + IOC hedge) | **new** | No order placement. `src/execution/` does not exist. |
| `backtest/simulator.py` (event-driven, 2 legs, funding settlements) | **new** | Existing harness is vectorized over one price series. |

---

## 4. Blocking findings

### 4.1 `--category spot` silently wrote perp data — **FIXED 2026-11-10**

Reproduced:

```
python3 -m src.data build --start 2025-01-01 --end 2025-07-01 \
  --symbols BTCUSDT,ETHUSDT --timeframes 1h --category spot --no-funding \
  --data-root /tmp/opencode/spot-val
```

The manifest correctly says `category: spot`, but the resulting partitions are **byte-identical to
the linear-perp partitions** (`DataFrame.equals() == True`, max |perp − spot| close = 0.0 over
4,344 bars). A direct client call for the same window returns different data
(spot 94,393.55 vs linear 94,343.20 at the first bar, ≈5.3 bps apart).

Cause: `src/data/pipeline.py:140` and `:180` call

```python
client.fetch_ohlcv(symbol, timeframe, start_ms, end_ms)
client.fetch_funding(symbol, start_ms, end_ms)
```

without `category=config.category`, even though `config.category` is threaded everywhere else
(including into the manifest and `reproduce()`). The provenance string is also hardcoded to
`"Bybit v5 public REST (linear USDT perpetuals)"`.

This is the same failure class as the Phase-2b pagination defect: data that looks valid,
validates valid, and is silently wrong.

**Fixed 2026-11-10.** `pipeline.py` now forwards `category=` to `fetch_ohlcv` and `fetch_funding`;
a spot build with funding enabled fails closed (`funding is a perpetual-only cash flow`); a
cross-category overwrite of the same store root is refused; provenance records the real category.
Six regression tests in `tests/data/test_pipeline_category.py` fail on the old code. Post-fix, the
same command produces `dataset_sha256=2d68cf37…` versus the linear `cddf42af…`, and the spot
partitions differ from the perp partitions on every bar. `tests/data`: **70 passed**.

### 4.2 The dataset is two symbols of linear perps; the directive wants a universe

`data/history` holds BTCUSDT and ETHUSDT only (`category: linear`, settlement interval 8h).
The directive's scanner ranks a *universe* and rotates toward the highest yield. That needs
(a) spot pairs for the same symbols and (b) a materially wider symbol list
(Bybit lists hundreds of linear perps). The pipeline takes `--symbols`, so this is a
configuration/volume decision, not a rewrite — but it is unbudgeted storage and fetch time.

### 4.3 Cross-exchange basis is out of approved scope

- **Binance** was excluded by the GATE-2 provenance ruling (`gate_d1a3c1ad2475`).
- **Hyperliquid** has no implementation in this workspace.
- **ccxt is not installed** (`ModuleNotFoundError`), and neither is `freqtrade`.

So `basis_arb.py` across venues requires reopening GATE-2 and adding connectors. Phase 1 of this
directive should be **single-venue Bybit spot + perp**, which is self-contained and already
data-reachable.

### 4.4 ADR-001 does not survive contact with this directive

ADR-001 adopted **freqtrade as the single execution spine**. For this project that premise fails:
freqtrade is not installed, and it runs one leg per bot. A delta-neutral book is two legs that
must be margined, hedged and liquidated *together*. The directive's own `ledger.py` and
`risk/manager.py` are precisely the layer freqtrade would not provide.

This needs an **ADR-002 that supersedes ADR-001 for the delta-neutral family** — a human gate,
not a worker decision. Reusing GATE-1 unchanged would make the audit trail false.

### 4.5 GATE-3's criteria do not measure carry

The accepted gate is a conjunction aimed at directional alpha: ≥200 trades, expectancy > 0,
PF ≥ 1.3, payoff ≥ 0.8, maxDD ≤ 20%, Calmar ≥ 0.5, purged WF, ≥95% MC, ≥80% grid survival,
profitable at 2× fees, ≥70% positive months.

Applied to carry, these criteria are actively misleading:

- **≥200 trades** rewards *rotation*, and §5 shows rotation is what destroys the return.
- **PF ≥ 1.3** is not meaningful for a book whose PnL is mostly funding payments plus a small
  basis term.
- **≥95% MC** on a low-variance funding series is easy and proves little about tail risk.

A carry gate needs: net APY after four-leg costs, capital utilisation, worst basis drawdown,
**zero** liquidation-buffer breaches, months net-positive, survival under a funding sign flip,
and an explicit venue/counterparty-risk statement. The `≥65% win rate` target should be
re-expressed as *% of completed round trips net-positive* — which §5 shows is achievable honestly.

### 4.6 The Orca runtime is down right now

`orca-ide orchestration task-list` returns `runtime_unavailable: Could not connect to the running
Orca app`. Run/task/gate entities live in the app and were lost 5× in the previous session.
Durable assets are on disk (`analysis/`, `docs/`, `src/`, `tests/`, `data/`). Practical
consequence: the Orca layout is reusable as a *pattern* (spec → dispatch → acceptance record →
gate), but any new run must be re-created after Orca restarts, and nothing should depend on the
app's memory for correctness.

---

## 5. The economics — this is the decisive finding

### 5.1 Cost of one delta-neutral round trip

Four legs: spot buy, perp short, perp close, spot sell.

| Component | Per leg | ×4 legs |
|---|---|---|
| Fee (spot taker 10 bps assumed; perp taker 5.5 bps) | 10 / 5.5 | 31.0 bps |
| Slippage (research assumption, 2 bps/side) | 2.0 | 8.0 bps |
| Market impact (1 bps/side) | 1.0 | 4.0 bps |
| **Round trip** | | **≈43 bps** |

Spot fee is account-tier dependent and must be verified against the live fee schedule before it
is used in a gate; the sensitivity table below covers 25–80 bps.

### 5.2 The directive's `>25% annualized` entry rule cannot pay that cost

25% annualized = **2.28 bps per 8h settlement**, so break-even is **≈19 settlements ≈ 6.3 days**.

Measured on BTC/ETH, settlement-level, 2020-04 → 2025-06:

| Metric | BTCUSDT | ETHUSDT |
|---|---|---|
| Settlements | 5,751 | 5,141 |
| Mean annualized funding | +14.92% | +16.79% |
| Median annualized funding | +10.95% | +10.95% |
| Settlements with negative funding | 14.3% | 14.4% |
| Settlements above 25% annualized | 11.5% | 13.3% |
| **Median spell above 25%** | **2 settlements (0.7 d)** | **2 settlements (0.7 d)** |
| 90th-percentile spell above 25% | 9 (3.0 d) | 22 (7.5 d) |

Entering on the first settlement of every `>25%` spell and exiting at the end of the spell:

| | Spells | Net-positive | Median net | Total net |
|---|---|---|---|---|
| BTCUSDT | 146 | **16%** | −32.7 bps | **−1,047 bps** |
| ETHUSDT | 96 | 22% | −33.6 bps | +1,175 bps (mean pulled up by a few long spells) |

**Rotation as specified is a cost-churn machine.** The entry rule selects spells whose median
length is one fifth of the break-even holding period. This is the same structural failure as
GATE-3: a real gross edge exists, but the trading frequency spends it on fees.

### 5.3 Holding the same entry signal for a week turns it profitable

Same `>25%` entries, held a fixed number of settlements, net of 43 bps:

| Hold | Days | Mean net | Median net | % net-positive |
|---|---|---|---|---|
| 1 | 0.3 | −38.7 bps | −39.3 | 0% |
| 2 | 0.7 | −34.1 | −35.6 | 0% |
| 3 | 1.0 | −29.7 | −33.1 | 3% |
| 5 | 1.7 | −21.3 | −26.8 | 10% |
| 10 | 3.3 | −1.9 | −11.8 | 33% |
| **21** | **7.0** | **+41.5** | **+15.2** | **72%** |
| 42 | 14.0 | +128.4 | +68.3 | 90% |
| 63 | 21.0 | +201.0 | +111.5 | 92% |

(ETHUSDT is materially the same: +39.7 bps mean, 72% positive at 21 settlements; 98% at 42.)

This is the honest version of the owner's `≥65%` objective: **72% of completed round trips are
net-positive at a 7-day minimum hold**, 90–98% at 14 days. It is a per-trade statistic, not a
per-bar one, and it survives the cost model.

Sensitivity — % of `>25%` entries whose round trip is net-positive:

| Round-trip cost | 1 d | 3 d | 7 d | 14 d |
|---|---|---|---|---|
| 25 bps | 26% | 60% | 93% | 96% |
| 30 bps | 19% | 51% | 86% | 95% |
| **43 bps** | 9% | 30% | **72%** | 93% |
| 60 bps | 4% | 17% | 52% | 88% |
| 80 bps | 2% | 10% | 38% | 75% |

### 5.4 Static carry is the robust core

Enter once, hold the whole window, never rotate:

| | Total funding | Years | Net of one round trip | Positive calendar years |
|---|---|---|---|---|
| BTCUSDT | 7,835 bps | 5.25 | **14.85%/yr of notional** | 6/6 (weakest 2022: +295 bps) |
| ETHUSDT | 7,881 bps | 4.69 | **16.71%/yr of notional** | 6/6 (weakest 2022: +194 bps) |

Per year (bps of notional): BTC 1401 / 3830 / 295 / 888 / 1202 / 219; ETH 1036 / 4298 / 194 / 861 /
1250 / 241. Funding collapses in bear/chop years but never went negative over a full year in this
sample.

On capital, at 1× spot + 1× perp short with 33% margin, capital ≈ 1.33× notional, so
**≈11.2%/yr (BTC) / 12.6%/yr (ETH) on committed capital** before leverage tuning.

### 5.5 "Risk-free" is the wrong label

- Funding is negative 14.3% of settlements; a position pays instead of receiving.
- 2022 earned 7.5% of a normal year's funding — the carry is regime-dependent, not constant.
- Spot-perp basis is a real PnL term, not a rounding error. Measured on the fixed spot dataset
  (2025-01-01..2025-07-01): basis mean −4.3 bps (BTC) / −4.5 bps (ETH), σ 1.9/2.2 bps, tail to
  +34/+39 bps; a **7-day basis move has σ 2.8/3.2 bps and a worst case of −39/−42 bps**, which is
  the same order as a week of funding (~28 bps at 25% annualized). The directive's 3σ rule fires
  0.41%/0.32% of hours (14–18 events in six months) — frequent enough to be testable, rare enough
  to be meaningful.
- Delta-neutral is **not margin-neutral**: a violent basis spike marks the perp leg against you
  even though the book is flat in delta. The 15% liquidation buffer is load-bearing.
- Venue solvency, stablecoin risk and withdrawal risk are not hedgeable inside the engine.

---

## 6. Mapping the requested layout onto this workspace

The directive asks for root-level `core/`, `strategies/`, `risk/`, `execution/`, `backtest/`.
Two collisions make that literal layout a bad idea here:

1. `backtest/` at root would shadow `src/backtest/` — two packages with the same name and no
   `__init__` relationship.
2. `core/` is a generic name that pollutes the import path when running from the repo root and
   collides conceptually with `src/data` and `src/strategy`.

Recommended mapping (one level down, exact file names preserved):

| Directive | Implementation | Note |
|---|---|---|
| `core/exchange_client.py` | `engine/core/exchange_client.py` | async `BaseExchangeClient`; Bybit spot + linear adapters first |
| `core/ledger.py` | `engine/core/ledger.py` | spot inventory + perp margin + funding cash flow |
| `strategies/funding_arb.py` | `engine/strategies/funding_arb.py` | scanner + rotation, **with a minimum-hold rule** (§5.3) |
| `strategies/basis_arb.py` | `engine/strategies/basis_arb.py` | single-venue spot-vs-perp first; cross-venue deferred |
| `risk/manager.py` | `engine/risk/manager.py` | 15% liquidation buffer, 3σ basis pause, leverage caps |
| `execution/router.py` | `engine/execution/router.py` | post-only entry, IOC hedge, reduce-only |
| `backtest/simulator.py` | `engine/backtest/simulator.py` | event-driven, funding settlements, fee tiers |
| `tests/` | `tests/engine/` | keep alongside `tests/data`, `tests/strategy`, `tests/backtest` |

If literal root-level directories are non-negotiable, the existing `src/backtest` must be renamed
first — which breaks the Phase-4 reproduction path and its accepted artifacts. Not worth it for a
naming preference.

---

## 7. Proposed run structure

**New Orca run**, same worktree. The previous run (`run_3b360b8d9c35`, GATE-3
`fail-no-candidate-passes`) stays intact as the record of the directional-alpha conclusion.
Nesting a different strategy family under it would falsify the audit trail.

- **GATE-1′ (human):** ADR-002 — supersede ADR-001 for this family; decide single-venue scope;
  approve the carry gate criteria (§4.5).
- **Phase D1 — data:** fix §4.1; build spot + perp partitions for a symbol universe; produce a
  basis series; regression test that spot ≠ perp checksum; extend `reproduce`.
- **Phase D2 — engine core:** async `BaseExchangeClient`, ledger with funding cash flows,
  event-driven simulator; unit tests for `Funding Payment = Size × Mark × Rate` and the
  `Δspot + Δperp = 0` invariant over a simulated path.
- **Phase D3 — risk + execution:** liquidation distance, 15% buffer, 3σ basis pause, post-only +
  IOC hedging, spot fee tier in the cost model.
- **GATE-3′ (machine):** carry criteria on the hedged book, validation slice only.
- **GATE-4:** paper ≥30 days. **GATE-5:** live, capital-bearing.

Lanes are non-overlapping by directory (`engine/core`, `engine/strategies`, `engine/risk`,
`engine/execution`, `engine/backtest`, `src/data`), so parallel dispatch is safe.

---

## 8. Recommendation

1. **Reuse** the workspace, harness, split guard, cost model, report machinery and process.
2. **New run, new package `engine/`, new ADR.** Do not touch the GATE-3 verdict.
3. ~~Fix the `category` defect before writing any spot strategy, with a failing test first.~~
   **Done 2026-11-10** — fixed with six failing-on-old-code regression tests; `tests/data` 70 passed.
4. **Build the directive's architecture with a minimum-hold rotation rule** (owner decision,
   2026-11-10): enter on yield, hold ≥7 days (14 preferred), rotate only on cost-adjusted decay.
   The as-written 25% rotation rule is a measured −1,047 bps over 146 BTC spells and is not built.
5. **Phase 1 scope = Bybit spot + perp, single venue** (owner decision, 2026-11-10). Cross-exchange
   awaits a new provenance gate.
6. Keep `openrouter` and `omniroute` disabled, per the standing instruction. Commit nothing.

If the owner wants the rotation behaviour exactly as written, that is a legitimate product choice,
but it should be recorded as a deliberate acceptance of a measured negative edge (−1,047 bps over
146 BTC spells), not presented as a yield strategy.
