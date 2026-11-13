"""Vectorized rolling indicators and features.

Arithmetic contract (load-bearing for the equality test): every rolling sum is
computed as ``prefix[i+1] - prefix[i+1-n]`` over a sequential cumulative sum,
where non-finite inputs contribute 0 and a separate validity count decides
whether a window is complete.  ``barwise.RollingSum`` reproduces exactly this
arithmetic one bar at a time, so the two implementations agree bit-for-bit.
"""

from __future__ import annotations

import numpy as np


def _window_sum_count(x: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    if n <= 0:
        raise ValueError("window length must be positive")
    arr = np.asarray(x, dtype=np.float64)
    valid = np.isfinite(arr)
    values = np.where(valid, arr, 0.0)
    prefix = np.concatenate(([0.0], np.cumsum(values)))
    counts = np.concatenate(([0.0], np.cumsum(valid.astype(np.float64))))
    total = np.full(arr.shape, np.nan, dtype=np.float64)
    count = np.zeros(arr.shape, dtype=np.float64)
    if arr.shape[0] >= n:
        total[n - 1 :] = prefix[n:] - prefix[:-n]
        count[n - 1 :] = counts[n:] - counts[:-n]
    return total, count


def rolling_sum(x: np.ndarray, n: int) -> np.ndarray:
    total, count = _window_sum_count(x, n)
    return np.where(count == n, total, np.nan)


def rolling_mean(x: np.ndarray, n: int) -> np.ndarray:
    total, count = _window_sum_count(x, n)
    return np.where(count == n, total / n, np.nan)


def rolling_std(x: np.ndarray, n: int) -> np.ndarray:
    total, count = _window_sum_count(x, n)
    total_sq, _ = _window_sum_count(np.asarray(x, dtype=np.float64) ** 2, n)
    with np.errstate(invalid="ignore"):
        mean = total / n
        var = total_sq / n - mean * mean
    var = np.maximum(var, 0.0)
    return np.where(count == n, np.sqrt(var), np.nan)


def rolling_max(x: np.ndarray, n: int) -> np.ndarray:
    if n <= 0:
        raise ValueError("window length must be positive")
    arr = np.asarray(x, dtype=np.float64)
    out = np.full(arr.shape, np.nan, dtype=np.float64)
    if arr.shape[0] < n:
        return out
    windows = np.lib.stride_tricks.sliding_window_view(arr, n)
    out[n - 1 :] = windows.max(axis=-1)
    return out


def rolling_min(x: np.ndarray, n: int) -> np.ndarray:
    return -rolling_max(-np.asarray(x, dtype=np.float64), n)


def shift(x: np.ndarray, n: int) -> np.ndarray:
    arr = np.asarray(x, dtype=np.float64)
    out = np.full(arr.shape, np.nan, dtype=np.float64)
    if arr.shape[0] > n:
        out[n:] = arr[:-n]
    return out


def roc(x: np.ndarray, n: int) -> np.ndarray:
    arr = np.asarray(x, dtype=np.float64)
    base = shift(arr, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        return arr / base - 1.0


def true_range(high: np.ndarray, low: np.ndarray, close: np.ndarray) -> np.ndarray:
    high = np.asarray(high, dtype=np.float64)
    low = np.asarray(low, dtype=np.float64)
    close = np.asarray(close, dtype=np.float64)
    prev_close = shift(close, 1)
    tr = high - low
    if close.shape[0] > 1:
        a = np.abs(high[1:] - prev_close[1:])
        b = np.abs(low[1:] - prev_close[1:])
        tr[1:] = np.maximum(tr[1:], np.maximum(a, b))
    return tr


def atr(high: np.ndarray, low: np.ndarray, close: np.ndarray, n: int) -> np.ndarray:
    return rolling_mean(true_range(high, low, close), n)


def rsi(close: np.ndarray, n: int) -> np.ndarray:
    close = np.asarray(close, dtype=np.float64)
    delta = np.zeros(close.shape[0], dtype=np.float64)
    if close.shape[0] > 1:
        delta[1:] = close[1:] - close[:-1]
    gain = np.maximum(delta, 0.0)
    loss = np.maximum(-delta, 0.0)
    avg_gain = rolling_sum(gain, n)
    avg_loss = rolling_sum(loss, n)
    out = np.full(close.shape[0], np.nan, dtype=np.float64)
    valid = np.arange(close.shape[0]) >= n
    with np.errstate(invalid="ignore", divide="ignore"):
        rs = avg_gain / avg_loss
        value = 100.0 - 100.0 / (1.0 + rs)
    out[valid] = value[valid]
    both_zero = valid & (avg_gain == 0.0) & (avg_loss == 0.0)
    out[both_zero] = 50.0
    only_gain = valid & (avg_loss == 0.0) & (avg_gain > 0.0)
    out[only_gain] = 100.0
    return out


def zscore(x: np.ndarray, n: int) -> np.ndarray:
    mean = rolling_mean(x, n)
    std = rolling_std(x, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = (np.asarray(x, dtype=np.float64) - mean) / std
    return np.where(std > 0.0, out, np.nan)


def atr_ratio(
    high: np.ndarray, low: np.ndarray, close: np.ndarray, fast: int, slow: int
) -> np.ndarray:
    """Fast ATR divided by its own slow rolling mean: a volatility-regime ratio."""
    fast_atr = atr(high, low, close, fast)
    base = rolling_mean(fast_atr, slow)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = fast_atr / base
    return np.where(base > 0.0, out, np.nan)


def volume_ratio(volume: np.ndarray, n: int) -> np.ndarray:
    base = rolling_mean(volume, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.asarray(volume, dtype=np.float64) / base
    return np.where(base > 0.0, out, np.nan)
