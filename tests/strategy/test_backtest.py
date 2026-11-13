"""Backtest mechanics: one-bar execution shift, costs, funding signing."""

from __future__ import annotations

import numpy as np
import pytest

from src.strategy.backtest import funding_by_bar, run_backtest
from src.strategy.costs import CostModel
from src.strategy.series import BarSeries, SignalBundle, execute_positions

STEP_MS = 3_600_000
START_MS = 1_609_459_200_000  # 2021-01-01T00:00:00Z


def synthetic_series(
    close: np.ndarray,
    *,
    funding_time_ms: np.ndarray | None = None,
    funding_rate: np.ndarray | None = None,
) -> BarSeries:
    close = np.asarray(close, dtype=np.float64)
    n = close.shape[0]
    return BarSeries(
        symbol="TESTUSDT",
        open_time_ms=START_MS + np.arange(n, dtype=np.int64) * STEP_MS,
        open=close.copy(),
        high=close * 1.001,
        low=close * 0.999,
        close=close.copy(),
        volume=np.full(n, 10.0),
        funding_time_ms=(
            np.zeros(0, dtype=np.int64)
            if funding_time_ms is None
            else np.asarray(funding_time_ms, dtype=np.int64)
        ),
        funding_rate=(
            np.zeros(0, dtype=np.float64)
            if funding_rate is None
            else np.asarray(funding_rate, dtype=np.float64)
        ),
    )


def test_execution_is_shifted_by_one_bar() -> None:
    target = np.array([1, 1, 0, -1, -1, 0, 1], dtype=np.int8)
    position = execute_positions(target)
    assert position[0] == 0.0
    assert np.array_equal(position[1:], target[:-1])


def test_zero_cost_long_holds_price_return() -> None:
    close = np.array([100.0, 101.0, 102.0, 110.0, 121.0])
    series = synthetic_series(close)
    bundle = SignalBundle(np.ones(close.shape[0], dtype=np.int8))
    free = CostModel(fee_bps=0.0, slippage_bps=0.0, charge_funding=False)
    result = run_backtest(series, bundle, free)
    # Long is entered at bar 1 (after the bar-0 signal), so equity follows close[1:].
    # Entered at the open of bar 1 (= close of bar 0), so the whole rise is captured.
    assert result.metrics.final_equity == pytest.approx(close[-1] / close[0])
    assert result.metrics.trades == 1
    assert result.trade_returns[0] == pytest.approx(close[-1] / close[0] - 1.0)


def test_costs_reduce_equity_and_trade_returns() -> None:
    close = np.full(30, 100.0)
    series = synthetic_series(close)
    bundle = SignalBundle(np.ones(close.shape[0], dtype=np.int8))
    free = CostModel(fee_bps=0.0, slippage_bps=0.0, charge_funding=False)
    costed = CostModel(fee_bps=5.5, slippage_bps=2.0, charge_funding=False)
    free_result = run_backtest(series, bundle, free)
    costed_result = run_backtest(series, bundle, costed)
    assert costed_result.metrics.final_equity < free_result.metrics.final_equity
    one_way = costed.one_way_rate
    assert costed_result.trade_returns[0] == pytest.approx(
        (1.0 - one_way) ** 2 - 1.0, rel=0.0, abs=1e-12
    )


def test_funding_is_paid_by_long_and_received_by_short() -> None:
    close = np.full(20, 100.0)
    funding_ms = np.array([START_MS + 10 * STEP_MS], dtype=np.int64)  # bar close time
    series = synthetic_series(close, funding_time_ms=funding_ms,
                              funding_rate=np.array([0.001]))
    free = CostModel(fee_bps=0.0, slippage_bps=0.0, charge_funding=True)
    long_bundle = SignalBundle(np.ones(close.shape[0], dtype=np.int8))
    short_bundle = SignalBundle(-np.ones(close.shape[0], dtype=np.int8))

    assert funding_by_bar(series)[9] == pytest.approx(0.001)  # charged to bar 09:00
    long_result = run_backtest(series, long_bundle, free)
    short_result = run_backtest(series, short_bundle, free)
    assert long_result.metrics.final_equity == pytest.approx(0.999)
    assert short_result.metrics.final_equity == pytest.approx(1.001)
    assert long_result.metrics.funding_paid == pytest.approx(0.001)
    assert short_result.metrics.funding_paid == pytest.approx(-0.001)


def test_flat_signal_has_no_trades() -> None:
    series = synthetic_series(np.full(10, 100.0))
    result = run_backtest(series, SignalBundle(np.zeros(10, dtype=np.int8)),
                          CostModel(fee_bps=0.0, slippage_bps=0.0, charge_funding=False))
    assert result.metrics.trades == 0
    assert result.metrics.win_rate == 0.0
    assert result.metrics.final_equity == pytest.approx(1.0)


def test_position_flip_creates_two_trades() -> None:
    series = synthetic_series(np.full(12, 100.0))
    target = np.zeros(12, dtype=np.int8)
    target[0:4] = 1
    target[4:8] = -1
    result = run_backtest(series, SignalBundle(target),
                          CostModel(fee_bps=0.0, slippage_bps=0.0, charge_funding=False))
    assert result.metrics.trades == 2
    assert np.allclose(result.trade_returns, 0.0)
