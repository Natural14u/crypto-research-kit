"""Typed, immutable value objects returned by the data pipeline.

Everything is a frozen dataclass: a caller cannot mutate a bar after it has
been integrity-checked, and the objects are hashable enough for tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .timeframes import isoformat_ms, ms_to_datetime


@dataclass(frozen=True, slots=True)
class Bar:
    """A single OHLCV bar.

    ``open_time_ms`` is the start of the aggregation window.  ``close_time_ms``
    is ``open_time_ms + timeframe_ms`` (exclusive boundary); see
    :data:`src.data.schema.CLOSE_TIME_CONVENTION`.
    """

    open_time_ms: int
    close_time_ms: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    synthetic: bool = False

    @property
    def open_time(self) -> datetime:
        return ms_to_datetime(self.open_time_ms)

    @property
    def close_time(self) -> datetime:
        return ms_to_datetime(self.close_time_ms)

    def to_dict(self) -> dict[str, Any]:
        return {
            "open_time": isoformat_ms(self.open_time_ms),
            "close_time": isoformat_ms(self.close_time_ms),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "synthetic": self.synthetic,
        }

    def content_line(self) -> str:
        """Canonical text for the content checksum.

        ``repr(float)`` is stable for a given IEEE-754 value, which makes this
        checksum portable across Parquet writer versions and row-group layouts.
        """
        return "\t".join(
            (
                str(self.open_time_ms),
                str(self.close_time_ms),
                repr(self.open),
                repr(self.high),
                repr(self.low),
                repr(self.close),
                repr(self.volume),
                "1" if self.synthetic else "0",
            )
        )


@dataclass(frozen=True, slots=True)
class FundingRate:
    """A realised perpetual-futures funding rate at a settlement timestamp."""

    funding_time_ms: int
    funding_rate: float

    @property
    def funding_time(self) -> datetime:
        return ms_to_datetime(self.funding_time_ms)

    def to_dict(self) -> dict[str, Any]:
        return {
            "funding_time": isoformat_ms(self.funding_time_ms),
            "funding_rate": self.funding_rate,
        }

    def content_line(self) -> str:
        return "\t".join((str(self.funding_time_ms), repr(self.funding_rate)))


@dataclass(frozen=True, slots=True)
class Gap:
    """A contiguous run of missing bars on the expected timeframe grid."""

    first_missing_open_ms: int
    last_missing_open_ms: int
    missing_bars: int
    previous_observed_open_ms: int | None
    next_observed_open_ms: int | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "first_missing_open": isoformat_ms(self.first_missing_open_ms),
            "last_missing_open": isoformat_ms(self.last_missing_open_ms),
            "missing_bars": self.missing_bars,
            "previous_observed_open": (
                isoformat_ms(self.previous_observed_open_ms)
                if self.previous_observed_open_ms is not None
                else None
            ),
            "next_observed_open": (
                isoformat_ms(self.next_observed_open_ms)
                if self.next_observed_open_ms is not None
                else None
            ),
        }


@dataclass(frozen=True, slots=True)
class GapReport:
    """Result of gap detection.  Never mutates or fills data by itself."""

    timeframe: str
    expected_first_open_ms: int | None
    expected_last_open_ms: int | None
    observed_bars: int
    expected_bars: int
    gaps: tuple[Gap, ...] = field(default_factory=tuple)

    @property
    def ok(self) -> bool:
        return not self.gaps

    @property
    def missing_bars(self) -> int:
        return sum(gap.missing_bars for gap in self.gaps)

    def to_dict(self, *, max_gaps: int = 200) -> dict[str, Any]:
        return {
            "timeframe": self.timeframe,
            "expected_first_open": (
                isoformat_ms(self.expected_first_open_ms)
                if self.expected_first_open_ms is not None
                else None
            ),
            "expected_last_open": (
                isoformat_ms(self.expected_last_open_ms)
                if self.expected_last_open_ms is not None
                else None
            ),
            "observed_bars": self.observed_bars,
            "expected_bars": self.expected_bars,
            "missing_bars": self.missing_bars,
            "ok": self.ok,
            "gaps": [gap.to_dict() for gap in self.gaps[:max_gaps]],
            "gaps_truncated": len(self.gaps) > max_gaps,
        }


@dataclass(frozen=True, slots=True)
class MarketData:
    """Typed result of :func:`src.data.load`.

    ``bars`` only contains bars whose **close time** is at or before ``as_of``
    and at or before ``end``.  ``funding`` is bounded by the same ``as_of``.
    ``gaps`` is a report, not a filled series; no forward-fill ever happens on
    read.
    """

    symbol: str
    venue: str
    timeframe: str
    start: datetime
    end: datetime
    as_of: datetime
    bars: tuple[Bar, ...]
    funding: tuple[FundingRate, ...]
    schema_version: int
    gap_report: GapReport

    @property
    def first_open_ms(self) -> int | None:
        return self.bars[0].open_time_ms if self.bars else None

    @property
    def last_close_ms(self) -> int | None:
        return self.bars[-1].close_time_ms if self.bars else None

    def to_dict(self, *, max_bars: int | None = None) -> dict[str, Any]:
        bars = self.bars if max_bars is None else self.bars[:max_bars]
        return {
            "symbol": self.symbol,
            "venue": self.venue,
            "timeframe": self.timeframe,
            "schema_version": self.schema_version,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "as_of": self.as_of.isoformat(),
            "rows": len(self.bars),
            "first_open": isoformat_ms(self.bars[0].open_time_ms) if self.bars else None,
            "last_close": isoformat_ms(self.bars[-1].close_time_ms) if self.bars else None,
            "funding_rows": len(self.funding),
            "gap_report": self.gap_report.to_dict(),
            "bars": [bar.to_dict() for bar in bars],
            "funding": [row.to_dict() for row in self.funding],
            "bars_truncated": max_bars is not None and len(self.bars) > max_bars,
        }
