"""Timeframe parsing and UTC time helpers.

All timestamps inside the pipeline are integer milliseconds since the Unix
epoch in UTC.  Datetimes are accepted at the API boundary and normalised to
timezone-aware UTC exactly once.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

UTC = timezone.utc

# Canonical timeframe -> duration in milliseconds.
TF_MS: dict[str, int] = {
    "1m": 60_000,
    "3m": 3 * 60_000,
    "5m": 5 * 60_000,
    "15m": 15 * 60_000,
    "30m": 30 * 60_000,
    "1h": 60 * 60_000,
    "2h": 2 * 60 * 60_000,
    "4h": 4 * 60 * 60_000,
    "6h": 6 * 60 * 60_000,
    "12h": 12 * 60 * 60_000,
    "1d": 24 * 60 * 60_000,
    "1w": 7 * 24 * 60 * 60_000,
}

# Reverse map used to canonicalise alternate spellings such as "60m".
_MS_TO_TF: dict[int, str] = {ms: tf for tf, ms in TF_MS.items()}

# Bybit v5 kline interval codes.
BYBIT_INTERVAL: dict[str, str] = {
    "1m": "1",
    "3m": "3",
    "5m": "5",
    "15m": "15",
    "30m": "30",
    "1h": "60",
    "2h": "120",
    "4h": "240",
    "6h": "360",
    "12h": "720",
    "1d": "D",
    "1w": "W",
}

_TF_RE = re.compile(r"^\s*(\d+)\s*([smhdw])\s*$", re.IGNORECASE)


class TimeframeError(ValueError):
    """Raised when a timeframe cannot be interpreted."""


def ensure_utc(value: datetime, *, field: str = "datetime") -> datetime:
    """Return ``value`` as a timezone-aware UTC datetime.

    A naive datetime is interpreted as UTC.  This is explicit so that the
    pipeline never silently depends on the host timezone.
    """
    if not isinstance(value, datetime):
        raise TypeError(f"{field} must be a datetime, got {type(value).__name__}")
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def datetime_to_ms(value: datetime, *, field: str = "datetime") -> int:
    return int(ensure_utc(value, field=field).timestamp() * 1000)


def ms_to_datetime(value: int) -> datetime:
    return datetime.fromtimestamp(value / 1000, tz=UTC)


def now_ms() -> int:
    """Current UTC time in epoch milliseconds.  The only clock read in the package."""
    return int(datetime.now(tz=UTC).timestamp() * 1000)


def isoformat_ms(value: int) -> str:
    return ms_to_datetime(value).isoformat().replace("+00:00", "Z")


def normalize_timeframe(timeframe: str) -> str:
    """Canonicalise ``1H`` / ``60m`` / ``1h`` to a key of :data:`TF_MS`."""
    if not isinstance(timeframe, str):
        raise TimeframeError(f"timeframe must be a string, got {type(timeframe).__name__}")
    match = _TF_RE.match(timeframe)
    if not match:
        raise TimeframeError(
            f"unrecognised timeframe {timeframe!r}; expected e.g. 1m, 15m, 1h, 4h, 1d"
        )
    amount, unit = int(match.group(1)), match.group(2).lower()
    unit_ms = {"s": 1_000, "m": 60_000, "h": 3_600_000, "d": 86_400_000, "w": 604_800_000}[
        unit
    ]
    total = amount * unit_ms
    canonical = _MS_TO_TF.get(total)
    if canonical is None:
        raise TimeframeError(
            f"unsupported timeframe {timeframe!r} ({total} ms); supported: {', '.join(TF_MS)}"
        )
    return canonical


def timeframe_ms(timeframe: str) -> int:
    return TF_MS[normalize_timeframe(timeframe)]


def timeframe_delta(timeframe: str) -> timedelta:
    return timedelta(milliseconds=timeframe_ms(timeframe))


def floor_to_timeframe(ms: int, timeframe: str) -> int:
    """Floor a millisecond timestamp onto the UTC epoch-aligned bar grid."""
    step = timeframe_ms(timeframe)
    return (ms // step) * step
