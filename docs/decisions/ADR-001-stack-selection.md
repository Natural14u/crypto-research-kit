# ADR-001 — Trading stack selection

**Status:** **ACCEPTED** — GATE-1 approved by project owner (2026-10-22, gate `gate_3ab098a074dc`)
**Closed:** 2026-11-13 by [ADR-003](ADR-003-close-trading-rnd.md) — trading R&D stopped; this ADR
is retained as the design record for the stack, not as authority to build it.
**Date:** 2026-10-22
**Deciders:** project owner (human), coordinator

**Owner's rulings accompanying approval:**
1. The compound gate stands. The ≥65% win-rate target is **not** a standalone constraint; it is
   folded into the compound gate (expectancy > 0 after fees+slippage+funding, PF ≥ 1.3,
   payoff ≥ 0.8, max DD ≤ 20%, Calmar ≥ 0.5, purged WF, ≥95% MC, ≥80% param grid, profitable
   at 2× fees, ≥70% positive months).
2. `openrouter` and `omniroute` are **disabled until funded** — removed from configs, auth
   stores, and container autostart. Do not route work to them.
**Supersedes:** none
**Inputs:** `analysis/phase0-A-live-bot-frameworks.md`, `analysis/phase0-B-backtest-research-engines.md`,
`analysis/phase0-C-ai-rl-decision-layers.md`, `analysis/phase0-D-exchange-connectivity.md`,
`analysis/phase0-matrix.md`

---

## 1. Context

We need one system that researches strategies, validates them against a strict robustness
gate, paper-trades them, and then trades live with small real capital on crypto perpetual
futures. The acceptance gate is compound and unforgiving: ≥200 OOS trades, ≥2 regimes,
expectancy > 0 **after fees + slippage + funding**, profit factor ≥ 1.3, payoff ≥ 0.8,
max DD ≤ 20%, Calmar ≥ 0.5, purged walk-forward with embargo, ≥95% MC resamples
profitable, ≥80% of a ±20% parameter grid profitable, profitable at 2× fees, ≥70%
positive monthly slices.

Two properties dominate every other consideration:

1. **Funding must be charged during research.** For a perpetual, funding is the dominant
   holding cost. A backtester that cannot charge funding produces numbers that are not
   admissible against the gate.
2. **The code that passes the gate must be the code that trades live.** Research/live
   divergence is the failure mode the gate exists to catch; if research and live use
   different engines, the gate validates something other than what trades.

The constraint that decides between the plausible architectures is operational: **one
developer**. Every additional engine is a second implementation of fills, fees, funding and
position sizing that must be kept in sync.

## 2. Decision

**Adopt `freqtrade` as the single execution spine for research, paper, and live.**

One engine, one strategy class, one cost model, from backtest to production. `ccxt` is the
connectivity layer underneath it (already a freqtrade dependency). The purged walk-forward
harness is the one substantial piece we build ourselves, because no candidate ships it.

### 2.1 The finding that decides it

Audit **B** recommended `Lean` as the research engine *because* it was judged to be the only
candidate that charges perpetual funding in the backtest, and therefore the only engine whose
expectancy numbers are admissible. Audit **B was correct within its scope — but its scope was
`vectorbt / backtrader / Lean / TradeMaster`. It never evaluated `freqtrade`, which audit A
owned.**

Direct inspection of the freqtrade tree shows the premise does not hold:

