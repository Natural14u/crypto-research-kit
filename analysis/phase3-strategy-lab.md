# Phase 3 — Strategy lab

**Status:** COMPLETE — lab built, equality and lookahead tests green, one train-only sweep per
candidate, validation scored once, sealed test slice never read.
**Owner:** Phase-3 strategy-lab worker (owns `src/strategy/**`, `tests/strategy/**`, this file,
`analysis/phase3-splits.json`).
**Source of truth:** [`docs/prompts/phase3-strategy-lab.md`](../docs/prompts/phase3-strategy-lab.md),
[`analysis/specs/phase3-H-strategy-lab.md`](specs/phase3-H-strategy-lab.md).
**Data:** `data/history` (Bybit v5 linear USDT perpetuals, 1h) read only through `src.data.load`.
**Test slice:** **not read.** See `## Train/validation/test split`.

## Summary

| Candidate | Signal families | Params (train slice) | Train metrics (BTC / ETH) | Validation metrics (BTC / ETH) |
|---|---|---|---|---|
| `trend-breakout` | trend, breakout, momentum, volatility_regime, volume | `donchian_n=80, vol_mult=1.1` | 142/147 trades; exp −0.00% / −0.49%; PF 1.00 / 0.74; Calmar −0.15 / −0.41 | 95/98 trades; exp −0.07% / −0.45%; PF 0.94 / 0.74; Calmar −0.20 / −0.60 |
| `mean-reversion` | mean_reversion, momentum, volatility_regime, volume | `z_entry=1.5, rsi_buy=25` | 273/284 trades; exp −0.10% / −0.05%; PF 0.89 / 0.96; Calmar −0.29 / −0.21 | 171/166 trades; exp −0.32% / +0.07%; PF 0.66 / 1.07; Calmar −0.69 / **+0.17** |
| `vol-breakout` | volatility_regime, breakout, trend, momentum, volume | `keltner_k=2.5, atr_expansion=1.1` | 81/92 trades; exp +0.54% / +0.40%; PF 1.69 / 1.49; Calmar **1.01** / **0.66** | 39/42 trades; exp −0.09% / −0.16%; PF 0.91 / 0.87; Calmar −0.16 / −0.22 |

Headline: **all three candidates look acceptable-to-good on train (after costs) and none is
profitable out-of-sample except `mean-reversion` on ETHUSDT**, and that one is small
(+6.22% total over 1.5 years, expectancy +0.07%, PF 1.07, Calmar 0.17) and turns negative under
2× fees/slippage (total −17.2%). `vol-breakout` has the best train result and is the clearest
train-only overfit: its edge does not survive validation. Buy-and-hold is the benchmark nobody
beat: validation BTCUSDT +151.85%, ETHUSDT +8.11%.

## Train/validation/test split

Fixed **before** any strategy code, in [`src/strategy/splits.py`](../src/strategy/splits.py) and
mirrored machine-readably in [`analysis/phase3-splits.json`](phase3-splits.json)
(`test_splits.py::test_split_json_matches_code` asserts they agree):

| Slice | Start (inclusive, UTC) | End (exclusive, UTC) | Bars per symbol | Sealed |
|---|---|---|---|---|
| train | 2021-06-01T00:00:00Z | 2024-01-01T00:00:00Z | 22,656 | no |
| validation | 2024-01-01T00:00:00Z | 2025-07-01T00:00:00Z | 13,128 | no |
| test | 2025-07-01T00:00:00Z | 2026-10-01T00:00:00Z | — | **yes** |

The end boundary is exclusive, so train contains through 2023-12-31 23:00 and validation starts
2024-01-01 00:00. `Slice.overlaps` refuses any window intersecting the test range
(`splits.py::assert_not_sealed`), and `load_slice("test")` raises `SealedSliceError` **before**
touching disk (`test_splits.py::test_load_slice_test_raises_before_touching_disk`). One bar of
overlap, and validation extended into the test window, are both tested to raise. ETHUSDT's missing
pre-2021-03-15 history lies entirely before the train start; no slice contains a gap and nothing is
forward-filled (`BarSeries.from_market_data` rejects non-contiguous grids).

**Which data was used:** train for every parameter decision; validation once per candidate for the
numbers above. The test slice was not loaded, printed, scored, or plotted. `python3 -m
src.strategy.lab` prints `sealed test slice was not requested or read` as evidence.

## Cost model

[`src/strategy/costs.py`](../src/strategy/costs.py), all parameterized so Phase 4 can stress them:

