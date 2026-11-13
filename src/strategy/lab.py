"""Reproducible command-line runner for the Phase-3 strategy lab.

    python3 -m src.strategy.lab            # train sweep + validation scoring
    python3 -m src.strategy.lab --families # per-family fire frequency on train

Everything printed is derived from ``data/history`` through the guarded split
loader; the sealed test slice is never requested.  This is the command quoted
in ``analysis/phase3-strategy-lab.md``.
"""

from __future__ import annotations

import argparse
from typing import Sequence

from .backtest import run_backtest
from .candidates import CANDIDATES, Candidate
from .costs import BYBIT_DEFAULTS
from .series import BarSeries
from .splits import SYMBOLS, TRAIN, VALIDATION, load_slice
from .sweep import MIN_TRADES, run_sweep


def load_slice_series(name: str) -> dict[str, BarSeries]:
    return {
        symbol: BarSeries.from_market_data(load_slice(name, symbol))
        for symbol in SYMBOLS
    }


def _pct(value: float) -> str:
    if value == float("inf"):
        return "inf"
    return f"{value * 100:+.2f}%"


def _num(value: float, digits: int = 2) -> str:
    if value == float("inf"):
        return "inf"
    return f"{value:.{digits}f}"


def _params(params: dict[str, float]) -> str:
    return ", ".join(f"{key}={value:g}" for key, value in sorted(params.items()))


def print_sweep(candidate: Candidate, train: dict[str, BarSeries]) -> None:
    result = run_sweep(candidate, train)
    print(f"\n### Train sweep — {candidate.key} ({len(result.rows)} configs, "
          f"min {MIN_TRADES} trades/symbol)")
    print("| rank | params | eligible | " + " | ".join(
        f"{s} trades | {s} expectancy | {s} calmar" for s in train))
    print("|---|---|---|" + "---|" * (3 * len(train)))
    for rank, row in enumerate(result.rows, 1):
        cells = " | ".join(
            f"{row.metrics[s].trades} | {_pct(row.metrics[s].expectancy)} | "
            f"{_num(row.metrics[s].calmar)}"
            for s in train
        )
        print(f"| {rank} | {_params(row.params)} | {'yes' if row.eligible else 'NO'} | {cells} |")
    print(f"Selected: {_params(result.best.params)} (score={_num(result.best.score)}, "
          f"eligible={result.best.eligible})")


def print_validation(candidate: Candidate, params: dict[str, float],
                     validation: dict[str, BarSeries]) -> None:
    print(f"\n### Validation — {candidate.key} params ({_params(params)})")
    print("| symbol | trades | win rate | expectancy | PF | payoff | maxDD | sharpe | calmar | total | funding |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for symbol, series in validation.items():
        metrics = run_backtest(series, candidate.vectorized(series, params),
                               BYBIT_DEFAULTS).metrics
        print(
            f"| {symbol} | {metrics.trades} | {metrics.win_rate * 100:.1f}% | "
            f"{_pct(metrics.expectancy)} | {_num(metrics.profit_factor)} | "
            f"{_num(metrics.payoff)} | {metrics.max_drawdown * 100:.1f}% | "
            f"{_num(metrics.sharpe)} | {_num(metrics.calmar)} | "
            f"{_pct(metrics.total_return)} | {_pct(metrics.funding_paid)} |"
        )


def print_families(candidates: Sequence[Candidate], train: dict[str, BarSeries]) -> None:
    print("\n### Signal-family fire frequency (train, bar-level)")
    print("| candidate | symbol | family | side | fire % |")
    print("|---|---|---|---|---|")
    for candidate in candidates:
        for symbol, series in train.items():
            bundle = candidate.vectorized(series, candidate.defaults)
            frequencies = bundle.family_frequencies()
            for key in sorted(frequencies):
                family, _, side = key.rpartition("_")
                print(f"| {candidate.key} | {symbol} | {family} | {side} | "
                      f"{frequencies[key] * 100:.2f}% |")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--families", action="store_true",
                        help="also print per-family fire frequency on train")
    parser.add_argument("--candidates", default="all",
                        help="comma-separated candidate keys, or 'all'")
    args = parser.parse_args(argv)

    selected = CANDIDATES
    if args.candidates != "all":
        wanted = {key.strip() for key in args.candidates.split(",")}
        selected = tuple(c for c in CANDIDATES if c.key in wanted)
        missing = wanted - {c.key for c in selected}
        if missing:
            parser.error(f"unknown candidates {sorted(missing)}")

    print("Phase-3 strategy lab — costs: "
          f"fee={BYBIT_DEFAULTS.fee_bps}bps slippage={BYBIT_DEFAULTS.slippage_bps}bps "
          f"funding={'historical' if BYBIT_DEFAULTS.charge_funding else 'off'}")
    print(f"train: [{TRAIN.start.isoformat()}, {TRAIN.end.isoformat()})")
    print(f"validation: [{VALIDATION.start.isoformat()}, {VALIDATION.end.isoformat()})")
    print("sealed test slice was not requested or read")

    train = load_slice_series("train")
    validation = load_slice_series("validation")
    print(f"bars: train " + ", ".join(f"{s}={len(series.close)}" for s, series in train.items())
          + "; validation " + ", ".join(f"{s}={len(series.close)}" for s, series in validation.items()))

    for candidate in selected:
        print_sweep(candidate, train)
    for candidate in selected:
        result = run_sweep(candidate, train)
        print_validation(candidate, result.best.params, validation)
    if args.families:
        print_families(selected, train)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
