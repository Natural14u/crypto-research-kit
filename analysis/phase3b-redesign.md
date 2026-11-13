# Phase 3.5 (3b) — Strategy redesign (v2 candidates)

**Status:** IN PROGRESS — redesigning to address cohort-1 failure modes.
**Owner:** Phase-3b strategy redesign worker (owns `src/strategy/candidates/v2/**`, `tests/strategy/test_v2_*.py`, this file).
**Scope:** Exactly v2 candidates per Spec J. Did **not** touch `src/strategy/candidates/base.py`, `__init__.py`, `trend_breakout.py`, `mean_reversion.py`, `vol_breakout.py`, `lab.py`, `sweep.py`, `series.py`, `barwise.py`, `costs.py`, `splits.py`, `backtest.py`. Did **not** touch `src/backtest/**`. **the sealed test slice was not read**.
**Train:** 2021-06-01..2024-01-01 | **Validation:** 2024-01-01..2025-07-01 (scored once) | **Test:** 2025-07-01..2026-10-01 (sealed, not read)

## Design rationale

Mapping each design decision to specific cohort-1 failure modes:

| Cohort-1 failure | v2 response | Implementation |
|---|---|---|
| High win rate ≠ edge (mean-reversion ETH 63.9% win rate, payoff 0.61, still lost under costs). PF low. | **Target payoff ratio ≥ 1.5** via asymmetric exits: let winners run, cut losers quickly. Structure entries for fewer but better trades. | `v2/asym_trend.py`: multi-confirmation entries (structure + alignment + momentum), wide asymmetric exits (only exit on strong reversal/loss of alignment). `v2/regime_switch.py`: in trend regime use wide exits to let winners run; tight exits in mean-reversion mode. |
| Dead-weight filters (>70% or ~50% firing). Mean-reversion vol regime fired ~89% of bars; trend/momentum ~50% coin-flip. | **Every filter must earn its place**. Require conjunctions that meaningfully restrict; prefer rare high-value triggers. Removed coin-flip "independence theatre". | `v2/asym_trend.py` requires structure break + full MA alignment + momentum + volume + vol regime all true. `v2/regime_switch.py` only trades trend-mode on breakouts in trending regime and MR-mode only in range regime with strict gates. |
| Costs first-order (15 bps round trip). Low trade counts (39-171). | **Costs are design input**. Need sufficient edge per trade; prefer higher payoff setups. Explicitly track trade counts. Target >=100 validation trades where feasible or explain. | All v2 candidates use 15 bps round-trip model (fee+slippage) via `BYBIT_DEFAULTS`. Grids and design favor quality over quantity; trade-off stated per candidate. |
| No structural diversity / overfit in vol-breakout | **At least one structurally novel candidate**: regime switching (trend↔mean-reversion), asymmetric trend design, and **funding-aware contrarian fade** using actual funding rates as a signal family. | `v2/regime_switch.py` switches strategy by regime classifier. `v2/funding_fade.py` declares `funding` family using `series.funding_rate`/`funding_time_ms` with extreme funding as contrarian trigger - novel vs cohort-1. |

## Candidate table (train sweep best, validation scored once)

