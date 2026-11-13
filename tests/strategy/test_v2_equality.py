"""Hard requirement: v2 vectorized and bar-by-bar implementations emit identical signals."""

from __future__ import annotations

import numpy as np
import pytest

from src.strategy.candidates.v2 import CANDIDATES_V2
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


@pytest.mark.parametrize("candidate", CANDIDATES_V2, ids=lambda c: c.key)
@pytest.mark.parametrize("symbol", ["BTCUSDT", "ETHUSDT"])
def test_vectorized_matches_bar_by_bar_on_real_train_data_v2(
    candidate, symbol, train_series
) -> None:
    series = train_series[symbol]
    vectorized = candidate.vectorized(series, candidate.defaults)
    barwise = candidate.bar_by_bar(series, candidate.defaults)
    assert_signals_identical(vectorized, barwise, label=f"{candidate.key}/{symbol}")
    assert np.count_nonzero(vectorized.target) > 0, "signals are vacuous (all flat)"
