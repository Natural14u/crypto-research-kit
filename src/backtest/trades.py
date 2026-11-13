"""Per-trade extraction with timestamps.

``src.strategy.backtest.run_backtest`` returns an array of net trade returns but
not *when* each trade happened.  Monthly bucketing (Spec I §B.1) needs the
timestamp, so this module mirrors the trade loop exactly and records the entry /
exit bar and time for each trade.

The return formula is copied deliberately, not re-invented: a trade's net return
is the compounded side-adjusted bar returns over the holding period, adjusted for
funding and two one-way transaction costs.  :func:`extract_trades` can assert
that its returns equal ``run_backtest(...).trade_returns`` so the two cannot
silently drift.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.strategy.backtest import funding_by_bar, run_backtest
from src.strategy.costs import CostModel
from src.strategy.series import BarSeries, SignalBundle, execute_positions

STEP_MS = 3_600_000


@dataclass(frozen=True, slots=True)
class TradeRecord:
    """One completed trade with the information needed by the monthly audit."""

    symbol: str
    side: int
    entry_bar: int
    exit_bar: int
    entry_time_ms: int
    exit_time_ms: int  # bar close of the exit bar (realisation time)
    bars_held: int
    funding_paid: float
    net_return: float

    def as_dict(self) -> dict[str, float | int | str]:
        return {
            "symbol": self.symbol,
            "side": self.side,
            "entry_bar": self.entry_bar,
            "exit_bar": self.exit_bar,
            "entry_time_ms": self.entry_time_ms,
            "exit_time_ms": self.exit_time_ms,
            "bars_held": self.bars_held,
            "funding_paid": self.funding_paid,
            "net_return": self.net_return,
        }


def bar_returns(series: BarSeries) -> np.ndarray:
    returns = np.zeros(series.n, dtype=np.float64)
    if series.n > 1:
        returns[1:] = series.close[1:] / series.close[:-1] - 1.0
    return returns


def extract_trades(
    series: BarSeries,
    bundle: SignalBundle,
    cost: CostModel,
    *,
    verify: bool = False,
) -> list[TradeRecord]:
    """Return every completed trade, including entry/exit timestamps.

    Timestamps are the bar open of the entry bar and the bar **close** of the
    exit bar, because that is when the PnL is realised.  Monthly bucketing uses
    ``exit_time_ms`` and that convention is recorded in the results JSON.
    """
    position = execute_positions(bundle.target)
    if position.shape[0] != series.n:
        raise ValueError("signal length does not match series length")

    returns = bar_returns(series)
    funding = funding_by_bar(series)
    one_way = cost.one_way_rate

    trades: list[TradeRecord] = []
    i = 0
    while i < series.n:
        side = position[i]
        if side == 0.0:
            i += 1
            continue
        start = i
        while i + 1 < series.n and position[i + 1] == side:
            i += 1
        end = i

        raw = 1.0
        fund_share = 0.0
        for bar in range(start, end + 1):
            raw *= 1.0 + side * returns[bar]
            fund_share += funding[bar]
        raw *= 1.0 - side * fund_share
        net = raw * (1.0 - one_way) * (1.0 - one_way) - 1.0

        trades.append(
            TradeRecord(
                symbol=series.symbol,
                side=int(side),
                entry_bar=start,
                exit_bar=end,
                entry_time_ms=int(series.open_time_ms[start]),
                exit_time_ms=int(series.open_time_ms[end]) + STEP_MS,
                bars_held=end - start + 1,
                funding_paid=float(side * fund_share),
                net_return=float(net),
            )
        )
        i += 1

    if verify:
        expected = run_backtest(series, bundle, cost=cost).trade_returns
        actual = np.asarray([t.net_return for t in trades], dtype=np.float64)
        if actual.shape != expected.shape or not np.allclose(actual, expected):
            raise AssertionError(
                "trade extraction disagrees with run_backtest.trade_returns "
                f"({actual.shape} vs {expected.shape})"
            )
    return trades


def max_holding_bars(trades: list[TradeRecord]) -> int:
    return max((trade.bars_held for trade in trades), default=0)