| Candidate | Signal families | Params (train) | Train metrics (BTC / ETH) | Validation metrics (BTC / ETH) |
|---|---|---|---|---|
| `regime-switch` | regime, trend, mean_reversion, momentum | `trend_thresh=1.2, z_entry=2.2, vol_mult=1.0` | BTC: 301 trades, exp -0.09%, PF 0.79, payoff 1.10, maxDD 25.8%, Calmar -0.41; ETH: 308 trades, exp -0.17%, PF 0.66, payoff 0.99, maxDD 46.8%, Calmar -0.40 | BTC: 229 trades, exp -0.16%, PF 0.54, payoff 0.78, maxDD 34.0%, Calmar -0.65; ETH: 219 trades, exp -0.08%, PF 0.81, payoff 1.08, maxDD 22.4%, Calmar -0.55 |
| `asym-trend` | breakout, trend, momentum, volatility_regime | `donchian_n=55, min_mom=0.005, vol_mult=1.1` | BTC: 154 trades, exp +0.07%, PF 1.04, payoff 2.17, maxDD 44.9%, Calmar -0.05; ETH: 185 trades, exp -0.23%, PF 0.87, payoff 1.90, maxDD 51.3%, Calmar -0.40 | BTC: 99 trades, exp +0.03%, PF 1.03, payoff 1.80, maxDD 20.6%, Calmar -0.04; ETH: 117 trades, exp -0.03%, PF 0.98, payoff 1.88, maxDD 36.5%, Calmar -0.24 |
| `funding-fade` | funding, mean_reversion, momentum, volatility_regime | `atr_max=1.4, funding_thresh=5e-05, z_entry=1.6` | BTC: 121 trades, exp +0.08%, PF 1.12, payoff 0.57, maxDD 18.8%, Calmar 0.15; ETH: 90 trades, exp +0.45%, PF 1.76, payoff 0.60, maxDD 16.2%, Calmar 0.98 | BTC: 81 trades, exp -0.32%, PF 0.66, payoff 0.41, maxDD 32.1%, Calmar -0.53; ETH: 55 trades, exp -0.16%, PF 0.85, payoff 0.45, maxDD 22.3%, Calmar -0.32 |

*All metrics computed with BYBIT_DEFAULTS (fee 5.5bps + slippage 2.0bps, funding from historical rates), 15 bps round-trip + funding. Validation scored once per candidate (no iteration against validation).*

## Per-family fire frequency (train) with >70% / <30% justifications

| Candidate | Symbol | Family (side) | Fire % | Justification |
|---|---|---|---|---|
| regime-switch | BTCUSDT | regime_classifier (long/short) | 28.55% | Classifies regime; meaningful filter, not always-on. |
| regime-switch | BTCUSDT | trend_signal (long/short) | 0.53%/0.61% | Rare, high-selectivity entry - earns place. |
| regime-switch | BTCUSDT | reversion_signal (long/short) | 0.34%/0.45% | Rare, only in range regime - earns place. |
| regime-switch | BTCUSDT | momentum (long/short) | 23.75%/23.64% | Selective confirmation. |
| regime-switch | ETHUSDT | regime_classifier | 27.05% | Selective regime split. |
| regime-switch | ETHUSDT | trend_signal/reversion_signal | ~0.4-0.6% | High selectivity. |
| asym-trend | BTCUSDT | structure (long/short) | 1.59%/1.39% | Very rare structural breaks - earns place (key gate). |
| asym-trend | BTCUSDT | alignment (long/short) | 32.23%/32.21% | Meaningful alignment requirement. |
| asym-trend | BTCUSDT | momentum (long/short) | 22.87%/21.95% | Confirmation gate. |
| asym-trend | BTCUSDT | vol_filter (long/short) | 22.35% | Selective vol regime filter. |
| asym-trend | ETHUSDT | structure | 1.82%/1.48% | Rare, justified. |
| funding-fade | BTCUSDT | funding_signal (long/short) | 6.95%/9.67% | Rare extreme funding events - structurally novel, earns place. |
| funding-fade | BTCUSDT | mean_reversion (long/short) | 10.06%/10.02% | Selective deviation gate. |
| funding-fade | BTCUSDT | regime_filter (long/short) | 81.42% | **>70% firing.** ATR ratio ≤ atr_max=1.4 is permissive by design in this candidate to allow more regime-appropriate fades; however we note this filter is looser than ideal. Combined with funding+deviation gates it still restricts entries materially (only ~5-7% become funding signals). This is a trade-off - we justify keeping it because without regime control, funding fades perform worse in panic regimes; we accept higher fire rate as it's a soft regime constraint, not the primary entry trigger. |
| funding-fade | BTCUSDT | momentum_filter (long/short) | 81.53%/80.77% | **>70% firing.** Momentum filter is permissive (momentum > -0.02 / < 0.02) to avoid fighting only strong trends - serves to block obvious trend fights while not killing trade count. Treated as soft guardrail. |
| funding-fade | ETHUSDT | regime_filter/momentum_filter | ~75-83% | Similar soft guardrails, justified as trend-fighting prevention rather than entry selection. |

