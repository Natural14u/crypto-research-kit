"""One small, train-only parameter sweep per candidate.

Grid sizes are fixed in each candidate (9 configs: 2 parameters x 3 values).
Selection rule, applied **only** to the train slice:

1. A config is *eligible* when both symbols trade at least ``MIN_TRADES`` times
   (default 20) on train.
2. Among eligible configs, maximise the **minimum** Calmar across BTCUSDT and
   ETHUSDT — deliberately not the mean, so one symbol cannot carry a config.
3. Ties break on the minimum train expectancy, then on lower max drawdown.

If no config is eligible the best-score config is still reported, but flagged
as ineligible.  The chosen params are then applied unchanged to validation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

from .backtest import Metrics, run_backtest
from .candidates import CANDIDATES, Candidate
from .costs import BYBIT_DEFAULTS, CostModel
from .series import BarSeries

MIN_TRADES = 20


@dataclass(frozen=True, slots=True)
class SweepRow:
    candidate: str
    params: dict[str, float]
    metrics: dict[str, Metrics]
    score: float
    eligible: bool


@dataclass(frozen=True, slots=True)
class SweepResult:
    candidate: str
    rows: tuple[SweepRow, ...]
    best: SweepRow


def evaluate(
    candidate: Candidate,
    params: Mapping[str, float] | None,
    series_by_symbol: Mapping[str, BarSeries],
    cost: CostModel = BYBIT_DEFAULTS,
) -> dict[str, Metrics]:
    out: dict[str, Metrics] = {}
    for symbol, series in series_by_symbol.items():
        bundle = candidate.vectorized(series, params)
        out[symbol] = run_backtest(series, bundle, cost).metrics
    return out


def _row(
    candidate: Candidate,
    params: Mapping[str, float],
    series_by_symbol: Mapping[str, BarSeries],
    cost: CostModel,
) -> SweepRow:
    metrics = evaluate(candidate, params, series_by_symbol, cost)
    eligible = all(m.trades >= MIN_TRADES for m in metrics.values())
    score = min(m.calmar for m in metrics.values())
    return SweepRow(
        candidate=candidate.key,
        params=dict(params),
        metrics=metrics,
        score=float(score) if eligible else float("-inf"),
        eligible=eligible,
    )


def run_sweep(
    candidate: Candidate,
    series_by_symbol: Mapping[str, BarSeries],
    cost: CostModel = BYBIT_DEFAULTS,
) -> SweepResult:
    rows = tuple(
        sorted(
            (_row(candidate, params, series_by_symbol, cost) for params in candidate.grid()),
            key=lambda row: (
                row.eligible,
                row.score,
                min(m.expectancy for m in row.metrics.values()),
                -max(m.max_drawdown for m in row.metrics.values()),
                tuple(sorted(row.params.items())),
            ),
            reverse=True,
        )
    )
    return SweepResult(candidate=candidate.key, rows=rows, best=rows[0])


def sweep_all(
    series_by_symbol: Mapping[str, BarSeries],
    cost: CostModel = BYBIT_DEFAULTS,
    candidates: Sequence[Candidate] = CANDIDATES,
) -> dict[str, SweepResult]:
    return {c.key: run_sweep(c, series_by_symbol, cost) for c in candidates}