| Claim | Evidence |
|---|---|
| The backtester charges funding on open futures trades | `candidates/freqtrade/freqtrade/optimize/backtesting.py:1007` `_run_funding_fees()` → `trade.set_funding_fees(...)`, called on every funding interval at `:983` and forced at close `:811` |
| Funding uses **historical** rates, not a constant | `candidates/freqtrade/freqtrade/optimize/backtesting.py:417-456` loads `funding_fee_timeframe` history via `history.load_data(...)`, then `combine_funding_and_mark(...)` |
| It only applies to futures (so it is a real perp cost model) | `candidates/freqtrade/freqtrade/optimize/backtesting.py:1011` `if self.trading_mode == TradingMode.FUTURES` |
| Slippage + fees are modelled | `candidates/freqtrade/freqtrade/exchange/exchange.py` fee/slippage handling; per-venue funding cutoffs e.g. `candidates/freqtrade/freqtrade/exchange/binance.py:271` |
| **It ships a lookahead analyzer** | `candidates/freqtrade/freqtrade/optimize/analysis/lookahead.py:33` `class LookaheadAnalysis(BaseAnalysis)`; CLI `lookahead-analysis` registered at `candidates/freqtrade/freqtrade/commands/arguments.py:703-710` |
| **It ships a recursive/indicator bias analyzer** | `candidates/freqtrade/freqtrade/optimize/analysis/recursive.py`; CLI `recursive-analysis` registered at `candidates/freqtrade/freqtrade/commands/arguments.py:712-716` (`help="Check for potential recursive formula issue."`) |
| It exposes exactly our gate metrics | `candidates/freqtrade/freqtrade/data/metrics.py`: `calculate_calmar`, `calculate_expectancy`, `calculate_sortino`, `calculate_sqn`, `calculate_sharpe`, `calculate_max_drawdown`; summary keys `profit_factor`, `expectancy`, `expectancy_ratio`, `max_drawdown_account`, `calmar`, `sortino`, `sharpe`, `winrate`, `trades` |
| Parameter search is built in | `candidates/freqtrade/freqtrade/optimize/hyperopt_loss/` — `hyperopt_loss_calmar.py`, `hyperopt_loss_sortino.py`, `hyperopt_loss_multi_metric.py`, `hyperopt_loss_profit_drawdown.py` |
| Paper mode is a genuine local simulator, not a testnet | `candidates/freqtrade/freqtrade/exchange/exchange.py:270-271` dry-run; `:1227` `create_dry_run_order` |

This removes the reason to introduce a second research engine. A single spine gives us:

- funding charged in research **and** live by the same code path;
- lookahead and recursive-bias analysis as built-in pre-gates;
- every gate metric already computed;
- one `IStrategy` class used identically in backtest, dry-run, and live — research/live
  consistency **by construction**, not by discipline.

### 2.2 Component decisions

| Component | Verdict | Role | Rationale |
|---|---|---|---|
| **freqtrade** | **ADOPT — spine** | Backtest + hyperopt + dry-run paper + live execution | Only candidate that is simultaneously a research engine, a paper simulator and a live shell, with funding in the backtest and a built-in lookahead analyzer. Python-only. See §2.1. |
| **ccxt** | **ADOPT — transitive, pinned** | Exchange connectivity under freqtrade | MIT; ships all 7 target venues with typed errors and per-venue `has` maps. freqtrade declares `ccxt>=4.5.76` (`candidates/freqtrade/pyproject.toml:32`) — **we pin an exact version** and gate venue capabilities on the runtime `has` map, never on docs (`candidates/ccxt/package.json:3` = `4.5.89` baseline). |
| **purged walk-forward + embargo harness** | **BUILD** | Drives freqtrade backtests across folds; emits gate report | No candidate ships it (`grep` for walk-forward/purged/embargo/CPCV across freqtrade returns nothing). This is the main engineering cost. |
| **vectorbt** | **DEFER — optional hypothesis screener** | Never the acceptance engine | Fast, but no funding, Commons Clause, purged splitters paywalled. Allowed later *only* as a throw-away pre-screen whose survivors are re-run in freqtrade. Not in the critical path. |
| **Lean** | **DEFER — conditional fallback validator** | Cross-check only if freqtrade's funding model is contested | Apache-2.0 and funding-faithful, but .NET + pythonnet + ~200× slower sweeps + no purged WF. Adopt only if the funding cross-check (§3.1) fails. |
| **FinRL** | **DEFER — behind a proven deterministic baseline** | Possible RL layer in Phase 3+ | Framework only; every policy retrained; shipped evidence unsound. A deterministic baseline must pass the gate first. |
| **backtrader** | **REJECT** | — | GPLv3, unmaintained since 2023, no funding/WF/CPCV, live lookahead escape hatches (`cheat_on_open`, `broker_coo`). |
| **TradeMaster** | **REJECT** | — | RL research platform; no broker/fill model, no slippage, no funding; **confirmed same-bar-close + future-price lookahead leak**; license metadata contradicts its LICENSE file. |
| **TradingAgents** | **REJECT as decision layer** | Optional narrative report renderer, downstream only | Non-reproducible prose rating from 12–72 vendor LLM calls per decision; sentiment inputs are not point-in-time. |
| **StockSharp** | **REJECT** | — | Connector surface lives in a separate un-vendored repo; license forbids the modification a vendored execution layer needs; .NET 10 platform dependency. |
| **hummingbot / jesse** | **REJECT (supporting-only)** | — | Neither beats freqtrade on the axis that matters (futures + funding + local dry-run + strategy extensibility). |