- taker fee **5.5 bps per side** (Bybit v5 linear USDT perp, non-VIP — ADR-001 venue), charged on
  entry and exit;
- slippage **2.0 bps per side** — an explicit *research assumption*, not a Bybit-published number;
- funding charged from **actual historical rates** at each 8h settlement, not a constant
  (`backtest.py::funding_by_bar`), paid by longs / received by shorts;
- maker fee 2.0 bps recorded (`BYBIT_MAKER_FEE_BPS`) for Phase 4's maker-fill alternative, unused
  here;
- `CostModel.scaled(2.0)` doubles fees+slippage for stress, covered by
  `test_costs.py::test_scaled_doubles_costs_for_fee_stress`.

Round-trip cost is therefore **15 bps** plus funding. Per-trade returns charge both one-way costs;
equity is marked bar-by-bar with the same costs, so fees drag equity continuously while a position
is held rather than only at the boundaries.

## Equality: vectorized vs bar-by-bar

Every candidate implements `vectorized()` (array research path) and `bar_by_bar()` (stateful path
using only `RollingSum/Std/Max/Min`, `PrevValue`, `PositionState`). They **must** emit identical
targets and identical per-family booleans.

- Central helpers: [`src/strategy/series.py`](../src/strategy/series.py) (`hold_mask`,
  `target_from_holds`, `execute_positions`) and [`src/strategy/barwise.py`](../src/strategy/barwise.py)
  (`Rolling*`, `PrevValue`, `PositionState`, `finalize`).
- Test: `tests/strategy/test_equality.py`, parametrized over 3 candidates × 2 symbols on the full
  22,656-bar train slice (not a toy fixture).
- Result on real train data (target mismatches / family mismatches / nonzero target bars):
  `trend-breakout` BTC 0/0/4,002, ETH 0/0/4,207; `mean-reversion` BTC 0/0/5,343, ETH 0/0/5,850;
  `vol-breakout` BTC 0/0/1,528, ETH 0/0/1,685. **135,936 bars compared (22,615 with a live
  position) with zero target or family disagreement.**
- The checker is not assumed correct: `test_equality_test_fails_when_implementations_disagree`
  runs it against a bar-by-bar variant with a one-bar-off indicator window and must raise
  `EQUALITY FAILURE`; `test_equality_test_fails_on_a_single_flipped_signal` flips one bar in an
  otherwise-correct bundle and must also raise. So the green suite is evidence, not decoration.

## Lookahead: proof by future perturbation

`tests/strategy/test_lookahead.py::test_past_signals_are_invariant_to_future_perturbation`
rebuilds the series with every bar after cutoff 6000 (well past the longest 240-bar window)
perturbed — prices scaled by an oscillating ramp, high/low scaled asymmetrically, volume tripled —
then recomputes signals. The target and every family on bars `0..cutoff` must be bit-identical to
the unperturbed run. Only `close[cutoff+1]` is allowed to differ from the shock, because the bar
after cutoff is legitimately future data for bar `cutoff`; the helper's `first_future_scale`
argument exists to make the deliberately broken implementation provably change.

Enforced by construction: indicators use trailing windows only, Donchian/Keltner bands are
`shift(..., 1)`, and `execute_positions` moves every decision one bar forward, so a signal formed
at bar `i` is acted on at `i+1`. A non-vacuity assertion requires the perturbation to change at
least one post-cutoff signal, and the test asserts the past contains nonzero signals.

