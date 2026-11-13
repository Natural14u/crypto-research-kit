"""Purged walk-forward splits over the *validation* slice only.

Spec I1 §C.1 rejected the previous fold scheme because fold 1's validation
window sat inside the original train slice where the parameters were chosen.
This splitter therefore starts every validation window at or after
``VALIDATION.start`` (2024-01-01) and marks every fold ``is_oos=True``.

Purging
-------
``purge_bars = max(embargo_bars, max_holding_bars)``.  The training window ends
``purge_bars`` one-hour bars before ``val_start``, so a training sample whose
label window is the holding period of a trade cannot overlap the validation
window.  The maximum holding period is measured from the candidate's in-sample
trades and recorded in the results JSON; the default 240-bar embargo exceeds the
measured holdings of all three cohort-1 candidates, so the binding purge is 240
bars.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from src.strategy.series import BarSeries
from src.strategy.splits import TRAIN, VALIDATION, assert_not_sealed

STEP_MS = 3_600_000


@dataclass(frozen=True, slots=True)
class WalkForwardSplit:
    fold: int
    train_start: datetime
    train_end: datetime
    val_start: datetime
    val_end: datetime
    embargo_bars: int
    purge_bars: int
    max_holding_bars: int
    is_oos: bool
    label: str

    def to_dict(self) -> dict:
        return {
            "fold": self.fold,
            "train_start": self.train_start.isoformat(),
            "train_end": self.train_end.isoformat(),
            "val_start": self.val_start.isoformat(),
            "val_end": self.val_end.isoformat(),
            "embargo_bars": self.embargo_bars,
            "purge_bars": self.purge_bars,
            "max_holding_bars": self.max_holding_bars,
            "is_oos": self.is_oos,
            "label": self.label,
        }


class PurgedWalkForward:
    """Time-ordered OOS folds carved from the validation slice."""

    def __init__(
        self,
        embargo_bars: int = 240,
        n_folds: int = 4,
        max_holding_bars: int = 0,
    ) -> None:
        if embargo_bars < 240:
            raise ValueError("embargo >= 240 required")
        if n_folds < 4:
            raise ValueError(">=4 folds required")
        if max_holding_bars < 0:
            raise ValueError("max_holding_bars must be non-negative")
        self.embargo_bars = embargo_bars
        self.n_folds = n_folds
        self.max_holding_bars = max_holding_bars
        self.purge_bars = max(embargo_bars, max_holding_bars)

    def splits(self) -> list[WalkForwardSplit]:
        assert_not_sealed(VALIDATION.start, VALIDATION.end)
        total = VALIDATION.end - VALIDATION.start
        fold_len = total / self.n_folds
        out: list[WalkForwardSplit] = []
        for i in range(self.n_folds):
            val_start = VALIDATION.start + fold_len * i
            val_end = VALIDATION.start + fold_len * (i + 1)
            train_start = TRAIN.start
            train_end = val_start - timedelta(hours=self.purge_bars)
            if train_end <= train_start:
                raise ValueError(
                    f"fold {i + 1}: purge {self.purge_bars} bars leaves no training window"
                )
            assert_not_sealed(train_start, val_end)
            if val_start < VALIDATION.start:
                raise AssertionError("OOS fold starts before validation")
            out.append(
                WalkForwardSplit(
                    fold=i + 1,
                    train_start=train_start,
                    train_end=train_end,
                    val_start=val_start,
                    val_end=val_end,
                    embargo_bars=self.embargo_bars,
                    purge_bars=self.purge_bars,
                    max_holding_bars=self.max_holding_bars,
                    is_oos=True,
                    label="out-of-sample (validation slice)",
                )
            )
        return out


def _to_ms(when: datetime) -> int:
    if when.tzinfo is None:
        raise ValueError("timezone-aware datetime required")
    return int(when.timestamp() * 1000)


def slice_series(series: BarSeries, start: datetime, end: datetime) -> BarSeries:
    """Return the bars with ``start <= open_time < end`` without resampling."""
    start_ms = _to_ms(start)
    end_ms = _to_ms(end)
    index = np.flatnonzero(
        (series.open_time_ms >= start_ms) & (series.open_time_ms < end_ms)
    )
    if index.size == 0:
        raise ValueError(f"{series.symbol}: empty slice [{start}, {end})")
    return BarSeries(
        symbol=series.symbol,
        open_time_ms=series.open_time_ms[index],
        open=series.open[index],
        high=series.high[index],
        low=series.low[index],
        close=series.close[index],
        volume=series.volume[index],
        funding_time_ms=series.funding_time_ms,
        funding_rate=series.funding_rate,
    )
