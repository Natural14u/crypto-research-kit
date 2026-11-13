"""Fixed train / validation / sealed-test split and the sealed-slice guard.

The Phase-3 spec fixes the boundaries; this module is the single source of
truth for them and the only sanctioned way to load bars for research.

Guard semantics
---------------
``assert_not_sealed(start, end)`` raises :class:`SealedSliceError` when the
half-open request window ``[start, end)`` overlaps the sealed test window in
any way.  ``load_slice("test", ...)`` raises unconditionally.  Phase 3 research
code must call :func:`load_slice`; it cannot accidentally read the test slice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from src.data import MarketData, load

UTC_ISO = "%Y-%m-%dT%H:%M:%SZ"


def _dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@dataclass(frozen=True, slots=True)
class Slice:
    """A half-open bar-open-time window used for research."""

    name: str
    start: datetime
    end: datetime  # exclusive
    as_of: datetime
    sealed: bool = False

    def contains(self, when: datetime) -> bool:
        return self.start <= when < self.end

    def overlaps(self, start: datetime, end: datetime) -> bool:
        return start < self.end and end > self.start

    def label(self) -> str:
        return f"{self.name}: [{self.start.isoformat()}, {self.end.isoformat()})"


TRAIN = Slice(
    name="train",
    start=_dt("2021-06-01T00:00:00Z"),
    end=_dt("2024-01-01T00:00:00Z"),
    as_of=_dt("2024-01-01T00:00:00Z"),
)
VALIDATION = Slice(
    name="validation",
    start=_dt("2024-01-01T00:00:00Z"),
    end=_dt("2025-07-01T00:00:00Z"),
    as_of=_dt("2025-07-01T00:00:00Z"),
)
TEST = Slice(
    name="test",
    start=_dt("2025-07-01T00:00:00Z"),
    end=_dt("2026-10-01T00:00:00Z"),
    as_of=_dt("2026-10-01T00:00:00Z"),
    sealed=True,
)
SLICES: dict[str, Slice] = {s.name: s for s in (TRAIN, VALIDATION, TEST)}

DATA_ROOT = Path("data/history")
VENUE = "bybit"
TIMEFRAME = "1h"
SYMBOLS: tuple[str, ...] = ("BTCUSDT", "ETHUSDT")


class SealedSliceError(PermissionError):
    """Raised when research code asks for data that overlaps the sealed test window."""


def assert_not_sealed(start: datetime, end: datetime) -> None:
    """Raise if ``[start, end)`` overlaps the sealed test slice.

    Any overlap — one bar is enough — is a protocol violation.  Validation ends
    exactly where the test begins, so ``end == TEST.start`` is legal.
    """
    if end <= start:
        raise ValueError("end must be after start")
    if TEST.overlaps(start, end):
        raise SealedSliceError(
            "refusing to read the sealed test slice: requested "
            f"[{start.isoformat()}, {end.isoformat()}) overlaps "
            f"[{TEST.start.isoformat()}, {TEST.end.isoformat()}); Phase 4 owns it"
        )


def slice_for(name: str) -> Slice:
    try:
        slice_ = SLICES[name]
    except KeyError as exc:
        raise KeyError(f"unknown slice {name!r}; expected one of {sorted(SLICES)}") from exc
    if slice_.sealed:
        raise SealedSliceError(
            f"slice {name!r} is sealed; Phase 3 must not read or score it"
        )
    return slice_


def load_slice(
    name: str,
    symbol: str,
    *,
    data_root: str | Path = DATA_ROOT,
    venue: str = VENUE,
    timeframe: str = TIMEFRAME,
) -> MarketData:
    """Load one training/validation slice through the Phase-2 point-in-time API.

    ``as_of`` equals the slice end, so the last bar returned closes exactly at
    the boundary and no later bar is visible.
    """
    slice_ = slice_for(name)
    assert_not_sealed(slice_.start, slice_.end)
    return load(
        symbol=symbol,
        timeframe=timeframe,
        start=slice_.start,
        end=slice_.end,
        as_of=slice_.as_of,
        venue=venue,
        data_root=data_root,
    )
