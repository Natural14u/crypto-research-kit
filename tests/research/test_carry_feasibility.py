"""Invariant tests for the GATE-3' feasibility simulator.

These are the two checks the directive makes non-negotiable before any engine
work: the funding cash-flow identity and the delta-neutral balance.  They run
against the research simulator (``research.carry_feasibility``), which is the
code that produced the GATE-3' verdict.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from research.carry_feasibility import (
    CAPITAL_MULT,
    DAY_MS,
    HOUR_MS,
    SymbolData,
    evaluate,
    simulate_symbol,
)

NOTIONAL = 1_000_000.0
N_BARS = 200


def make_data(spot: np.ndarray, perp: np.ndarray, rates: dict[int, float] | None = None) -> SymbolData:
    """Build a SymbolData on a clean hourly grid.

    ``rates`` maps bar index -> funding rate settled at that bar's close.
    """
    open_ms = np.arange(N_BARS, dtype=np.int64) * HOUR_MS
    close_ms = open_ms + HOUR_MS
    funding_idx = sorted((rates or {}).keys())
    funding_ms = close_ms[funding_idx].astype(np.int64) if funding_idx else np.asarray([], dtype=np.int64)
    funding_rate = np.asarray([rates[i] for i in funding_idx], dtype=np.float64)
    basis = (perp / spot - 1.0) * 1e4
    return SymbolData(
        symbol="TESTUSDT",
        open_ms=open_ms,
        close_ms=close_ms,
        spot_close=np.asarray(spot, dtype=np.float64),
        perp_close=np.asarray(perp, dtype=np.float64),
        funding_ms=funding_ms,
        funding_rate=funding_rate,
        basis_bps=basis,
        basis_sigma=np.zeros_like(basis),
        basis_event=np.zeros(basis.size, dtype=bool),
    )


def test_funding_payment_equals_size_times_mark_times_rate() -> None:
    """Funding cash-flow identity: payment = position size x mark x rate."""
    spot = np.full(N_BARS, 100.0)
    perp = np.full(N_BARS, 100.0)
    rate = 0.0001  # 1 bp per 8h settlement
    settlements = {i: rate for i in range(8, N_BARS - 1, 8)}
    data = make_data(spot, perp, settlements)

    trips, _, _ = simulate_symbol(data, "A", notional=NOTIONAL)
    assert len(trips) == 1
    trip = trips[0]

    # Policy A enters at bar 0's close and holds to the final bar; every
    # settlement strictly after entry is credited.
    qty_perp = NOTIONAL / 100.0
    expected = sum(rate * qty_perp * 100.0 for i in settlements if i < N_BARS - 1)
    assert trip.carry_usd == pytest.approx(expected, rel=1e-12)
    # The identity, written the way the directive states it.
    per_settlement = rate * qty_perp * 100.0
    assert per_settlement == pytest.approx(NOTIONAL * rate)


def test_delta_neutral_hedge_offsets_a_price_move() -> None:
    """Long spot + short perp must be flat in delta when the basis is constant."""
    base = 100.0
    spot = base * (1.0 + 0.10 * np.arange(N_BARS) / (N_BARS - 1))  # +10% over the path
    perp = spot * 1.001  # constant +10.1 bps basis, no basis PnL by construction
    data = make_data(spot, perp)

    trips, _, _ = simulate_symbol(data, "A", notional=NOTIONAL)
    assert len(trips) == 1
    trip = trips[0]

    # Spot gain and perp loss cancel; only the tiny entry/exit execution leaves
    # a residual, and basis PnL is zero to floating-point noise.
    assert abs(trip.basis_usd) < NOTIONAL * 1e-9
    assert trip.total_usd == pytest.approx(-trip.fees_usd, abs=NOTIONAL * 1e-9)


def test_fees_are_the_full_round_trip_in_bps() -> None:
    spot = np.full(N_BARS, 100.0)
    perp = np.full(N_BARS, 100.0)
    data = make_data(spot, perp)

    trips, _, _ = simulate_symbol(data, "A", notional=NOTIONAL, round_trip_bps=43.0)
    assert trips[0].fees_usd == pytest.approx(NOTIONAL * 43.0 / 1e4)


def test_decomposition_sums_to_total_for_every_trip() -> None:
    rng = np.random.default_rng(7)
    spot = 100.0 * np.exp(np.cumsum(rng.normal(0, 0.002, N_BARS)))
    perp = spot * (1.0 + rng.normal(0, 0.0002, N_BARS))
    settlements = {i: rng.normal(0, 0.0001) for i in range(8, N_BARS - 1, 8)}
    data = make_data(spot, perp, settlements)

    trips, equity, times = simulate_symbol(data, "B", notional=NOTIONAL)
    for t in trips:
        assert t.carry_usd + t.basis_usd - t.fees_usd == pytest.approx(t.total_usd, abs=1e-6)

    metrics = evaluate("B", "TESTUSDT", trips, equity, times, NOTIONAL * CAPITAL_MULT)
    d = metrics["decomposition"]
    assert d["carry_usd"] + d["basis_usd"] - d["fees_usd"] == pytest.approx(d["total_usd"], abs=1e-6)
    assert d["total_usd"] == pytest.approx(d["sum_check_usd"], abs=1e-6)
    # Final equity must equal capital plus the sum of trade PnLs.
    assert equity[-1] - NOTIONAL * CAPITAL_MULT == pytest.approx(d["total_usd"], abs=1e-6)


def test_no_lookahead_in_trailing_funding() -> None:
    """A future funding spike must not change any statistic computed before it."""
    from research.carry_feasibility import trailing_funding_ann_vec

    rates = np.full(30, 0.0001)
    funding_ms = (np.arange(30, dtype=np.int64) + 1) * 8 * HOUR_MS
    close_ms = np.arange(0, 400, dtype=np.int64) * HOUR_MS + HOUR_MS

    base = trailing_funding_ann_vec(funding_ms, rates, close_ms)
    spiked = rates.copy()
    spiked[-1] = 1.0  # absurd future spike
    with_spike = trailing_funding_ann_vec(funding_ms, spiked, close_ms)

    cut = 200
    assert np.allclose(base[:cut], with_spike[:cut], equal_nan=True)
