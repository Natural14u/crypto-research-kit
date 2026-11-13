"""Market-regime measurement for Spec I1 §B.3.

The rejected report hardcoded ``regimes_ok = True``.  This module measures the
out-of-sample window instead: Wilder's ADX(14) classifies each bar as trending
(ADX >= 25), range-bound (ADX <= 20) or transitional.  The gate asks for at
least two distinct regimes in the OOS window; we require each of "trending" and
"range-bound" to cover at least 10% of the valid OOS bars for **every** symbol.

If there are too few valid bars to compute ADX, ``regimes_ok`` is ``None`` and
the report says **NOT VERIFIED** rather than turning an unknown into a pass.
"""

from __future__ import annotations

import numpy as np

from src.strategy.indicators import true_range
from src.strategy.series import BarSeries

DEFAULT_PERIOD = 14
TREND_THRESHOLD = 25.0
RANGE_THRESHOLD = 20.0
MIN_REGIME_SHARE = 0.10


def _wilder_smooth(values: np.ndarray, period: int) -> np.ndarray:
    """Wilder's recursive smoothing with a simple first-window seed."""
    arr = np.asarray(values, dtype=np.float64)
    out = np.full(arr.shape, np.nan, dtype=np.float64)
    if arr.size < period:
        return out
    out[period - 1] = float(np.sum(arr[:period]))
    for i in range(period, arr.size):
        out[i] = out[i - 1] - out[i - 1] / period + arr[i]
    return out


def adx(
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    period: int = DEFAULT_PERIOD,
) -> np.ndarray:
    """Average Directional Index aligned one bar later than the input close.

    Returned array has the same length as ``close``; the first ``2*period``
    values are ``nan`` because both the DI and the DX smoothing need warmup.
    """
    high = np.asarray(high, dtype=np.float64)
    low = np.asarray(low, dtype=np.float64)
    close = np.asarray(close, dtype=np.float64)
    n = close.shape[0]
    out = np.full(n, np.nan, dtype=np.float64)
    if n <= 2 * period:
        return out

    up_move = high[1:] - high[:-1]
    down_move = low[:-1] - low[1:]
    plus_dm = np.where((up_move > down_move) & (up_move > 0.0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0.0), down_move, 0.0)
    tr = true_range(high, low, close)[1:]

    atr = _wilder_smooth(tr, period)
    plus_sm = _wilder_smooth(plus_dm, period)
    minus_sm = _wilder_smooth(minus_dm, period)
    with np.errstate(invalid="ignore", divide="ignore"):
        plus_di = 100.0 * plus_sm / atr
        minus_di = 100.0 * minus_sm / atr
        denominator = plus_di + minus_di
        dx = np.where(denominator > 0.0, 100.0 * np.abs(plus_di - minus_di) / denominator, 0.0)
    dx = np.where(np.isfinite(dx), dx, np.nan)
    # ATR and DI cancel their Wilder-sum scale as ratios; ADX has no such
    # denominator, so its smoothed sum is divided by `period` (Wilder's average).
    adx_values = _wilder_smooth(dx, period) / period
    out[1:] = adx_values
    return out


def _annualised_realised_vol(close: np.ndarray, window: int = 240) -> np.ndarray:
    close = np.asarray(close, dtype=np.float64)
    log_returns = np.zeros(close.shape, dtype=np.float64)
    if close.size > 1:
        log_returns[1:] = np.log(close[1:] / close[:-1])
    out = np.full(close.shape, np.nan, dtype=np.float64)
    if close.size >= window:
        windows = np.lib.stride_tricks.sliding_window_view(log_returns, window)
        out[window - 1 :] = np.std(windows, axis=-1) * np.sqrt(365.0 * 24.0)
    return out


def regime_profile(
    series: BarSeries,
    start_ms: int,
    end_ms: int,
    *,
    period: int = DEFAULT_PERIOD,
    trend_threshold: float = TREND_THRESHOLD,
    range_threshold: float = RANGE_THRESHOLD,
    min_share: float = MIN_REGIME_SHARE,
) -> dict:
    """Measure the regime mix of ``[start_ms, end_ms)`` for one symbol."""
    adx_values = adx(series.high, series.low, series.close, period)
    realised_vol = _annualised_realised_vol(series.close)
    mask = (
        (series.open_time_ms >= start_ms)
        & (series.open_time_ms < end_ms)
        & np.isfinite(adx_values)
    )
    values = adx_values[mask]
    vol_values = realised_vol[mask]
    bars = int(values.size)
    if bars == 0:
        return {
            "method": "Wilder ADX(14): trending >=25, range-bound <=20, else transition",
            "period": period,
            "trend_threshold": trend_threshold,
            "range_threshold": range_threshold,
            "bars": 0,
            "trending_bars": 0,
            "range_bars": 0,
            "transition_bars": 0,
            "trending_frac": None,
            "range_frac": None,
            "transition_frac": None,
            "adx_median": None,
            "realised_vol_annualised_median": None,
            "regimes_ok": None,
            "reason": "NOT VERIFIED — no valid ADX bars in window",
        }

    trending = values >= trend_threshold
    ranging = values <= range_threshold
    transition = ~(trending | ranging)
    trending_frac = float(np.mean(trending))
    range_frac = float(np.mean(ranging))
    regimes_ok = bool(
        trending_frac >= min_share
        and range_frac >= min_share
        and bars >= period * 4
    )
    return {
        "method": "Wilder ADX(14): trending >=25, range-bound <=20, else transition",
        "period": period,
        "trend_threshold": trend_threshold,
        "range_threshold": range_threshold,
        "min_share": min_share,
        "bars": bars,
        "trending_bars": int(np.sum(trending)),
        "range_bars": int(np.sum(ranging)),
        "transition_bars": int(np.sum(transition)),
        "trending_frac": trending_frac,
        "range_frac": range_frac,
        "transition_frac": float(np.mean(transition)),
        "adx_median": float(np.median(values)),
        "adx_p10": float(np.percentile(values, 10)),
        "adx_p90": float(np.percentile(values, 90)),
        "realised_vol_annualised_median": (
            float(np.median(vol_values)) if np.isfinite(vol_values).any() else None
        ),
        "regimes_ok": regimes_ok,
        "reason": (
            "both trending and range-bound regimes cover >= "
            f"{min_share:.0%} of valid OOS bars"
            if regimes_ok
            else "NOT VERIFIED — OOS window does not show both regimes at the required share"
        ),
    }
