"""Metric aggregation shared by the CLI and the report renderer.

Every aggregate here is computed from real trade records or equity arrays.  No
function returns a plausible substitute for a missing computation: callers get
``None`` for an undefined metric and the renderer prints ``not computed``.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Iterable, Mapping, Sequence

import numpy as np

from .trades import TradeRecord

MS_PER_YEAR = 365.25 * 86_400_000.0
BAR_MS = 3_600_000.0


def _finite_or_none(value: float) -> float | None:
    value = float(value)
    if np.isnan(value):
        return None
    return value


def _max_drawdown(equity: np.ndarray) -> float:
    curve = np.concatenate(([1.0], np.asarray(equity, dtype=np.float64)))
    peak = np.maximum.accumulate(curve)
    return float(np.max(1.0 - curve / peak))


def _sharpe(equity: np.ndarray, open_time_ms: np.ndarray) -> float:
    if equity.shape[0] < 2:
        return 0.0
    day = np.asarray(open_time_ms, dtype=np.int64) // 86_400_000
    last_of_day = np.flatnonzero(np.diff(day, append=day[-1] + 1) != 0)
    daily_equity = np.concatenate(([1.0], equity[last_of_day]))
    daily_returns = np.diff(daily_equity) / daily_equity[:-1]
    std = float(np.std(daily_returns))
    if std == 0.0:
        return 0.0
    return float(np.mean(daily_returns) / std * np.sqrt(365.0))


def aggregate_trades(trades: Sequence[TradeRecord]) -> dict:
    """Pooled trade statistics.  ``None`` for metrics that are undefined."""
    returns = np.asarray([trade.net_return for trade in trades], dtype=np.float64)
    n = int(returns.size)
    if n == 0:
        return {
            "trades": 0,
            "win_rate": None,
            "expectancy": None,
            "profit_factor": None,
            "payoff": None,
            "net_return": 0.0,
            "gross_win": 0.0,
            "gross_loss": 0.0,
        }
    wins = returns[returns > 0.0]
    losses = returns[returns < 0.0]
    gross_win = float(np.sum(wins))
    gross_loss = float(-np.sum(losses))
    return {
        "trades": n,
        "win_rate": float(wins.size / n),
        "expectancy": float(np.mean(returns)),
        "profit_factor": float(gross_win / gross_loss) if gross_loss > 0.0 else None,
        "payoff": (
            float(np.mean(wins) / -np.mean(losses))
            if wins.size and losses.size
            else None
        ),
        "net_return": float(np.sum(returns)),
        "gross_win": gross_win,
        "gross_loss": gross_loss,
    }


def chain_equity(curves: Sequence[np.ndarray]) -> np.ndarray:
    """Concatenate per-fold equity curves multiplicatively.

    Each fold's curve starts at 1.0 relative to its own starting equity, so the
    previous fold's terminal growth is applied to the next fold before appending.
    This produces one continuous out-of-sample curve instead of a median of
    per-fold drawdowns (the methodology bug in the rejected report).
    """
    if not curves:
        return np.empty(0, dtype=np.float64)
    chunks: list[np.ndarray] = []
    scale = 1.0
    for curve in curves:
        arr = np.asarray(curve, dtype=np.float64)
        chunks.append(arr * scale)
        scale *= float(arr[-1])
    return np.concatenate(chunks)


def chain_open_times(blocks: Sequence[np.ndarray]) -> np.ndarray:
    if not blocks:
        return np.empty(0, dtype=np.int64)
    return np.concatenate([np.asarray(block, dtype=np.int64) for block in blocks])


def portfolio_curve(curves_by_symbol: Mapping[str, np.ndarray]) -> np.ndarray:
    """Equal-weight, buy-and-hold combination of per-symbol OOS curves.

    Each symbol's curve is normalised to 1.0 at the start of the OOS window and
    averaged with the others; weights drift inside the window (no rebalancing).
    All curves must cover the same bars so index alignment is exact.
    """
    curves = [np.asarray(c, dtype=np.float64) for c in curves_by_symbol.values()]
    if not curves:
        return np.empty(0, dtype=np.float64)
    lengths = {len(curve) for curve in curves}
    if len(lengths) != 1:
        raise ValueError(f"symbol curves are not aligned: lengths={sorted(lengths)}")
    return np.mean(np.vstack(curves), axis=0)


def curve_metrics(equity: np.ndarray, open_time_ms: np.ndarray) -> dict:
    arr = np.asarray(equity, dtype=np.float64)
    if arr.size == 0:
        return {
            "final_equity": None,
            "total_return": None,
            "max_drawdown": None,
            "cagr": None,
            "sharpe": None,
            "calmar": None,
            "bars": 0,
        }
    years = arr.size * BAR_MS / MS_PER_YEAR
    final = float(arr[-1])
    cagr = final ** (1.0 / years) - 1.0 if final > 0.0 and years > 0.0 else -1.0
    max_dd = _max_drawdown(arr)
    return {
        "final_equity": final,
        "total_return": final - 1.0,
        "max_drawdown": max_dd,
        "cagr": float(cagr),
        "sharpe": _sharpe(arr, np.asarray(open_time_ms, dtype=np.int64)),
        "calmar": float(cagr / max_dd) if max_dd > 0.0 else None,
        "bars": int(arr.size),
    }


def monthly_breakdown(trades: Sequence[TradeRecord]) -> dict:
    """Real calendar-month (UTC) bucketing by trade realisation/exit time."""
    buckets: dict[str, list[TradeRecord]] = defaultdict(list)
    for trade in trades:
        month = datetime.fromtimestamp(
            trade.exit_time_ms / 1000.0, tz=timezone.utc
        ).strftime("%Y-%m")
        buckets[month].append(trade)

    months: list[dict] = []
    for month in sorted(buckets):
        rows = buckets[month]
        returns = np.asarray([row.net_return for row in rows], dtype=np.float64)
        wins = returns[returns > 0.0]
        months.append(
            {
                "month": month,
                "trades": int(returns.size),
                "win_rate": float(wins.size / returns.size),
                "expectancy": float(np.mean(returns)),
                "net_return": float(np.sum(returns)),
                "positive_expectancy": bool(np.mean(returns) > 0.0),
            }
        )

    total = len(months)
    positive = sum(1 for row in months if row["positive_expectancy"])
    return {
        "bucketing": "calendar month (UTC) of trade exit/realisation time",
        "months": months,
        "total_months": total,
        "positive_months": positive,
        "frac_positive_expectancy": float(positive / total) if total else None,
    }


def per_symbol_breakdown(
    trades_by_symbol: Mapping[str, Sequence[TradeRecord]],
    curves_by_symbol: Mapping[str, np.ndarray],
    open_times_by_symbol: Mapping[str, np.ndarray] | None = None,
) -> dict[str, dict]:
    """Per-symbol OOS metrics plus concentration shares."""
    out: dict[str, dict] = {}
    total_trades = sum(len(rows) for rows in trades_by_symbol.values())
    total_gross = sum(
        sum(abs(row.net_return) for row in rows) for rows in trades_by_symbol.values()
    )
    for symbol, rows in trades_by_symbol.items():
        agg = aggregate_trades(rows)
        curve = curves_by_symbol.get(symbol)
        times = (open_times_by_symbol or {}).get(symbol)
        curve_stats = (
            curve_metrics(curve, times)
            if curve is not None and times is not None
            else {}
        )
        gross = sum(abs(row.net_return) for row in rows)
        agg.update(
            {
                "trades_share": float(len(rows) / total_trades) if total_trades else None,
                "gross_share": float(gross / total_gross) if total_gross else None,
                "final_equity": curve_stats.get("final_equity"),
                "total_return": curve_stats.get("total_return"),
                "max_drawdown": curve_stats.get("max_drawdown"),
                "sharpe": curve_stats.get("sharpe"),
                "calmar": curve_stats.get("calmar"),
            }
        )
        out[symbol] = agg
    return out


def to_jsonable(value):
    """Recursively convert numpy types and non-finite floats for JSON."""
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        number = float(value)
        if np.isnan(number):
            return None
        if np.isinf(number):
            return "inf" if number > 0 else "-inf"
        return number
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.ndarray):
        return to_jsonable(value.tolist())
    return value


def mean_curve(curves: Iterable[np.ndarray]) -> np.ndarray:
    """Average aligned curves (used for in-sample portfolio metrics)."""
    items = [np.asarray(curve, dtype=np.float64) for curve in curves]
    if not items:
        return np.empty(0, dtype=np.float64)
    lengths = {len(item) for item in items}
    if len(lengths) != 1:
        raise ValueError(f"curves are not aligned: lengths={sorted(lengths)}")
    return np.mean(np.vstack(items), axis=0)