## 3. What we must build ourselves

This is the real cost estimate. No repo provides these:

1. **Purged walk-forward with embargo** — an engine-agnostic splitter that slices the time
   axis into folds, purges a gap ≥ the maximum label horizon at each boundary, applies an
   embargo after each test window, drives freqtrade backtests per fold, and re-emits the
   full gate report per fold and in aggregate.
2. **The gate evaluator** — a single function that takes the per-fold metrics and returns
   PASS/FAIL per criterion with the failing value quoted. No human eyeballing.
3. **A funding cross-check test** — hand-compute the funding charge for a synthetic
   position held across N funding intervals and assert freqtrade's backtest PnL matches to
   within a tolerance. This is what licenses us to trust the funding model and is the
   precondition for not needing Lean.
4. **A capability gate** — at startup, assert each venue's required `has` flags are true;
   refuse to trade a venue that lacks `fetchFundingRate` (e.g. `dydx`, `coinbase` per audit
   D) unless funding is sourced from elsewhere.
5. **The strategy contract** — one `IStrategy` subclass per strategy, with the signal
   function unit-testable in isolation, so the same object runs in backtest, dry-run, live.

## 4. Research → live consistency mechanism

The gate is only meaningful if it validates the production artefact. Our mechanism:

- **One strategy class, three run modes.** The identical `IStrategy` subclass is imported by
  `freqtrade backtesting`, `freqtrade dry-run`, and `freqtrade trade`. No re-implementation,
  no signal translation layer.
- **One config, three profiles.** Backtest/paper/live differ only in a config overlay
  (`dry_run`, `stake_amount`, exchange keys) — never in strategy logic or cost parameters.
- **Cost parameters are declared once** (fees, slippage, funding source) and asserted equal
  across modes by a test.
- **The gate report is generated from the paper run as well as the backtest**, and GATE-4
  requires paper metrics to fall inside the backtest's Monte-Carlo envelope. Divergence is a
  hard stop, not a warning.

## 5. Licensing posture

| Component | License | Personal/internal use | Redistribution |
|---|---|---|---|
| freqtrade | GPLv3 (`candidates/freqtrade/LICENSE:1-2`) | Fine | Copyleft applies — source disclosure if distributed |
| ccxt | MIT (`candidates/ccxt/LICENSE.txt:1-3`) | Fine | Fine |
| vectorbt | Apache-2.0 + Commons Clause (`candidates/vectorbt/LICENSE.md:5,11`) | Fine | Commons Clause forbids "Sell" |
| Lean | Apache-2.0 | Fine | Fine |

**Decision:** the system is personal/internal and not redistributed. GPLv3 imposes no
practical constraint on running freqtrade locally or on our own strategy code that we do not
distribute. If commercialization becomes a goal, the licensing-clean subset is **ccxt (MIT) +
Lean (Apache-2.0) + our own code**, with freqtrade replaced by our own execution shell — a
migration we explicitly accept as a future cost, not a current one. This is recorded so the
choice is deliberate.

