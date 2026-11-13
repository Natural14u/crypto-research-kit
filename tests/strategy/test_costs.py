"""Cost parameters are venue-derived and safely scalable for stress tests."""

from __future__ import annotations

import pytest

from src.strategy.costs import BYBIT_DEFAULTS, BYBIT_MAKER_FEE_BPS, CostModel


def test_bybit_defaults() -> None:
    assert BYBIT_DEFAULTS.fee_bps == 5.5  # taker, non-VIP linear USDT perp
    assert BYBIT_DEFAULTS.slippage_bps == 2.0  # documented research assumption
    assert BYBIT_DEFAULTS.one_way_bps == pytest.approx(7.5)
    assert BYBIT_DEFAULTS.charge_funding is True
    assert BYBIT_MAKER_FEE_BPS == 2.0


def test_scaled_doubles_costs_for_fee_stress() -> None:
    stressed = BYBIT_DEFAULTS.scaled(2.0)
    assert stressed.fee_bps == pytest.approx(11.0)
    assert stressed.slippage_bps == pytest.approx(4.0)
    assert stressed.one_way_rate == pytest.approx(15.0 / 10_000.0)
    assert stressed.charge_funding is True


def test_negative_values_are_rejected() -> None:
    with pytest.raises(ValueError):
        CostModel(fee_bps=-1.0)
    with pytest.raises(ValueError):
        BYBIT_DEFAULTS.scaled(-0.5)
