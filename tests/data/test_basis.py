"""Spot-vs-perp basis series: alignment, sign, 3σ widening, lookahead.

Covers the Phase D1 spec §3.4.  The load-bearing test is the lookahead
regression: a future basis spike must not change any statistic computed with
``as_of`` before the spike, and the same invariant is proven non-vacuous by
running it against a deliberately broken read that filters on *open* time —
the exact failure mode that appears if the loader's close-time bound is
removed (same pattern as ``tests/data/test_lookahead.py``).
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from src.data import (
    BasisError,
    BasisSeries,
    DataNotFoundError,
    align_spot_perp,
    basis_bps,
    basis_summary,
    load_basis,
    read_manifest,
    rolling_sigma,
    to_basis_series,
    widening_events,
)
from src.data.store import bars_path, read_bars
from src.data.timeframes import datetime_to_ms

from conftest import SyntheticClient, make_bar

UTC = timezone.utc
STEP_MS = 3_600_000
HOUR = timedelta(hours=1)

#: A 240-bar offline fixture range: long enough for the 168-bar 7d lag in
#: ``basis_summary`` and its default widening window.
LONG_START = datetime(2026, 10, 1, 0, 0, tzinfo=UTC)
LONG_BARS = 240
LONG_END = LONG_START + LONG_BARS * HOUR
SPIKE_INDEX = 200


def _open_ms(index: int) -> int:
    return datetime_to_ms(LONG_START) + index * STEP_MS


def _synthetic_basis_values(n: int, *, seed: int = 20261110) -> np.ndarray:
    return np.random.default_rng(seed).uniform(-1.0, 1.0, n)


def _bars_from_values(values: np.ndarray, *, base_price: float) -> list:
    opens = [_open_ms(i) for i in range(len(values))]
    return [
        make_bar(open_ms, close=base_price * (1.0 + value / 1e4), high=base_price + 5.0)
        for open_ms, value in zip(opens, values)
    ]


def _series_from_values(values: np.ndarray, *, spot_price: float = 1_000.0) -> BasisSeries:
    spot = _bars_from_values(np.zeros_like(values), base_price=spot_price)
    perp = _bars_from_values(values, base_price=spot_price)
    return to_basis_series(align_spot_perp(spot, perp), symbol="BTCUSDT")


class SpikingPerpClient(SyntheticClient):
    """Linear-leg client whose bar at ``spike_open_ms`` closes 4% above normal.

    The spike lands on a bar that OPENS before ``as_of`` but CLOSES after it,
    so only a loader that dropped the close-time bound can ever see it.
    """

    def __init__(self, spike_open_ms: int, *, factor: float = 1.04, **kwargs) -> None:
        super().__init__(**kwargs)
        self.spike_open_ms = spike_open_ms
        self.factor = factor

    def fetch_ohlcv(self, symbol, timeframe, start_ms, end_ms, *, category="linear"):
        bars = super().fetch_ohlcv(symbol, timeframe, start_ms, end_ms, category=category)
        if category == "linear":
            bars = [
                (
                    replace(bar, close=bar.close * self.factor, high=bar.close * self.factor + 2.0)
                    if bar.open_time_ms == self.spike_open_ms
                    else bar
                )
                for bar in bars
            ]
        return bars


def _build_pair(tmp_path, *, client=None, bars: int = LONG_BARS):
    """Build a spot store and a linear-perp store under ``tmp_path``."""

    def build(category: str, root, active_client):
        from src.data.config import PipelineConfig
        from src.data.pipeline import build_dataset

        config = PipelineConfig(
            start=LONG_START,
            end=LONG_START + bars * HOUR,
            symbols=("BTCUSDT",),
            timeframes=("1h",),
            data_root=root,
            category=category,
            fetch_funding=False,
            gap_policy="reject",
        )
        return build_dataset(config, client=active_client, probe=False)

    spot_client = SyntheticClient(symbols=("BTCUSDT",))
    perp_client = client or SyntheticClient(symbols=("BTCUSDT",))
    build("spot", tmp_path / "spot", spot_client)
    build("linear", tmp_path / "perp", perp_client)
    return tmp_path / "spot", tmp_path / "perp"


def _broken_open_time_bars(root, *, as_of_ms: int, end_ms: int) -> tuple:
    """The classic bug: open-time bound instead of the close-time bound.

    Exists only to prove the regression assertions can fail; mirrors
    ``broken_load_filtering_on_open_time`` in ``tests/data/test_lookahead.py``.
    """
    rows = read_bars(bars_path(root, "bybit", "BTCUSDT", "1h"))
    return tuple(bar for bar in rows if bar.open_time_ms <= as_of_ms and bar.open_time_ms < end_ms)


# ---------------------------------------------------------------------------
# 1. alignment
# ---------------------------------------------------------------------------


def test_alignment_drops_unmatched_bars_and_reports_counts() -> None:
    grid = [i * STEP_MS for i in range(12)]
    spot_hole = {3 * STEP_MS, 4 * STEP_MS}
    perp_hole = {7 * STEP_MS, 8 * STEP_MS}
    spot = [make_bar(open_ms, close=100.0) for open_ms in grid if open_ms not in spot_hole]
    perp = [make_bar(open_ms, close=101.0) for open_ms in grid if open_ms not in perp_hole]

    aligned = align_spot_perp(spot, perp)

    assert len(aligned) == 8
    assert aligned.spot_unmatched == 2
    assert aligned.perp_unmatched == 2
    expected = sorted(set(grid) - spot_hole - perp_hole)
    assert aligned.open_time_ms.tolist() == expected
    # no forward fill: a hole on either side removes the timestamp entirely
    assert set(aligned.open_time_ms.tolist()).isdisjoint(spot_hole | perp_hole)


def test_alignment_refuses_mismatched_close_times() -> None:
    spot = [make_bar(i * STEP_MS, close=100.0) for i in range(4)]
    perp = [
        make_bar(i * 2 * STEP_MS, step_ms=2 * STEP_MS, close=101.0) for i in range(2)
    ]
    with pytest.raises(BasisError, match="not on the same bar grid"):
        align_spot_perp(spot, perp)


def test_alignment_rejects_non_positive_spot_close() -> None:
    opens = [0, STEP_MS]
    spot = [make_bar(open_ms, close=0.0) for open_ms in opens]
    perp = [make_bar(open_ms, close=101.0) for open_ms in opens]
    with pytest.raises(BasisError, match="not finite and positive"):
        align_spot_perp(spot, perp)


# ---------------------------------------------------------------------------
# 2. basis_bps
# ---------------------------------------------------------------------------


def test_basis_sign_convention_perp_above_spot_is_positive() -> None:
    assert basis_bps([100.0], [101.0])[0] == pytest.approx(100.0)
    assert basis_bps([100.0], [99.0])[0] == pytest.approx(-100.0)
    assert basis_bps([100.0], [100.0])[0] == pytest.approx(0.0)

    series = _series_from_values(np.array([100.0]))
    assert series.basis_bps[0] == pytest.approx(100.0)


def test_basis_bps_float64_precision_is_documented_and_sufficient() -> None:
    # 1 bp expressed in prices: relative error <= 2**-52 per operation.
    value = basis_bps([100.0], [100.0 * (1.0 + 1e-4)])[0]
    assert value == pytest.approx(1.0, abs=1e-9)

    with pytest.raises(BasisError, match="finite and > 0"):
        basis_bps([0.0], [101.0])
    with pytest.raises(BasisError, match="shapes differ"):
        basis_bps([100.0, 101.0], [101.0])


# ---------------------------------------------------------------------------
# 3. rolling sigma + widening events
# ---------------------------------------------------------------------------


def test_rolling_sigma_is_trailing_only() -> None:
    values = _synthetic_basis_values(500)
    sigma = rolling_sigma(values, 100)
    assert int(np.isnan(sigma).sum()) == 100
    assert sigma[100] == pytest.approx(values[:100].std(ddof=0))

    mutated = values.copy()
    mutated[300:] += 5.0
    assert np.array_equal(sigma[:201], rolling_sigma(mutated, 100)[:201], equal_nan=True)
    assert not np.array_equal(sigma[300:], rolling_sigma(mutated, 100)[300:])


def test_widening_detector_fires_on_four_sigma_jump_not_stationary_noise() -> None:
    values = _synthetic_basis_values(600)
    window = 100
    stationary = _series_from_values(values)
    assert widening_events(stationary, k=3.0, window=window).tolist() == []

    spiked = values.copy()
    spiked[500] = 4.0 * values.std(ddof=0)
    jumping = _series_from_values(spiked)
    assert widening_events(jumping, k=3.0, window=window).tolist() == [_open_ms(500)]


def test_widening_events_warmup_cannot_fire() -> None:
    values = _synthetic_basis_values(200)
    values[50] = 50.0  # enormous, but inside the warm-up window
    series = _series_from_values(values)
    assert widening_events(series, k=3.0, window=100).tolist() == []


def test_widening_events_requires_series_with_timestamps() -> None:
    with pytest.raises(BasisError, match="timestamps needed"):
        widening_events(_synthetic_basis_values(300))


def test_basis_summary_returns_documented_keys_with_no_nan() -> None:
    series = _series_from_values(_synthetic_basis_values(400))
    summary = basis_summary(series, k=3.0, window=100)

    documented = {
        "symbol",
        "bars",
        "step_ms",
        "first_open",
        "last_close",
        "spot_unmatched",
        "perp_unmatched",
        "mean_bps",
        "sd_bps",
        "p1_bps",
        "p99_bps",
        "min_bps",
        "max_bps",
        "change_1d_sd_bps",
        "change_7d_sd_bps",
        "worst_1d_change_bps",
        "best_1d_change_bps",
        "worst_7d_change_bps",
        "best_7d_change_bps",
        "widening_k",
        "widening_window",
        "widening_events",
        "widening_events_per_year",
    }
    assert set(summary) == documented
    for key, value in summary.items():
        assert isinstance(value, (str, int, float)), key
        if isinstance(value, float):
            assert np.isfinite(value), key
    assert summary["bars"] == 400
    assert summary["symbol"] == "BTCUSDT"


def test_basis_summary_requires_more_bars_than_the_7d_lag() -> None:
    series = _series_from_values(_synthetic_basis_values(100))
    with pytest.raises(BasisError, match="cannot support"):
        basis_summary(series)


# ---------------------------------------------------------------------------
# 4. loader wiring: as_of bound, category guard, checksum separation
# ---------------------------------------------------------------------------


def test_load_basis_honours_the_close_time_as_of_bound(tmp_path) -> None:
    spot_root, perp_root = _build_pair(tmp_path)
    # half an hour INTO the bar that opens at SPIKE_INDEX: it has not closed
    as_of = LONG_START + SPIKE_INDEX * HOUR + timedelta(minutes=30)

    series = load_basis(
        "BTCUSDT",
        "1h",
        LONG_START,
        LONG_END,
        as_of,
        spot_data_root=spot_root,
        perp_data_root=perp_root,
    )

    as_of_ms = datetime_to_ms(as_of)
    assert len(series) == SPIKE_INDEX
    assert series.open_time_ms[-1] == _open_ms(SPIKE_INDEX - 1)
    assert int(series.close_time_ms.max()) <= as_of_ms


def test_load_basis_refuses_category_mix_up(tmp_path) -> None:
    spot_root, perp_root = _build_pair(tmp_path)

    with pytest.raises(DataNotFoundError, match="category='linear', expected 'spot'"):
        load_basis(
            "BTCUSDT",
            "1h",
            LONG_START,
            LONG_END,
            LONG_END,
            spot_data_root=perp_root,
            perp_data_root=perp_root,
        )
    with pytest.raises(DataNotFoundError, match="expected one of"):
        load_basis(
            "BTCUSDT",
            "1h",
            LONG_START,
            LONG_END,
            LONG_END,
            spot_data_root=spot_root,
            perp_data_root=spot_root,
        )


def test_future_spike_is_invisible_at_as_of_and_the_bound_is_load_bearing(tmp_path) -> None:
    """The Phase D1 lookahead regression (spec §3.4 item 4).

    A +4% perp close sits on the bar that opens at ``SPIKE_INDEX`` and closes
    an hour later.  At ``as_of`` half an hour into that bar, every statistic
    must be identical whether or not the spike exists.  The same invariant is
    then run through an open-time-bounded read — the loader with its
    close-time bound removed — and must FAIL there, proving the test is not
    vacuous: remove the bound in ``loader.load`` and the first assertion below
    fails exactly the same way.
    """
    spot_root, perp_root = _build_pair(tmp_path)
    _, spiked_perp_root = _build_pair(
        tmp_path / "spiked", client=SpikingPerpClient(_open_ms(SPIKE_INDEX))
    )
    # half an hour INTO the spike bar: it opened before as_of but has not closed
    as_of = LONG_START + SPIKE_INDEX * HOUR + timedelta(minutes=30)
    as_of_ms = datetime_to_ms(as_of)
    end_ms = datetime_to_ms(LONG_END)

    normal = load_basis(
        "BTCUSDT", "1h", LONG_START, LONG_END, as_of,
        spot_data_root=spot_root, perp_data_root=perp_root,
    )
    spiked = load_basis(
        "BTCUSDT", "1h", LONG_START, LONG_END, as_of,
        spot_data_root=spot_root, perp_data_root=spiked_perp_root,
    )
    summary_normal = basis_summary(normal)
    summary_spiked = basis_summary(spiked)
    assert summary_spiked == summary_normal  # the future spike changed nothing
    assert _open_ms(SPIKE_INDEX) not in spiked.open_time_ms.tolist()

    broken_perp = _broken_open_time_bars(spiked_perp_root, as_of_ms=as_of_ms, end_ms=end_ms)
    assert _open_ms(SPIKE_INDEX) in [bar.open_time_ms for bar in broken_perp]
    broken_series = to_basis_series(
        align_spot_perp(
            _broken_open_time_bars(spot_root, as_of_ms=as_of_ms, end_ms=end_ms), broken_perp
        ),
        symbol="BTCUSDT",
    )
    summary_broken = basis_summary(broken_series)
    assert summary_broken != summary_normal  # the bound removal leaks the spike
    assert summary_broken["bars"] == summary_normal["bars"] + 1


def test_spot_and_perp_partition_checksums_differ(tmp_path) -> None:
    """Guard against the §2 defect: spot partitions must not equal perp ones."""
    spot_root, perp_root = _build_pair(tmp_path)
    entry_path = "schema_version=1/venue=bybit/symbol=BTCUSDT/timeframe=1h/bars.parquet"

    def entry(root):
        for item in read_manifest(root)["files"]:
            if item["path"] == entry_path:
                return item
        raise AssertionError(f"bars partition missing under {root}")

    spot_entry = entry(spot_root)
    perp_entry = entry(perp_root)
    assert spot_entry["sha256_content"] != perp_entry["sha256_content"]
    assert spot_entry["sha256_file"] != perp_entry["sha256_file"]
    assert spot_entry["rows"] == perp_entry["rows"]
