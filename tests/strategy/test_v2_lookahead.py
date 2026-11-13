"""Lookahead proof for v2 candidates."""

from __future__ import annotations

import numpy as np
import pytest

from src.strategy.candidates.v2 import CANDIDATES_V2
from src.strategy.series import BarSeries, SignalBundle


def _perturb_after(
    series: BarSeries, cutoff: int, first_future_scale: float | None = None
) -> BarSeries:
    index = np.arange(series.n, dtype=np.float64)
    future = np.arange(series.n) > cutoff
    ramp = 1.5 + 0.1 * np.sin(index / 7.0) + 0.001 * index
    if first_future_scale is not None and cutoff + 1 < series.n:
        ramp[cutoff + 1] = first_future_scale
    scale = np.where(future, ramp, 1.0)
    high_scale = np.where(future, ramp * 1.02, 1.0)
    low_scale = np.where(future, ramp * 0.98, 1.0)
    return BarSeries(
        symbol=series.symbol,
        open_time_ms=series.open_time_ms.copy(),
        open=series.open * scale,
        high=series.high * high_scale,
        low=series.low * low_scale,
        close=series.close * scale,
        volume=np.where(future, series.volume * 3.0, series.volume),
        funding_time_ms=series.funding_time_ms.copy(),
        funding_rate=series.funding_rate.copy(),
    )


def assert_future_perturbation_invariant(
    candidate, series: BarSeries, cutoff: int, first_future_scale: float | None = None
) -> None:
    baseline = candidate.vectorized(series, candidate.defaults)
    perturbed = candidate.vectorized(
        _perturb_after(series, cutoff, first_future_scale), candidate.defaults
    )
    past = slice(0, cutoff + 1)
    if not np.array_equal(baseline.target[past], perturbed.target[past]):
        mismatch = np.flatnonzero(baseline.target[past] != perturbed.target[past])
        raise AssertionError(
            f"LOOKAHEAD: {candidate.key} past target changes at bar "
            f"{int(mismatch[0])} when bars after {cutoff} are perturbed"
        )
    for key in baseline.families:
        if not np.array_equal(baseline.families[key][past], perturbed.families[key][past]):
            raise AssertionError(
                f"LOOKAHEAD: {candidate.key} family {key!r} changes before the cutoff"
            )


@pytest.mark.parametrize("candidate", CANDIDATES_V2, ids=lambda c: c.key)
def test_past_signals_are_invariant_to_future_perturbation_v2(candidate, train_series) -> None:
    series = train_series["BTCUSDT"]
    cutoff = 6000
    assert_future_perturbation_invariant(candidate, series, cutoff)
    baseline = candidate.vectorized(series, candidate.defaults).target
    assert np.count_nonzero(baseline[: cutoff + 1]) > 0, "vacuous: no past signals"
    perturbed = candidate.vectorized(_perturb_after(series, cutoff), candidate.defaults).target
    assert not np.array_equal(baseline[cutoff + 1 :], perturbed[cutoff + 1 :]), (
        "perturbation did not affect any future signal; lookahead test is vacuous"
    )
