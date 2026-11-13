"""Spot-vs-perp basis series: alignment, basis bps, rolling sigma, widening.

LOOKAHEAD GUARANTEE
-------------------
Every rolling statistic here is **trailing**: the σ and μ used to judge bar
``i`` are estimated from the ``window`` bars that close strictly before bar
``i`` closes.  No centred window, no forward fill, no future bar ever enters a
statistic anchored at an earlier time.  :func:`src.data.loader.load_basis`
additionally bounds the underlying reads by bar *close* time through
:func:`src.data.loader.load`, so a later backtest cannot see a forming spot or
perp bar; ``tests/data/test_basis.py`` fails if that bound is removed.

Numeric precision
-----------------
``basis_bps`` uses IEEE-754 float64 arithmetic.  The relative rounding error
is <= 2**-52 per operation, so for |basis| <= 1e4 bps the absolute error is
below ~1e-11 bps — five orders of magnitude below any venue tick; the spec's
"decimal-safe" requirement is met by documented float64, not ``decimal``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from .timeframes import isoformat_ms
from .types import Bar

#: Default trailing window for σ estimates: 7 days of 1h bars.
DEFAULT_WINDOW = 168

#: Default widening threshold in units of the trailing σ.
DEFAULT_K = 3.0

DAY_MS = 86_400_000
WEEK_MS = 7 * DAY_MS
YEAR_MS = int(365.25 * DAY_MS)


class BasisError(ValueError):
    """The two bar partitions cannot produce a trustworthy basis series."""


@dataclass(frozen=True, slots=True)
class AlignedPair:
    """Inner join of spot and perp bars on ``open_time_ms``.

    ``spot_unmatched`` / ``perp_unmatched`` count the bars each side dropped
    because the other side had no bar with the same open time.  Nothing is
    forward-filled: a missing bar on either side removes the timestamp from
    the joined frame entirely.
    """

    open_time_ms: np.ndarray  # int64, strictly increasing
    close_time_ms: np.ndarray  # int64, open_time_ms + step
    spot_close: np.ndarray  # float64, > 0
    perp_close: np.ndarray  # float64, > 0
    spot_unmatched: int
    perp_unmatched: int

    def __len__(self) -> int:
        return int(self.open_time_ms.size)

    def to_dict(self) -> dict[str, object]:
        return {
            "aligned_bars": len(self),
            "spot_unmatched": self.spot_unmatched,
            "perp_unmatched": self.perp_unmatched,
            "first_open": isoformat_ms(int(self.open_time_ms[0])) if len(self) else None,
            "last_open": isoformat_ms(int(self.open_time_ms[-1])) if len(self) else None,
        }


@dataclass(frozen=True, slots=True)
class BasisSeries:
    """A spot-vs-perp basis series in bps on the shared bar grid.

    ``basis_bps[i] = (perp_close[i] / spot_close[i] - 1) * 1e4`` — positive
    when the perpetual trades above spot.  Carries the unmatched counts from
    alignment so provenance travels with the numbers.
    """

    symbol: str
    open_time_ms: np.ndarray  # int64, strictly increasing
    close_time_ms: np.ndarray  # int64
    spot_close: np.ndarray  # float64
    perp_close: np.ndarray  # float64
    basis_bps: np.ndarray  # float64
    spot_unmatched: int
    perp_unmatched: int

    def __len__(self) -> int:
        return int(self.basis_bps.size)

    def step_ms(self) -> int:
        """Bar width derived from the grid; raises on an inconsistent grid."""
        if len(self) == 0:
            raise BasisError("empty basis series has no step")
        steps = self.close_time_ms - self.open_time_ms
        step = int(steps[0])
        if step <= 0 or not np.all(steps == step):
            raise BasisError(
                f"{self.symbol}: bar grid is inconsistent (close-open ranges "
                f"{np.unique(steps).tolist()}); refusing to derive a step"
            )
        return step


def _sorted_unique_opens(bars: Sequence[Bar], *, side: str) -> dict[int, Bar]:
    indexed: dict[int, Bar] = {}
    for bar in sorted(bars, key=lambda item: item.open_time_ms):
        if bar.open_time_ms in indexed:
            raise BasisError(f"duplicate open_time_ms={bar.open_time_ms} on {side}")
        if not np.isfinite(bar.close) or bar.close <= 0:
            raise BasisError(
                f"{side} close={bar.close!r} at open_time_ms={bar.open_time_ms} "
                "is not finite and positive; basis would be undefined"
            )
        indexed[bar.open_time_ms] = bar
    return indexed


def align_spot_perp(spot: Sequence[Bar], perp: Sequence[Bar]) -> AlignedPair:
    """Inner-join spot and perp bars on ``open_time_ms``; never forward-fill.

    Returns the joined grid plus the number of bars each side dropped
    (``spot_unmatched`` bars existed only on the spot side, and vice versa).
    A matched pair whose ``close_time_ms`` disagrees means the two partitions
    are not on the same timeframe grid and raises instead of silently
    resampling.
    """
    spot_index = _sorted_unique_opens(spot, side="spot")
    perp_index = _sorted_unique_opens(perp, side="perp")
    shared = sorted(set(spot_index) & set(perp_index))
    if shared:
        mismatched = [
            open_ms
            for open_ms in shared
            if spot_index[open_ms].close_time_ms != perp_index[open_ms].close_time_ms
        ]
        if mismatched:
            raise BasisError(
                f"spot and perp bars at open_time_ms={mismatched[:3]} disagree on "
                "close_time_ms; the partitions are not on the same bar grid"
            )
    opens = np.asarray(shared, dtype=np.int64)
    closes = (
        np.asarray([spot_index[open_ms].close_time_ms for open_ms in shared], dtype=np.int64)
        if shared
        else np.asarray([], dtype=np.int64)
    )
    spot_closes = (
        np.asarray([spot_index[open_ms].close for open_ms in shared], dtype=np.float64)
        if shared
        else np.asarray([], dtype=np.float64)
    )
    perp_closes = (
        np.asarray([perp_index[open_ms].close for open_ms in shared], dtype=np.float64)
        if shared
        else np.asarray([], dtype=np.float64)
    )
    return AlignedPair(
        open_time_ms=opens,
        close_time_ms=closes,
        spot_close=spot_closes,
        perp_close=perp_closes,
        spot_unmatched=len(spot_index) - len(shared),
        perp_unmatched=len(perp_index) - len(shared),
    )


def basis_bps(spot_close: Sequence[float], perp_close: Sequence[float]) -> np.ndarray:
    """``(perp_close / spot_close - 1) * 1e4`` in basis points.

    Positive when the perpetual trades above spot.  See the module docstring
    for the float64 precision statement.
    """
    spot = np.asarray(spot_close, dtype=np.float64)
    perp = np.asarray(perp_close, dtype=np.float64)
    if spot.shape != perp.shape:
        raise BasisError(
            f"spot/perp close shapes differ: {spot.shape} != {perp.shape}"
        )
    if spot.size and (not np.all(np.isfinite(spot)) or np.any(spot <= 0)):
        raise BasisError("spot closes must be finite and > 0")
    if spot.size and not np.all(np.isfinite(perp)):
        raise BasisError("perp closes must be finite")
    return (perp / spot - 1.0) * 1e4


def to_basis_series(aligned: AlignedPair, *, symbol: str) -> BasisSeries:
    """Attach the basis values to an :class:`AlignedPair`."""
    values = basis_bps(aligned.spot_close, aligned.perp_close)
    return BasisSeries(
        symbol=symbol,
        open_time_ms=aligned.open_time_ms,
        close_time_ms=aligned.close_time_ms,
        spot_close=aligned.spot_close,
        perp_close=aligned.perp_close,
        basis_bps=values,
        spot_unmatched=aligned.spot_unmatched,
        perp_unmatched=aligned.perp_unmatched,
    )


def _values(basis: "BasisSeries | np.ndarray") -> np.ndarray:
    if isinstance(basis, BasisSeries):
        return basis.basis_bps
    values = np.asarray(basis, dtype=np.float64)
    if values.ndim != 1:
        raise BasisError(f"basis must be 1-D, got shape {values.shape}")
    return values


def _trailing_stats(values: np.ndarray, window: int) -> tuple[np.ndarray, np.ndarray]:
    """Prior-window mean and population σ anchored at each index.

    ``mean[i]`` / ``sigma[i]`` summarise ``values[i-window:i]`` — the window
    of bars that **closed strictly before** bar ``i`` closes.  Both are NaN
    while ``i < window`` (warm-up).  A decision anchored at the close of bar
    ``i`` therefore never sees bar ``i`` itself or anything later.
    """
    if window < 2:
        raise BasisError(f"window must be >= 2, got {window}")
    n = values.size
    mean = np.full(n, np.nan)
    sigma = np.full(n, np.nan)
    if n >= window:
        windows = np.lib.stride_tricks.sliding_window_view(values, window)
        mean[window:] = windows[:-1].mean(axis=1)
        sigma[window:] = windows[:-1].std(axis=1, ddof=0)
    return mean, sigma


def rolling_sigma(basis: "BasisSeries | np.ndarray", window: int) -> np.ndarray:
    """Trailing population σ of the basis over the prior ``window`` bars.

    ``sigma[i]`` uses only bars with ``close_time_ms <= close_time_ms[i-1]``:
    the estimate available when bar ``i`` closes never includes bar ``i`` or
    any later bar.  NaN during the first ``window`` indices.
    """
    values = _values(basis)
    _, sigma = _trailing_stats(values, window)
    return sigma


def widening_events(
    basis: BasisSeries, k: float = DEFAULT_K, window: int = DEFAULT_WINDOW
) -> np.ndarray:
    """Timestamps (``open_time_ms``) where the basis widened beyond ``k``σ.

    An event fires at bar ``i`` when ``|basis[i] - mean[i]| > k * sigma[i]``
    with ``mean``/``sigma`` from the trailing window of bars that closed
    before bar ``i`` (see :func:`rolling_sigma`).  An event at bar ``i`` is
    detectable at ``close_time_ms[i]``, never earlier.  Warm-up bars
    (``i < window``) cannot fire; a zero-σ window cannot fire either.
    """
    if not isinstance(basis, BasisSeries):
        raise BasisError("widening_events requires a BasisSeries (timestamps needed)")
    if k <= 0:
        raise BasisError(f"k must be > 0, got {k}")
    values = basis.basis_bps
    mean, sigma = _trailing_stats(values, window)
    if values.size == 0:
        return np.asarray([], dtype=np.int64)
    with np.errstate(invalid="ignore"):
        fires = (sigma > 0) & (np.abs(values - mean) > k * sigma)
    fires[: min(window, values.size)] = False
    return basis.open_time_ms[np.flatnonzero(fires)].astype(np.int64)


def _lag_bars(step_ms: int, span_ms: int, *, label: str) -> int:
    if span_ms % step_ms != 0:
        raise BasisError(
            f"{label} span {span_ms} ms is not a whole number of {step_ms} ms bars"
        )
    lag = span_ms // step_ms
    if lag < 1:
        raise BasisError(f"{label} lag computed as {lag} bars; must be >= 1")
    return lag


def basis_summary(
    basis: BasisSeries,
    k: float = DEFAULT_K,
    window: int = DEFAULT_WINDOW,
) -> dict[str, object]:
    """Level, tail, change and widening statistics for one basis series.

    Keys: ``bars``, ``first_open``, ``last_close``, ``mean_bps``, ``sd_bps``,
    ``p1_bps``, ``p99_bps``, ``min_bps``, ``max_bps``, ``change_1d_sd_bps``,
    ``change_7d_sd_bps``, ``worst_1d_change_bps``, ``best_1d_change_bps``,
    ``worst_7d_change_bps``, ``best_7d_change_bps``, ``widening_events``,
    ``widening_events_per_year`` (plus provenance keys).  Requires more bars
    than the 7-day lag so every reported statistic is defined.
    """
    if not isinstance(basis, BasisSeries):
        raise BasisError("basis_summary requires a BasisSeries")
    values = basis.basis_bps
    if values.size == 0:
        raise BasisError(f"{basis.symbol}: empty basis series cannot be summarised")
    if not np.all(np.isfinite(values)):
        raise BasisError(f"{basis.symbol}: non-finite basis values; refusing to summarise")

    step = basis.step_ms()
    lag_1d = _lag_bars(step, DAY_MS, label="1d")
    lag_7d = _lag_bars(step, WEEK_MS, label="7d")
    if values.size <= lag_7d:
        raise BasisError(
            f"{basis.symbol}: {values.size} bars cannot support a {lag_7d}-bar 7d lag"
        )

    change_1d = values[lag_1d:] - values[:-lag_1d]
    change_7d = values[lag_7d:] - values[:-lag_7d]

    events = widening_events(basis, k=k, window=window)
    span_ms = int(basis.close_time_ms[-1]) - int(basis.open_time_ms[0])
    years = span_ms / YEAR_MS

    return {
        "symbol": basis.symbol,
        "bars": int(values.size),
        "step_ms": int(step),
        "first_open": isoformat_ms(int(basis.open_time_ms[0])),
        "last_close": isoformat_ms(int(basis.close_time_ms[-1])),
        "spot_unmatched": int(basis.spot_unmatched),
        "perp_unmatched": int(basis.perp_unmatched),
        "mean_bps": float(np.mean(values)),
        "sd_bps": float(np.std(values, ddof=0)),
        "p1_bps": float(np.percentile(values, 1.0)),
        "p99_bps": float(np.percentile(values, 99.0)),
        "min_bps": float(np.min(values)),
        "max_bps": float(np.max(values)),
        "change_1d_sd_bps": float(np.std(change_1d, ddof=0)),
        "change_7d_sd_bps": float(np.std(change_7d, ddof=0)),
        "worst_1d_change_bps": float(np.min(change_1d)),
        "best_1d_change_bps": float(np.max(change_1d)),
        "worst_7d_change_bps": float(np.min(change_7d)),
        "best_7d_change_bps": float(np.max(change_7d)),
        "widening_k": float(k),
        "widening_window": int(window),
        "widening_events": int(events.size),
        "widening_events_per_year": float(events.size / years) if years > 0 else 0.0,
    }
