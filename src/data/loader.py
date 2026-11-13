"""The single point-in-time read API: :func:`load`.

LOOKAHEAD GUARANTEE
-------------------
``load()`` filters on the bar's **close time**, never its open time.  A bar
that opened at 00:00 on a 1h timeframe is only readable once 01:00 has been
reached: at 00:30 its high/low/close/volume are still forming, so exposing it
would leak the future.  The regression test in ``tests/data/test_lookahead.py``
fails if that predicate is removed; the report shows it failing against a
deliberately broken loader and passing against this one.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from .config import DEFAULT_DATA_ROOT, DEFAULT_VENUE
from .gaps import detect_gaps
from .integrity import validate_bars, validate_funding
from .schema import SCHEMA_VERSION
from .store import (
    bars_path,
    funding_path,
    read_bars,
    read_funding,
    read_manifest,
    verify_store,
)
from .timeframes import (
    datetime_to_ms,
    ensure_utc,
    ms_to_datetime,
    normalize_timeframe,
    now_ms,
    timeframe_ms,
)
from .types import Bar, FundingRate, MarketData
from .basis import AlignedPair, BasisSeries, align_spot_perp, to_basis_series
from .pipeline import FUNDING_CATEGORIES

#: Default legs of the spot-vs-perp basis.  Spot and perpetual partitions must
#: live in separate roots because partition paths do not encode the market
#: category (see ``_guard_store_category`` in :mod:`src.data.pipeline`).
DEFAULT_SPOT_DATA_ROOT = Path("data/spot")
DEFAULT_PERP_DATA_ROOT = Path("data/history")


class DataNotFoundError(LookupError):
    """The requested symbol/timeframe is not present in the local store."""


def _coerce_datetime(value: datetime | str, *, field: str) -> datetime:
    if isinstance(value, datetime):
        return ensure_utc(value, field=field)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"cannot parse {field} {value!r}: {exc}") from exc
        return ensure_utc(parsed, field=field)
    raise TypeError(f"{field} must be a datetime or ISO-8601 string")


def _visible_range(
    start_ms: int,
    end_ms: int,
    as_of_ms: int,
    step_ms: int,
) -> tuple[int | None, int | None]:
    """Grid-aligned inclusive open-time bounds of bars visible at ``as_of``.

    Only bars whose close time is at or before ``cutoff`` may exist, so the
    last legal open time is ``floor((cutoff - step) / step)``.
    """
    cutoff_ms = min(end_ms, as_of_ms)
    first_open_ms = ((start_ms + step_ms - 1) // step_ms) * step_ms
    if cutoff_ms - step_ms < first_open_ms:
        return None, None
    last_open_ms = ((cutoff_ms - step_ms) // step_ms) * step_ms
    return first_open_ms, last_open_ms


def load(
    symbol: str,
    timeframe: str,
    start: datetime | str,
    end: datetime | str,
    as_of: datetime | str | None = None,
    *,
    venue: str = DEFAULT_VENUE,
    data_root: str | Path = DEFAULT_DATA_ROOT,
    validate: bool = True,
    verify_checksums: bool = False,
) -> MarketData:
    """Load bars + funding for ``symbol`` strictly visible at ``as_of``.

    Parameters
    ----------
    start, end:
        Bar **open-time** window; ``start`` inclusive, ``end`` exclusive.  The
        last included bar closes exactly at ``end``.
    as_of:
        Point-in-time cut-off.  Defaults to the current UTC instant (``now()``
        aware).  No returned bar has ``close_time > as_of``.  Passing an
        explicit historical ``as_of`` is how backtests replay the past safely.

    Returns
    -------
    MarketData
        Frozen typed result with ``bars``, ``funding``, the effective
        ``as_of``, the schema version, and a gap report.  Gaps are *reported*,
        never filled on read.
    """
    canonical_tf = normalize_timeframe(timeframe)
    normalized_symbol = str(symbol).strip().upper()
    start_dt = _coerce_datetime(start, field="start")
    end_dt = _coerce_datetime(end, field="end")
    if end_dt <= start_dt:
        raise ValueError("end must be after start")
    if as_of is None:
        as_of_ms = now_ms()
        as_of_dt = ms_to_datetime(as_of_ms)
    else:
        as_of_dt = _coerce_datetime(as_of, field="as_of")
        as_of_ms = datetime_to_ms(as_of_dt, field="as_of")

    root = Path(data_root)
    manifest = read_manifest(root)
    if manifest.get("venue") != venue:
        raise DataNotFoundError(
            f"store venue={manifest.get('venue')!r}, requested venue={venue!r}"
        )

    bar_file = bars_path(root, venue, normalized_symbol, canonical_tf)
    if not bar_file.exists():
        raise DataNotFoundError(
            f"no bars for venue={venue} symbol={normalized_symbol} "
            f"timeframe={canonical_tf} under {root}"
        )
    if verify_checksums:
        problems = verify_store(root)
        if problems:
            raise DataNotFoundError("store verification failed: " + "; ".join(problems))

    stored_bars = read_bars(bar_file)
    start_ms = datetime_to_ms(start_dt, field="start")
    end_ms = datetime_to_ms(end_dt, field="end")

    # ------------------------------------------------------------------
    # LOOKAHEAD BOUND — filter on CLOSE time, not open time.
    #
    # A bar is visible only if it has finished forming: close_time_ms is the
    # exclusive end of its aggregation window.  Filtering on open_time_ms
    # instead would return the still-forming bar at `as_of` and leak its
    # future high/low/close/volume.  This predicate is load-bearing; the
    # lookahead regression test fails if it is removed.
    # ------------------------------------------------------------------
    cutoff_ms = min(end_ms, as_of_ms)
    visible_bars: tuple[Bar, ...] = tuple(
        bar
        for bar in stored_bars
        if bar.open_time_ms >= start_ms and bar.close_time_ms <= cutoff_ms
    )

    funding_file = funding_path(root, venue, normalized_symbol)
    if funding_file.exists():
        visible_funding: tuple[FundingRate, ...] = tuple(
            row
            for row in read_funding(funding_file)
            if start_ms <= row.funding_time_ms <= cutoff_ms
        )
    else:
        visible_funding = ()

    if validate:
        validate_bars(visible_bars, canonical_tf, context=f"{normalized_symbol}-bars")
        validate_funding(visible_funding, context=f"{normalized_symbol}-funding")

    step_ms = timeframe_ms(canonical_tf)
    expected_first, expected_last = _visible_range(
        start_ms, end_ms, as_of_ms, step_ms
    )
    gap_report = detect_gaps(
        visible_bars,
        canonical_tf,
        expected_first_open_ms=expected_first,
        expected_last_open_ms=expected_last,
    )

    return MarketData(
        symbol=normalized_symbol,
        venue=venue,
        timeframe=canonical_tf,
        start=start_dt,
        end=end_dt,
        as_of=as_of_dt,
        bars=visible_bars,
        funding=visible_funding,
        schema_version=SCHEMA_VERSION,
        gap_report=gap_report,
    )


def load_summary(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """Convenience wrapper for CLIs/tests: ``load(...).to_dict()``."""
    return load(*args, **kwargs).to_dict()


def _require_store_category(root: Path, expected: str, *, label: str) -> None:
    manifest = read_manifest(root)
    actual = manifest.get("category")
    if actual != expected:
        raise DataNotFoundError(
            f"{label} store {root} has category={actual!r}, expected {expected!r}; "
            "refusing to build the basis against the wrong market (a spot/perp "
            "mix-up yields an exactly-zero basis)"
        )


def load_basis(
    symbol: str,
    timeframe: str,
    start: datetime | str,
    end: datetime | str,
    as_of: datetime | str | None = None,
    *,
    venue: str = DEFAULT_VENUE,
    spot_data_root: str | Path = DEFAULT_SPOT_DATA_ROOT,
    perp_data_root: str | Path = DEFAULT_PERP_DATA_ROOT,
    validate: bool = True,
    verify_checksums: bool = False,
) -> BasisSeries:
    """Load the spot-vs-perp basis for ``symbol`` strictly visible at ``as_of``.

    LOOKAHEAD GUARANTEE (same rule as :func:`load`): both legs are read
    through :func:`load`, which filters on bar **close** time against a single
    resolved ``as_of``.  A bar that opened before ``as_of`` but has not closed
    yet is invisible on both legs, so no future spot or perp bar can enter the
    aligned frame and every basis statistic is point-in-time safe.  The
    regression test in ``tests/data/test_basis.py`` fails if that bound is
    removed.

    The spot root must hold ``category: spot`` and the perp root a funding
    category (``linear``/``inverse``); pointing both roots at the same store
    fails closed here rather than producing a silently zero basis.

    The caller owns slice policy: this function does not know about the
    sealed test slice, so research code must bound ``end``/``as_of`` through
    ``src.strategy.splits``.
    """
    normalized_symbol = str(symbol).strip().upper()
    canonical_tf = normalize_timeframe(timeframe)
    spot_root = Path(spot_data_root)
    perp_root = Path(perp_data_root)
    _require_store_category(spot_root, "spot", label="spot")
    perp_category = read_manifest(perp_root).get("category")
    if perp_category not in FUNDING_CATEGORIES:
        raise DataNotFoundError(
            f"perp store {perp_root} has category={perp_category!r}; expected one of "
            f"{list(FUNDING_CATEGORIES)} (funding settles there)"
        )

    if as_of is None:
        as_of_dt = ms_to_datetime(now_ms())
    else:
        as_of_dt = _coerce_datetime(as_of, field="as_of")

    spot = load(
        normalized_symbol,
        canonical_tf,
        start,
        end,
        as_of_dt,
        venue=venue,
        data_root=spot_root,
        validate=validate,
        verify_checksums=verify_checksums,
    )
    perp = load(
        normalized_symbol,
        canonical_tf,
        start,
        end,
        as_of_dt,
        venue=venue,
        data_root=perp_root,
        validate=validate,
        verify_checksums=verify_checksums,
    )
    aligned = align_spot_perp(spot.bars, perp.bars)
    return to_basis_series(aligned, symbol=normalized_symbol)
