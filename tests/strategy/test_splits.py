"""The sealed test slice is unreachable from Phase 3 by construction."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import pytest

from src.strategy.splits import (
    SLICES,
    TEST,
    TRAIN,
    VALIDATION,
    SealedSliceError,
    assert_not_sealed,
    load_slice,
)

SPLITS_JSON = Path("analysis/phase3-splits.json")


def test_split_json_matches_code() -> None:
    payload = json.loads(SPLITS_JSON.read_text())
    expected = {"train": TRAIN, "validation": VALIDATION, "test": TEST}
    for name, slice_ in expected.items():
        entry = payload["slices"][name]
        assert entry["start"] == slice_.start.isoformat().replace("+00:00", "Z")
        assert entry["end_exclusive"] == slice_.end.isoformat().replace("+00:00", "Z")
        assert entry["sealed"] is slice_.sealed
    assert set(payload["slices"]) == set(SLICES)


def test_test_window_itself_is_refused() -> None:
    with pytest.raises(SealedSliceError, match="sealed test slice"):
        assert_not_sealed(TEST.start, TEST.end)


def test_one_bar_overlap_is_refused() -> None:
    with pytest.raises(SealedSliceError):
        assert_not_sealed(TEST.start - timedelta(hours=1), TEST.start + timedelta(hours=1))


def test_validation_extended_into_test_is_refused() -> None:
    with pytest.raises(SealedSliceError):
        assert_not_sealed(VALIDATION.start, TEST.start + timedelta(hours=1))


def test_validation_ending_exactly_at_test_start_is_allowed() -> None:
    assert_not_sealed(VALIDATION.start, VALIDATION.end)  # must not raise


def test_load_slice_test_raises_before_touching_disk() -> None:
    with pytest.raises(SealedSliceError):
        load_slice("test", "BTCUSDT")


def test_train_and_validation_load_clean_contiguous_data(train_series, validation_series) -> None:
    assert set(train_series) == {"BTCUSDT", "ETHUSDT"}
    import numpy as np

    for series in (*train_series.values(), *validation_series.values()):
        assert series.n > 10_000
        # BarSeries raises on non-contiguous grids; assert it stayed contiguous.
        assert np.all(np.diff(series.open_time_ms) == 3_600_000)