The checker is demonstrated to fail on a leaking implementation: `LookaheadPeek` sets
`target[:-1] = sign(close[1:] - close[:-1])` (tomorrow's return today). With a cutoff chosen where
the next bar rises and that bar forcibly halved, the leaking past signal flips and the helper
raises `LOOKAHEAD`.

## Candidate 1 — Trend / Donchian breakout

[`src/strategy/candidates/trend_breakout.py`](../src/strategy/candidates/trend_breakout.py)

- **Entry (long):** close > prior 80-bar Donchian high **and** SMA(50) > SMA(200) **and** ROC(24) > 0
  **and** regime healthy **and** volume > `vol_mult` × 24-bar mean.
  Code: `TrendBreakout.vectorized` lines 112–133 (`entry_long`), mirrored by `bar_by_bar`.
- **Entry (short):** symmetric with close < prior 80-bar low, SMA fast < slow, ROC < 0.
- **Exit:** long exits when trend or momentum flips (SMA fast < slow **or** ROC(24) < 0); short
  exits on the mirror. No fixed take-profit/stop; the regime and volume gates are entry-only, so a
  position can live through a volatility spike until trend/momentum breaks.
  Code: `exit_long` / `exit_short`, lines 135–136; hold state via `hold_mask`.
- **Position sizing:** full directional notional, ±1 unit of equity, no pyramiding, no leverage
  scaling. Code: `target_from_holds` in `series.py` lines 149–157; equity uses position × bar
  return in `backtest.py::_equity_curve`.
- **Regime filter:** ATR(14)/mean(ATR(14), 240) ∈ [0.8, 1.6] — blocks dead and panic regimes.
  Code: line 129 (`regime_ok`), `atr_ratio` in `indicators.py`.

Signal families: trend (SMAs), breakout (Donchian), momentum (ROC), volatility_regime (ATR ratio),
volume (volume ratio) — five independent constructions.

## Candidate 2 — Mean reversion / z-score

[`src/strategy/candidates/mean_reversion.py`](../src/strategy/candidates/mean_reversion.py)

- **Entry (long):** z-score(48) ≤ −1.5 **and** RSI(14) ≤ 25 **and** ATR ratio ≤ 1.5 **and**
  volume ≥ 1.5 × 24-bar mean (capitulation). Code: `MeanReversion.vectorized` lines 91–106.
- **Entry (short):** z-score ≥ +1.5, RSI ≥ 75, same regime/volume gates.
- **Exit:** z-score returns to within ±0.5 of the mean, **or** the regime turns into panic
  (ATR ratio > 1.5). Code: lines 107–108.
- **Position sizing:** full ±1 directional notional, no averaging down, no partial exits.
- **Regime filter:** ATR ratio ≤ 1.5 — reversion is only allowed in non-panic volatility.
  Code: line 102.

Signal families: mean_reversion (z-score), momentum (RSI — used as an overbought/oversold
oscillator, not trend), volatility_regime, volume.

## Candidate 3 — Volatility breakout / Keltner squeeze release

[`src/strategy/candidates/vol_breakout.py`](../src/strategy/candidates/vol_breakout.py)

- **Entry (long):** close > prior-bar Keltner upper band (20-bar mean + 2.5 × ATR(20)) **and**
  ATR ratio ≥ 1.1 **and** a Bollinger-width squeeze preceded it (width ratio ≤ 0.85) **and**
  close > SMA(100) **and** ROC(12) > 0 **and** volume > 1.2 × 24-bar mean.
  Code: `VolatilityBreakout.vectorized` lines 112–140.
- **Entry (short):** mirror with the lower Keltner band and bearish trend/momentum.
- **Exit:** 12-bar momentum flips **or** ATR ratio < 0.9 (expansion died). Code: lines 141–142.
- **Position sizing:** full ±1 directional notional, no scaling.
- **Regime filter:** squeeze then expansion — width ratio ≤ 0.85 shifted one bar, ATR ratio ≥ 1.1.
  Code: lines 117–130 (`squeeze_ok`, `expansion_ok`).

Signal families: volatility_regime (squeeze + expansion), breakout (Keltner), trend (SMA 100),
momentum (ROC 12), volume.

## Which signals actually fire

Train, bar-level fire rate (`python3 -m src.strategy.lab --families`):

| Candidate | Family | BTC | ETH | Read |
|---|---|---|---|---|
| trend-breakout | breakout | 1.91% / 1.69% | 2.07% / 1.81% | very rare, but it is the entry trigger |
| trend-breakout | momentum | 50.1% / 49.8% | 50.0% / 49.9% | coin-flip by construction |
| trend-breakout | trend | 47.3% / 51.8% | 50.9% / 48.2% | near coin-flip |
| trend-breakout | volatility_regime | 58.0% | 61.3% | permissive |
| trend-breakout | volume | 29.0% | 28.8% | meaningful gate |
| mean-reversion | mean_reversion | 7.4% / 7.2% | 7.3% / 6.9% | rare, as intended |
| mean-reversion | momentum (RSI) | 11.7% / 12.5% | 11.9% / 13.5% | rare |
| mean-reversion | volatility_regime | 88.7% | 89.7% | nearly always true — weak filter |
| mean-reversion | volume | 17.3% | 17.0% | meaningful gate |
| vol-breakout | breakout | 10.3% / 9.6% | 11.2% / 10.4% | moderate |
| vol-breakout | volatility_regime | 6.9% | 6.6% | rare, as intended |
| vol-breakout | trend | 49.4% / 50.1% | 50.3% / 49.3% | coin-flip |
| vol-breakout | momentum | 49.8% / 50.1% | 49.4% / 50.5% | coin-flip |
| vol-breakout | volume | 25.3% | 25.0% | meaningful gate |

Observations: the Donchian breakout (≈2%), z-score trigger (≈7%), and squeeze+expansion (≈7%) are
the real gates and fire rarely, as designed. Two families are **dead weight as filters**:
mean-reversion's `volatility_regime` is true ~89% of bars (it removes almost nothing), and the
trend/momentum families hover at 50% by construction, so their standalone information is close to
zero — the edge must come from the conjunction, not from any one of them. The mean-reversion
volume gate (17%) does real work; the trend-breakout volume gate (29%) does some.

## Sweeps (train only)

One documented 3×3 grid per candidate (9 configs), in `Candidate.grid()`, selected only on train
by `sweep.py::run_sweep`: a config is eligible only if **both** symbols make ≥20 train trades,
then the winner maximises the **minimum** Calmar across BTC/ETH (ties: min expectancy, then lower
max drawdown). No exhaustive search, no validation or test data in selection. The chosen params
are then applied unchanged to validation.

- `trend-breakout`: `donchian_n ∈ {40, 55, 80} × vol_mult ∈ {1.0, 1.1, 1.25}`; every config is
  eligible, best min-Calmar is negative (−0.41) — no good train config exists.
- `mean-reversion`: `z_entry ∈ {1.5, 2.0, 2.5} × rsi_buy ∈ {25, 30, 35}`; best min-Calmar −0.29,
  all configs negative on both symbols.
- `vol-breakout`: `keltner_k ∈ {1.5, 2.0, 2.5} × atr_expansion ∈ {1.0, 1.1, 1.25}`; best min-Calmar
  +0.66 (BTC 1.01, ETH 0.66), but the top row is not the highest BTC Calmar, which is the intended
  min-symbol discipline.

## Losers and honest failures

- **Nothing beats buy-and-hold out-of-sample.** Validation BTCUSDT buy-and-hold +151.85% over 1.5
  years; the best strategy on BTC is `trend-breakout` at −10.97% total.
- **`trend-breakout` is a loser on both symbols, both slices.** Train expectancy is ≈0/−0.5%, and
  validation is −0.07%/−0.45% with PF < 1 and max drawdown 37–49%. The Donchian/MA/ROC/volume
  conjunction does not rescue it.
- **`mean-reversion` fails on BTC** (validation −44.05%, PF 0.66, Calmar −0.69) and is only
  marginally positive on ETH (+6.22%, PF 1.07) — a single small winner among six symbol×candidate
  validation cells, well within noise for 166 trades, and it becomes −17.2% at 2× costs.
- **`vol-breakout` is the overfit poster child:** train Calmar 1.01/0.66 and PF 1.69/1.49 collapse
  to validation Calmar −0.16/−0.22 and PF 0.91/0.87. Its 39–42 validation trades are too few to
  claim significance either way.
- **Cost stress:** at 2× fees+slippage every validation cell is worse, and the only positive cell
  (mean-reversion ETH) flips to −17.2%. Round-trip cost is 15 bps; trade counts of 39–284 over 1.5
  years mean costs are a first-order term, not a rounding error.
- **Funding is small in these samples** (|funding| ≤ 2.84% of equity over 1.5 years), so it does
  not explain the failures; fees and adverse selection do.
- **Dead-weight filters** noted above: mean-reversion's near-always-true volatility gate and the
  50/50 trend/momentum families are not earning their complexity. If this lab is extended, those
  are the first candidates to cut, not the parameters to tune.

## Reproduction

```bash
cd /home/natural/projects/crypto-trading-team
python3 -m pytest tests/strategy -q        # 36 passed
python3 -m src.strategy.lab                # train sweeps + validation scoring
python3 -m src.strategy.lab --families     # additions: per-family fire frequency
```

Test inventory (36): 7 split tests, 3 cost tests, 8 equality tests (6 real-data + 2 failure
demonstrations), 5 lookahead tests (3 candidates + broken-implementation demo + execution shift),
7 family tests (3 declaration + 3 emission + 1 structural), 6 backtest mechanics tests.
`python3 -m src.strategy.lab` reports `bars: train BTCUSDT=22656, ETHUSDT=22656; validation
BTCUSDT=13128, ETHUSDT=13128` and `sealed test slice was not requested or read`.
