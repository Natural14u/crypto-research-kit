"""Integrity checks must raise, not warn or drop rows."""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.data import FundingRate, IntegrityError, load, validate_bars, validate_funding
from src.data.integrity import validate_time_bounds
from src.data.store import write_bars

from conftest import hour_ms, make_bar


def test_valid_bars_pass() -> None:
    bars = [make_bar(hour_ms(0)), make_bar(hour_ms(1)), make_bar(hour_ms(2))]
    validate_bars(bars, "1h")


@pytest.mark.parametrize(
    ("mutate", "match"),
    [
        (lambda b: replace(b, high=b.open - 1.0), "high=.*< max"),
        (lambda b: replace(b, low=b.close + 1.0), "low=.*> min"),
        (lambda b: replace(b, volume=-1.0), "negative volume"),
        (lambda b: replace(b, close_time_ms=b.open_time_ms + 1), "close_time_ms"),
        (lambda b: replace(b, high=float("nan")), "non-finite"),
    ],
)
def test_bar_invariants_raise(mutate, match) -> None:
    bars = [make_bar(hour_ms(0)), mutate(make_bar(hour_ms(1)))]
    with pytest.raises(IntegrityError, match=match):
        validate_bars(bars, "1h")


def test_duplicate_timestamp_raises() -> None:
    bars = [make_bar(hour_ms(0)), make_bar(hour_ms(0))]
    with pytest.raises(IntegrityError, match="duplicate"):
        validate_bars(bars, "1h")


def test_non_monotonic_timestamp_raises() -> None:
    bars = [make_bar(hour_ms(2)), make_bar(hour_ms(1))]
    with pytest.raises(IntegrityError, match="not strictly increasing"):
        validate_bars(bars, "1h")


def test_off_grid_timestamp_raises() -> None:
    # 00:30 is not on the 1h epoch grid, so it cannot be a 1h bar.
    bars = [make_bar(hour_ms(0)), make_bar(hour_ms(0) + 30 * 60 * 1000)]
    with pytest.raises(IntegrityError, match="not aligned"):
        validate_bars(bars, "1h")


def test_gap_multiple_spacing_is_legal_for_integrity() -> None:
    # 00:00 -> 03:00 is a gap, not an integrity failure; gaps.py reports it.
    bars = [make_bar(hour_ms(0)), make_bar(hour_ms(3))]
    validate_bars(bars, "1h")


def test_non_finite_price_raises() -> None:
    bars = [make_bar(hour_ms(0), high=float("nan"))]
    with pytest.raises(IntegrityError, match="non-finite"):
        validate_bars(bars, "1h")


def test_funding_must_be_strictly_increasing() -> None:
    with pytest.raises(IntegrityError, match="not strictly increasing"):
        validate_funding(
            [FundingRate(hour_ms(1), 0.0001), FundingRate(hour_ms(0), 0.0001)]
        )
    with pytest.raises(IntegrityError, match="duplicate"):
        validate_funding(
            [FundingRate(hour_ms(0), 0.0001), FundingRate(hour_ms(0), 0.0002)]
        )


def test_time_bounds_raise_when_outside_configured_range() -> None:
    bars = [make_bar(hour_ms(0)), make_bar(hour_ms(3))]
    with pytest.raises(IntegrityError, match="outside configured range"):
        validate_time_bounds(bars, start_ms=hour_ms(1), end_ms=hour_ms(4))


def test_load_raises_on_corrupt_stored_partition(build_store) -> None:
    """Integrity checks run on load and surface corrupt on-disk data."""
    config, _ = build_store()
    bad = [make_bar(hour_ms(0)), make_bar(hour_ms(0))]  # duplicate key
    write_bars(config.data_root, config.venue, "BTCUSDT", "1h", bad)

    with pytest.raises(IntegrityError, match="duplicate"):
        load("BTCUSDT", "1h", config.start, config.end, data_root=config.data_root)
