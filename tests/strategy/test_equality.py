"""Hard requirement: vectorized and bar-by-bar implementations emit identical signals.

The equality checker is itself tested against a deliberately disagreeing
implementation, so a green suite is evidence rather than decoration.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.strategy.candidates import CANDIDATES, TrendBreakout
from src.strategy.series import BarSeries, SignalBundle


def assert_signals_identical(
    vectorized: SignalBundle, barwise: SignalBundle, *, label: str
) -> None:
    if not np.array_equal(vectorized.target, barwise.target):
        mismatch = np.flatnonzero(vectorized.target != barwise.target)
        first = int(mismatch[0])
        raise AssertionError(
            f"EQUALITY FAILURE [{label}]: {mismatch.size} bars disagree; first at "
            f"{first}: vectorized={vectorized.target[first]} barwise={barwise.target[first]}"
        )
    for key in vectorized.families:
        if not np.array_equal(
            np.asarray(vectorized.families[key]), np.asarray(barwise.families[key])
        ):
            mismatch = np.flatnonzero(
                np.asarray(vectorized.families[key]) != np.asarray(barwise.families[key])
            )
            raise AssertionError(
                f"EQUALITY FAILURE [{label}]: family {key!r} disagrees at {int(mismatch[0])}"
            )


@pytest.mark.parametrize("candidate", CANDIDATES, ids=lambda c: c.key)
@pytest.mark.parametrize("symbol", ["BTCUSDT", "ETHUSDT"])
def test_vectorized_matches_bar_by_bar_on_real_train_data(
    candidate, symbol, train_series
) -> None:
    series = train_series[symbol]
    vectorized = candidate.vectorized(series, candidate.defaults)
    barwise = candidate.bar_by_bar(series, candidate.defaults)
    assert_signals_identical(vectorized, barwise, label=f"{candidate.key}/{symbol}")
    assert np.count_nonzero(vectorized.target) > 0, "signals are vacuous (all flat)"


def test_equality_test_fails_when_implementations_disagree(train_series) -> None:
    """Demonstrate the checker failing against a broken bar-by-bar variant."""
    series = train_series["BTCUSDT"].truncate(6000)
    candidate = TrendBreakout()
    vectorized = candidate.vectorized(series, candidate.defaults)

    class BrokenBarwise(TrendBreakout):
        def bar_by_bar(self, series: BarSeries, params=None) -> SignalBundle:
            # Off-by-one indicator window: a plausible, silent divergence.
            wrong = dict(self.params(params))
            wrong["donchian_n"] = wrong["donchian_n"] + 1
            return super().bar_by_bar(series, wrong)

    with pytest.raises(AssertionError, match="EQUALITY FAILURE"):
        assert_signals_identical(
            vectorized,
            BrokenBarwise().bar_by_bar(series, candidate.defaults),
            label="broken-barwise",
        )


def test_equality_test_fails_on_a_single_flipped_signal(train_series) -> None:
    series = train_series["BTCUSDT"].truncate(6000)
    candidate = CANDIDATES[0]
    vectorized = candidate.vectorized(series, candidate.defaults)
    barwise = candidate.bar_by_bar(series, candidate.defaults)

    broken_target = barwise.target.copy()
    index = int(np.flatnonzero(broken_target != 0)[0])
    broken_target[index] *= -1
    broken = SignalBundle(broken_target, barwise.families)

    with pytest.raises(AssertionError, match="EQUALITY FAILURE"):
        assert_signals_identical(vectorized, broken, label="one-flip")
