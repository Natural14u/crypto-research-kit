"""Integrity checks that *raise*.

Every violation is an :class:`IntegrityError`.  The pipeline never downgrades
an integrity failure to a warning and never drops the offending row: a bad bar
means the pull is not trustworthy and the build must stop.
"""

from __future__ import annotations

import math
from typing import Sequence

from .timeframes import normalize_timeframe, timeframe_ms
from .types import Bar, FundingRate


class IntegrityError(ValueError):
    """Stored or fetched market data violates a hard invariant."""


def _finite(value: float, *, field: str, open_time_ms: int) -> None:
    if not math.isfinite(value):
        raise IntegrityError(f"non-finite {field}={value!r} at open_time_ms={open_time_ms}")


def validate_bars(bars: Sequence[Bar], timeframe: str, *, context: str = "bars") -> None:
    """Validate ordering, grid alignment and OHLCV invariants.

    Consecutive bars may be separated by more than one interval: that is a
    *gap*, which is legal data but must be reported by
    :mod:`src.data.gaps`.  A non-multiple separation is a broken grid and
    raises here.
    """
    canonical = normalize_timeframe(timeframe)
    step = timeframe_ms(canonical)

    previous_open: int | None = None
    for position, bar in enumerate(bars):
        prefix = f"{context}[{position}]"
        if bar.close_time_ms != bar.open_time_ms + step:
            raise IntegrityError(
                f"{prefix}: close_time_ms={bar.close_time_ms} != "
                f"open_time_ms={bar.open_time_ms} + {step}"
            )
        if bar.open_time_ms % step != 0:
            raise IntegrityError(
                f"{prefix}: open_time_ms={bar.open_time_ms} is not aligned to the "
                f"{canonical} grid ({step} ms)"
            )
        for field_name in ("open", "high", "low", "close"):
            _finite(
                getattr(bar, field_name),
                field=field_name,
                open_time_ms=bar.open_time_ms,
            )
        _finite(bar.volume, field="volume", open_time_ms=bar.open_time_ms)

        if bar.open <= 0 or bar.high <= 0 or bar.low <= 0 or bar.close <= 0:
            raise IntegrityError(f"{prefix}: OHLC prices must be > 0: {bar!r}")
        if bar.high < max(bar.open, bar.close):
            raise IntegrityError(
                f"{prefix}: high={bar.high} < max(open, close)="
                f"{max(bar.open, bar.close)} at {bar.open_time_ms}"
            )
        if bar.low > min(bar.open, bar.close):
            raise IntegrityError(
                f"{prefix}: low={bar.low} > min(open, close)="
                f"{min(bar.open, bar.close)} at {bar.open_time_ms}"
            )
        if bar.high < bar.low:
            raise IntegrityError(f"{prefix}: high={bar.high} < low={bar.low}")
        if bar.volume < 0:
            raise IntegrityError(f"{prefix}: negative volume={bar.volume}")

        if previous_open is not None:
            if bar.open_time_ms == previous_open:
                raise IntegrityError(
                    f"{prefix}: duplicate open_time_ms={bar.open_time_ms}"
                )
            if bar.open_time_ms < previous_open:
                raise IntegrityError(
                    f"{prefix}: timestamps not strictly increasing "
                    f"({bar.open_time_ms} after {previous_open})"
                )
            delta = bar.open_time_ms - previous_open
            if delta % step != 0:
                raise IntegrityError(
                    f"{prefix}: irregular spacing {delta} ms is not a multiple of "
                    f"the {canonical} interval ({step} ms)"
                )
        previous_open = bar.open_time_ms


def validate_funding(funding: Sequence[FundingRate], *, context: str = "funding") -> None:
    previous: int | None = None
    for position, row in enumerate(funding):
        prefix = f"{context}[{position}]"
        _finite(row.funding_rate, field="funding_rate", open_time_ms=row.funding_time_ms)
        if previous is not None:
            if row.funding_time_ms == previous:
                raise IntegrityError(
                    f"{prefix}: duplicate funding_time_ms={row.funding_time_ms}"
                )
            if row.funding_time_ms < previous:
                raise IntegrityError(
                    f"{prefix}: funding timestamps not strictly increasing "
                    f"({row.funding_time_ms} after {previous})"
                )
        previous = row.funding_time_ms


def validate_time_bounds(
    bars: Sequence[Bar],
    *,
    start_ms: int,
    end_ms: int,
    context: str = "bars",
) -> None:
    """Assert that every bar lies inside the configured half-open range."""
    for position, bar in enumerate(bars):
        if bar.open_time_ms < start_ms or bar.open_time_ms >= end_ms:
            raise IntegrityError(
                f"{context}[{position}]: open_time_ms={bar.open_time_ms} outside "
                f"configured range [{start_ms}, {end_ms})"
            )
        if bar.close_time_ms > end_ms:
            raise IntegrityError(
                f"{context}[{position}]: close_time_ms={bar.close_time_ms} exceeds "
                f"configured end {end_ms}"
            )
