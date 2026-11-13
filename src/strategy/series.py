"""Bar-series container and signal shapes shared by every candidate.

A :class:`BarSeries` is built from the Phase-2 :class:`src.data.MarketData`
object.  Bars must sit on a contiguous 1h grid: if a gap is present we **raise**
instead of interpolating or forward-filling.  ETHUSDT's pre-listing gap lives
before 2021-03-15 and therefore outside every research slice; the rule still
holds for any future data problem.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from src.data import MarketData

STEP_MS = 3_600_000


@dataclass(frozen=True, slots=True)
class BarSeries:
    symbol: str
    open_time_ms: np.ndarray  # int64, bar open times
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    funding_time_ms: np.ndarray
    funding_rate: np.ndarray

    @classmethod
    def from_market_data(cls, data: MarketData) -> "BarSeries":
        bars = data.bars
        if not bars:
            raise ValueError(f"{data.symbol}: no bars returned")
        open_ms = np.asarray([b.open_time_ms for b in bars], dtype=np.int64)
        gaps = np.diff(open_ms)
        if not np.all(gaps == STEP_MS):
            bad = np.flatnonzero(gaps != STEP_MS)[:5]
            raise ValueError(
                f"{data.symbol}: non-contiguous bar grid at indices {bad.tolist()} "
                f"(deltas {gaps[bad].tolist()}ms); refusing to forward-fill"
            )
        series = cls(
            symbol=data.symbol,
            open_time_ms=open_ms,
            open=np.asarray([b.open for b in bars], dtype=np.float64),
            high=np.asarray([b.high for b in bars], dtype=np.float64),
            low=np.asarray([b.low for b in bars], dtype=np.float64),
            close=np.asarray([b.close for b in bars], dtype=np.float64),
            volume=np.asarray([b.volume for b in bars], dtype=np.float64),
            funding_time_ms=np.asarray(
                [f.funding_time_ms for f in data.funding], dtype=np.int64
            ),
            funding_rate=np.asarray(
                [f.funding_rate for f in data.funding], dtype=np.float64
            ),
        )
        if not np.all(np.isfinite(series.close)):
            raise ValueError(f"{data.symbol}: non-finite close price")
        return series

    @property
    def n(self) -> int:
        return int(self.close.shape[0])

    def truncate(self, n: int) -> "BarSeries":
        if n <= 0:
            raise ValueError("n must be positive")
        return BarSeries(
            symbol=self.symbol,
            open_time_ms=self.open_time_ms[:n],
            open=self.open[:n],
            high=self.high[:n],
            low=self.low[:n],
            close=self.close[:n],
            volume=self.volume[:n],
            funding_time_ms=self.funding_time_ms,
            funding_rate=self.funding_rate,
        )


@dataclass(frozen=True, slots=True)
class FamilySpec:
    """Declaration of one signal family used by a candidate.

    ``family`` is the independent-family label (trend, momentum, volatility,
    volume, mean_reversion, ...); at least three distinct labels are required.
    """

    key: str
    family: str
    description: str
    code: str


@dataclass(frozen=True, slots=True)
class SignalBundle:
    """Decision-time signals produced by one candidate.

    ``target[i]`` is decided using bars ``0..i`` only and is executed at the
    open of bar ``i+1`` (see :func:`execute_positions`).  Values are -1, 0, +1.
    ``families`` holds the boolean condition of each declared family at bar i
    (also decision-time, unshifted) so fire frequency is measurable.
    """

    target: np.ndarray
    families: dict[str, np.ndarray] = field(default_factory=dict)

    def __post_init__(self) -> None:
        arr = np.asarray(self.target)
        if arr.ndim != 1:
            raise ValueError("target must be one-dimensional")
        if not np.isin(arr, (-1, 0, 1)).all():
            raise ValueError("target values must be -1, 0 or +1")
        for key, value in self.families.items():
            if np.asarray(value).shape != arr.shape:
                raise ValueError(f"family {key!r} shape does not match target")

    def family_frequencies(self) -> dict[str, float]:
        return {
            key: float(np.mean(np.asarray(value, dtype=bool)))
            for key, value in self.families.items()
        }


def execute_positions(target: np.ndarray) -> np.ndarray:
    """Shift decision-time targets by one bar: signal at i acts at i+1."""
    arr = np.asarray(target, dtype=np.float64)
    return np.concatenate(([0.0], arr[:-1]))


def hold_mask(entry: np.ndarray, exit_: np.ndarray) -> np.ndarray:
    """Vectorized "hold while not exited" state.

    ``entry`` wins over ``exit_`` on the same bar.  Equivalent to the
    bar-by-bar boolean state in ``barwise.PositionState``.
    """
    entry = np.asarray(entry, dtype=bool)
    exit_ = np.asarray(exit_, dtype=bool) & ~entry
    index = np.arange(entry.shape[0])
    last_entry = np.maximum.accumulate(np.where(entry, index, -1))
    last_exit = np.maximum.accumulate(np.where(exit_, index, -1))
    return (last_entry >= 0) & (last_entry > last_exit)


def target_from_holds(long_hold: np.ndarray, short_hold: np.ndarray) -> np.ndarray:
    long_hold = np.asarray(long_hold, dtype=bool)
    short_hold = np.asarray(short_hold, dtype=bool)
    target = np.zeros(long_hold.shape[0], dtype=np.int8)
    target[long_hold & ~short_hold] = 1
    target[short_hold & ~long_hold] = -1
    return target