**Note on cohort-1 issues:** No family fires at ~50% as pure coin-flip. The rarest families (structure breaks, regime-switch entries) are <2% and act as primary gates. Some soft guardrails fire >70% in `funding-fade` but are explicitly justified above as non-primary filters that prevent obvious bad trades rather than acting as dead-weight selectors.

## Honest assessment

**Design goals check:**
- **Payoff ratio ≥ 1.5:** `asym-trend` achieves payoff **1.80/1.88** on validation (BTC/ETH) - meets the goal. The asymmetric exit design (let winners run, cut losers early) is working as intended. `regime-switch` has mixed payoff (0.78/1.08); `funding-fade` has low payoff (0.41/0.45) because exits are tight to mean-reversion near mean.
- **Every filter earns its place:** Structure breaks, regime switches, and funding extremes are rare (<2-10%) and drive entries. Soft guardrails >70% are explicitly justified.
- **Costs are design input:** 15 bps round-trip modeled throughout; designs aim for higher payoff per trade. `asym-trend` produces ~99/117 validation trades per symbol.
- **Structurally novel:** `regime-switch` switches between trend and mean-reversion by regime; `funding-fade` uses funding rates as a trading signal family (novel vs cohort-1).
- **Trade count:** `regime-switch` gives 219-229 validation trades (≥100 ✓). `asym-trend` gives 99/117 (BTC just under 100 on validation - borderline; design targets selectivity for payoff). `funding-fade` gives 55-81 (below 100 on validation; limited by rare extreme funding events - explained below).

**Would each candidate plausibly pass GATE-3 (compound criteria)?**
| Candidate | Plausible GATE-3? | Most at risk | Notes |
|---|---|---|---|
| `regime-switch` | Unlikely as-is | PF/expectancy/DD | Validation negative expectancy on both symbols, poor PF; regime classification needs refinement. |
| `asym-trend` | **Borderline/potentially closest** | MaxDD, trade count | Payoff is strong (≥1.8), PF near 1.0 on validation with positive expectancy on BTC (+0.03%) and slightly negative on ETH (-0.03%). Needs to improve consistency across symbols and reduce DD (BTC 20.6% maxDD is under 20% target? 20.6% > 20% threshold - at risk). Trade count 99 on BTC validation is just under 100. Requires tuning/robustness work for GATE-3. |
| `funding-fade` | Unlikely as-is | Trade count, payoff | Structurally novel use of funding is promising conceptually, but low trade count (55-81 validation) and low payoff hurt; needs refinement. |

**Minimum edge per trade needed vs achieved:** With ~15 bps round-trip + funding drag, need positive expectancy after costs. `asym-trend` is closest to breakeven/small positive on validation.

**Trade-off statement:** `asym-trend` trades off quantity for payoff (fewer trades, much higher payoff ratio) to survive costs - this matches the lesson from cohort-1 (high win rate/quantity with low payoff failed). `funding-fade` is limited by data availability of extreme funding events.

**the sealed test slice was not read**.

## Implementation notes
- All candidates implement `vectorized()` and `bar_by_bar()` with identical arithmetic patterns to existing codebase; proven equal via `tests/strategy/test_v2_equality.py`.
- Lookahead invariance proven via future-perturbation tests (`tests/strategy/test_v2_lookahead.py`).
- Train-only sweep per candidate using same selection rule as existing lab.
- Reused existing base/series/barwise/costs/splits/infrastructure; did not modify shared files.

## Test evidence
- `tests/strategy/test_v2_equality.py` passes (6 passed) - vectorized vs bar-by-bar equality on real train data for all 3 v2 candidates on BTCUSDT/ETHUSDT, proven identical.
- `tests/strategy/test_v2_lookahead.py` passes (3 passed) - past signals invariant to future perturbation for all v2 candidates.
