"""Minimal vectorized backtest of decision-time signals.

Execution contract
------------------
``target[i]`` is decided at the close of bar ``i`` and executed at the open of
bar ``i+1``; therefore the position held during bar ``i`` is
``execute_positions(target)[i] == target[i-1]``.  The first bar is always flat.

Costs
-----
Turnover is charged at ``fee_bps + slippage_bps`` per unit traded; funding from
the stored historical rates is charged to the position held across each
settlement.  Sizing is a constant 1.0x equity notional (no leverage, no
pyramiding): target values are -1, 0, +1 units of notional.

This is a research evaluator, not the execution engine.  Phase 4 owns the
purged walk-forward harness and gate verdict.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .costs import BYBIT_DEFAULTS, CostModel
from .series import BarSeries, SignalBundle, execute_positions

MS_PER_DAY = 86_400_000
MS_PER_YEAR = 365.25 * 86_400_000


@dataclass(frozen=True, slots=True)
class Metrics:
    symbol: str
    bars: int
    trades: int
    win_rate: float
    expectancy: float
    profit_factor: float
    payoff: float
    max_drawdown: float
    total_return: float
    cagr: float
    sharpe: float
    calmar: float
    exposure: float
    avg_trade_bars: float
    funding_paid: float
    turnover: float
    final_equity: float

    def to_dict(self) -> dict[str, float | int | str]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class BacktestResult:
    metrics: Metrics
    equity: np.ndarray
    trade_returns: np.ndarray


def funding_by_bar(series: BarSeries) -> np.ndarray:
    """Sum of historical funding rates settling inside each bar.

    A settlement at time ``t`` is charged to the bar with
    ``open_time < t <= close_time`` (i.e. the position held through that
    settlement).
    """
    out = np.zeros(series.n, dtype=np.float64)
    if series.funding_time_ms.size == 0:
        return out
    idx = np.searchsorted(series.open_time_ms, series.funding_time_ms, side="left") - 1
    keep = (idx >= 0) & (idx < series.n)
    np.add.at(out, idx[keep], series.funding_rate[keep])
    return out


def _trade_returns(
    position: np.ndarray,
    returns: np.ndarray,
    funding: np.ndarray,
    cost: CostModel,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Per-trade net returns after two one-way costs (entry and exit)."""
    trades: list[float] = []
    lengths: list[int] = []
    funding_paid = 0.0
    one_way = cost.one_way_rate
    i = 0
    n = position.shape[0]
    while i < n:
        side = position[i]
        if side == 0.0:
            i += 1
            continue
        start = i
        while i + 1 < n and position[i + 1] == side:
            i += 1
        end = i
        raw = 1.0
        fund_share = 0.0
        for bar in range(start, end + 1):
            raw *= 1.0 + side * returns[bar]
            fund_share += funding[bar]
        raw *= 1.0 - side * fund_share
        net = raw * (1.0 - one_way) * (1.0 - one_way) - 1.0
        trades.append(net)
        lengths.append(end - start + 1)
        funding_paid += side * fund_share
        i += 1
    return (
        np.asarray(trades, dtype=np.float64),
        np.asarray(lengths, dtype=np.float64),
        funding_paid,
    )


def _equity_curve(
    position: np.ndarray,
    returns: np.ndarray,
    funding: np.ndarray,
    cost: CostModel,
) -> np.ndarray:
    turnover = np.abs(np.diff(position, prepend=0.0))
    factor = 1.0 + position * returns
    factor *= 1.0 - turnover * cost.one_way_rate
    if cost.charge_funding:
        factor *= 1.0 - position * funding
    if np.any(factor <= 0.0):
        raise ValueError("non-positive equity factor; position/cost model is degenerate")
    return np.cumprod(factor)


def _max_drawdown(equity: np.ndarray) -> float:
    curve = np.concatenate(([1.0], equity))
    peak = np.maximum.accumulate(curve)
    return float(np.max(1.0 - curve / peak))


def _sharpe(equity: np.ndarray, open_time_ms: np.ndarray) -> float:
    if equity.shape[0] < 2:
        return 0.0
    day = open_time_ms // MS_PER_DAY
    last_of_day = np.flatnonzero(np.diff(day, append=day[-1] + 1) != 0)
    daily_equity = np.concatenate(([1.0], equity[last_of_day]))
    daily_returns = np.diff(daily_equity) / daily_equity[:-1]
    std = float(np.std(daily_returns))
    if std == 0.0:
        return 0.0
    return float(np.mean(daily_returns) / std * np.sqrt(365.0))


def run_backtest(
    series: BarSeries,
    bundle: SignalBundle,
    cost: CostModel = BYBIT_DEFAULTS,
) -> BacktestResult:
    position = execute_positions(bundle.target)
    if position.shape[0] != series.n:
        raise ValueError("signal length does not match series length")
    close = series.close
    returns = np.zeros(series.n, dtype=np.float64)
    if series.n > 1:
        returns[1:] = close[1:] / close[:-1] - 1.0
    funding = funding_by_bar(series)

    equity = _equity_curve(position, returns, funding, cost)
    trade_returns, trade_lengths, funding_paid = _trade_returns(
        position, returns, funding, cost
    )

    n = series.n
    years = n * 3_600_000.0 / MS_PER_YEAR
    final_equity = float(equity[-1])
    cagr = final_equity ** (1.0 / years) - 1.0 if final_equity > 0 else -1.0
    max_dd = _max_drawdown(equity)
    calmar = float(cagr / max_dd) if max_dd > 0.0 else 0.0

    if trade_returns.size:
        wins = trade_returns[trade_returns > 0.0]
        losses = trade_returns[trade_returns < 0.0]
        win_rate = float(wins.size / trade_returns.size)
        expectancy = float(np.mean(trade_returns))
        gross_win = float(np.sum(wins))
        gross_loss = float(-np.sum(losses))
        profit_factor = float(gross_win / gross_loss) if gross_loss > 0 else float("inf")
        payoff = (
            float(np.mean(wins) / -np.mean(losses))
            if wins.size and losses.size
            else float("inf")
        )
        avg_bars = float(np.mean(trade_lengths))
    else:
        win_rate = expectancy = 0.0
        profit_factor = payoff = 0.0
        avg_bars = 0.0

    metrics = Metrics(
        symbol=series.symbol,
        bars=n,
        trades=int(trade_returns.size),
        win_rate=win_rate,
        expectancy=expectancy,
        profit_factor=profit_factor,
        payoff=payoff,
        max_drawdown=max_dd,
        total_return=final_equity - 1.0,
        cagr=float(cagr),
        sharpe=_sharpe(equity, series.open_time_ms),
        calmar=calmar,
        exposure=float(np.mean(position != 0.0)),
        avg_trade_bars=avg_bars,
        funding_paid=funding_paid,
        turnover=float(np.sum(np.abs(np.diff(position, prepend=0.0)))),
        final_equity=final_equity,
    )
    return BacktestResult(metrics=metrics, equity=equity, trade_returns=trade_returns)
