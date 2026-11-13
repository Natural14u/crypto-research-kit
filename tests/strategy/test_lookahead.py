"""Lookahead proof: perturbing future bars must not change past signals.

The invariant helper is run against a deliberately leaking implementation and
must fail there.  Signals at bar ``i`` may use bars ``0..i`` only; execution is
shifted one bar by ``execute_positions``.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.strategy.candidates import CANDIDATES
from src.strategy.series import BarSeries, SignalBundle, execute_positions


def _perturb_after(
    series: BarSeries, cutoff: int, first_future_scale: float | None = None
) -> BarSeries:
    """Rebuild the series with every bar after ``cutoff`` deliberately mangled."""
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


class LookaheadPeek:
    """Broken implementation: uses tomorrow's close to trade today."""

    key = "broken-lookahead"
    defaults: dict[str, float] = {}

    def vectorized(self, series: BarSeries, params=None) -> SignalBundle:
        close = series.close
        target = np.zeros(series.n, dtype=np.int8)
        if series.n > 1:
            target[:-1] = np.sign(close[1:] - close[:-1]).astype(np.int8)
        return SignalBundle(target, {})

    def params(self, params=None) -> dict[str, float]:
        return {}


@pytest.mark.parametrize("candidate", CANDIDATES, ids=lambda c: c.key)
def test_past_signals_are_invariant_to_future_perturbation(candidate, train_series) -> None:
    series = train_series["BTCUSDT"]
    cutoff = 6000  # comfortably past the longest 240-bar slow window
    assert_future_perturbation_invariant(candidate, series, cutoff)

    baseline = candidate.vectorized(series, candidate.defaults).target
    assert np.count_nonzero(baseline[: cutoff + 1]) > 0, "vacuous: no past signals"
    # Non-vacuity: the perturbation really does change signals after the cutoff.
    perturbed = candidate.vectorized(_perturb_after(series, cutoff), candidate.defaults).target
    assert not np.array_equal(baseline[cutoff + 1 :], perturbed[cutoff + 1 :]), (
        "perturbation did not affect any future signal; lookahead test is vacuous"
    )


def test_lookahead_checker_fails_against_a_leaking_implementation(train_series) -> None:
    series = train_series["BTCUSDT"].truncate(6000)
    close = series.close
    # Pick a cutoff where the next bar rises, then force it to halve, so the
    # broken "tomorrow's return" signal provably changes.
    cutoff = next(
        i for i in range(300, series.n - 1) if close[i + 1] > close[i]
    )
    crashed = _perturb_after(series, cutoff, first_future_scale=0.5)
    baseline = LookaheadPeek().vectorized(series).target
    broken = LookaheadPeek().vectorized(crashed).target
    assert baseline[cutoff] != broken[cutoff], "shock did not flip the leaking signal"
    with pytest.raises(AssertionError, match="LOOKAHEAD"):
        assert_future_perturbation_invariant(
            LookaheadPeek(), series, cutoff, first_future_scale=0.5
        )


def test_signal_at_i_is_executed_at_i_plus_one() -> None:
    target = np.array([1, 1, 0, -1, -1, 0], dtype=np.int8)
    assert np.array_equal(execute_positions(target), np.array([0, 1, 1, 0, -1, -1]))
    assert execute_positions(target)[0] == 0
