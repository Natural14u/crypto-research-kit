"""Configuration for the fixed, small Phase-2 dataset.

The defaults intentionally describe a *small, fully historical* range: the
pipeline must never grow into a data lake by accident.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .timeframes import UTC, ensure_utc, normalize_timeframe

DEFAULT_VENUE = "bybit"
DEFAULT_CATEGORY = "linear"  # Bybit USDT perpetuals
DEFAULT_SYMBOLS: tuple[str, ...] = ("BTCUSDT", "ETHUSDT")
DEFAULT_TIMEFRAMES: tuple[str, ...] = ("1h",)
DEFAULT_START = datetime(2026, 10, 1, tzinfo=UTC)
DEFAULT_END = datetime(2026, 10, 3, tzinfo=UTC)
DEFAULT_DATA_ROOT = Path("data/market")

GAP_POLICIES = ("reject", "report", "ffill")


@dataclass(frozen=True, slots=True)
class PipelineConfig:
    """Immutable build configuration.

    ``start`` and ``end`` bound the *bar open times* fetched: ``start`` is
    inclusive, ``end`` is exclusive.  The final bar therefore closes exactly at
    ``end`` and never beyond the configured range.
    """

    start: datetime = DEFAULT_START
    end: datetime = DEFAULT_END
    symbols: tuple[str, ...] = DEFAULT_SYMBOLS
    timeframes: tuple[str, ...] = DEFAULT_TIMEFRAMES
    data_root: Path = DEFAULT_DATA_ROOT
    venue: str = DEFAULT_VENUE
    category: str = DEFAULT_CATEGORY
    fetch_funding: bool = True
    gap_policy: str = "reject"
    retry_max_attempts: int = 6
    retry_base_delay_s: float = 0.5
    retry_max_delay_s: float = 8.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "start", ensure_utc(self.start, field="start"))
        object.__setattr__(self, "end", ensure_utc(self.end, field="end"))
        object.__setattr__(self, "data_root", Path(self.data_root))
        symbols = tuple(str(symbol).strip().upper() for symbol in self.symbols)
        if not symbols or any(not symbol for symbol in symbols):
            raise ValueError("symbols must be a non-empty tuple of instrument names")
        object.__setattr__(self, "symbols", symbols)
        timeframes = tuple(normalize_timeframe(tf) for tf in self.timeframes)
        if not timeframes:
            raise ValueError("timeframes must be non-empty")
        object.__setattr__(self, "timeframes", timeframes)
        if self.end <= self.start:
            raise ValueError("end must be after start")
        if self.gap_policy not in GAP_POLICIES:
            raise ValueError(f"gap_policy must be one of {GAP_POLICIES}")
        if self.retry_max_attempts < 1:
            raise ValueError("retry_max_attempts must be >= 1")
        if self.retry_max_delay_s <= 0:
            raise ValueError("retry_max_delay_s must be > 0")

    @property
    def range_label(self) -> str:
        return f"{self.start.isoformat()}..{self.end.isoformat()}"