## 6. Risks and mitigations

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| 1 | **Purged WF harness is the critical-path cost** — it is bespoke and everything gates on it | High | High | Build it first in Phase 3, before any strategy work; unit-test the splitter on synthetic data with known leakage; make it engine-agnostic so it survives an engine swap. |
| 2 | **freqtrade's funding model is subtly wrong** (wrong interval, wrong sign, wrong notional) | Medium | High | The §3.1 cross-check test is a merge blocker for Phase 3. If it fails, Lean becomes the validation engine (conditional fallback) — the decision is reversible at low cost because the harness is engine-agnostic. |
| 3 | **Venue data reachability** — Binance spot klines returned **HTTP 403** from this host while `/api/v3/time` returned 200 (observed during lane E, before its evidence was lost) | High | High | Phase 2 must treat reachability as a first-class gate: probe every venue/endpoint at pipeline start, record URL+status+UTC, and fall back to alternate hosts (`fapi.binance.com` futures) or another venue. Never assume a documented endpoint is reachable. |
| 4 | GPLv3 blocks a future commercial path | Low (now) | Medium | Recorded in §5; the licensing-clean migration path is known. |
| 5 | Single-developer maintenance load | Medium | Medium | The single-spine decision is itself the mitigation: one engine, not three. Defer Lean and vectorbt until a concrete need is proven. |

## 7. Phase plan under this decision

| Phase | Deliverable | Depends on |
|---|---|---|
| 1 | This ADR approved; repo pinned; capability gate; strategy contract skeleton | GATE-1 |
| 2 | Data pipeline: per-venue reachability probe, OHLCV + funding ingestion, storage schema, point-in-time guarantees, `## Recorded calls` provenance | Phase 1 |
| 3 | Strategy lab: purged WF harness, gate evaluator, funding cross-check, deterministic baseline strategies, hyperopt sweeps | Phase 2 |
| 4 | Backtest + robustness: full gate run, Monte Carlo, parameter stability, fee stress, 2-regime validation | Phase 3 |
| 5 | Paper: freqtrade dry-run against live data; paper-vs-backtest envelope check | Phase 4 + GATE-4 |
| 6 | Live: small capital, hard position/daily-loss/DD limits, kill switch owner named | GATE-5 |

## 8. Open items

- **Lane E (venue data availability) failed twice.** Evidence was lost with the worker. The
  only durable observation is the Binance 403 above. Venue-level empirical verification
  (max bars, funding history depth, OI, testnet URLs, key scopes) is **not** done and is an
  input to Phase 2, not to this ADR. Recorded as a Phase-2 task.
- **RL is deferred, not decided.** The deterministic baseline in Phase 3 must pass the gate
  before FinRL is considered. If the baseline passes and an RL policy cannot beat it under
  the same purged/embargoed WF with ≥10 seeds, RL is rejected on evidence.
- **Oracle consultation unavailable** (agent model chain misconfigured + OpenRouter out of
  credit). This ADR is a coordinator synthesis; it has not had an independent adversarial
  review. GATE-1 is the human review point.

## 9. Alternatives considered

**A. freqtrade + Lean + vectorbt + ccxt (audit A + B as written).** Rejected: three engines,
two cost models, .NET dependency, and the research/live consistency guarantee is lost —
the exact failure the gate exists to catch. The reason for Lean (funding in research)
does not survive §2.1.

**B. Lean + ccxt, custom live shell.** Rejected: no purged WF either way, ~200× slower
sweeps, .NET operational burden, and we would write the live shell ourselves — strictly more
work than adopting freqtrade for the same funding fidelity.

**C. freqtrade only, no purged WF (use hyperopt + a single holdout).** Rejected: the gate
requires purged walk-forward with embargo; a single holdout is the exact overfitting pattern
audit C identified in FinRL's shipped evidence.

**D. vectorbt for everything.** Rejected: no funding → expectancy inadmissible; Commons
Clause; purged splitters paywalled.
