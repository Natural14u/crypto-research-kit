"""Gap detection and the reject-by-default fill policy."""

from __future__ import annotations

import logging

import pytest

from src.data import GapDetectedError, GapPolicy, apply_gap_policy, detect_gaps
from conftest import hour_ms, make_bar


def _bars_with_interior_gap():
    return [
        make_bar(hour_ms(0), close=101.0),
        make_bar(hour_ms(1), close=102.0),
        make_bar(hour_ms(3), close=104.0),
        make_bar(hour_ms(4), close=105.0),
    ]


def test_detects_interior_gap_and_reports_boundaries() -> None:
    report = detect_gaps(_bars_with_interior_gap(), "1h", expected_first_open_ms=hour_ms(0), expected_last_open_ms=hour_ms(4))
    assert report.ok is False
    assert report.missing_bars == 1
    assert report.expected_bars == 5
    gap = report.gaps[0]
    assert gap.first_missing_open_ms == hour_ms(2)
    assert gap.last_missing_open_ms == hour_ms(2)
    assert gap.previous_observed_open_ms == hour_ms(1)
    assert gap.next_observed_open_ms == hour_ms(3)


def test_detects_leading_and_trailing_gaps_against_expected_range() -> None:
    bars = [make_bar(hour_ms(1)), make_bar(hour_ms(2))]
    report = detect_gaps(
        bars,
        "1h",
        expected_first_open_ms=hour_ms(0),
        expected_last_open_ms=hour_ms(4),
    )
    assert report.missing_bars == 3
    assert [gap.missing_bars for gap in report.gaps] == [1, 2]
    assert report.gaps[0].first_missing_open_ms == hour_ms(0)
    assert report.gaps[1].first_missing_open_ms == hour_ms(3)


def test_two_separated_gaps_are_two_entries() -> None:
    bars = [make_bar(hour_ms(0)), make_bar(hour_ms(2)), make_bar(hour_ms(4))]
    report = detect_gaps(bars, "1h", expected_first_open_ms=hour_ms(0), expected_last_open_ms=hour_ms(4))
    assert report.missing_bars == 2
    assert [gap.first_missing_open_ms for gap in report.gaps] == [hour_ms(1), hour_ms(3)]


def test_empty_range_is_a_gap() -> None:
    report = detect_gaps([], "1h", expected_first_open_ms=hour_ms(0), expected_last_open_ms=hour_ms(2))
    assert report.missing_bars == 3
    assert report.observed_bars == 0


def test_reject_is_the_default_and_raises(caplog) -> None:
    report = detect_gaps(_bars_with_interior_gap(), "1h")
    with caplog.at_level(logging.WARNING):
        with pytest.raises(GapDetectedError, match="policy=reject"):
            apply_gap_policy(_bars_with_interior_gap(), report, policy="reject")


def test_report_policy_returns_unfilled_data_and_logs(caplog) -> None:
    bars = _bars_with_interior_gap()
    report = detect_gaps(bars, "1h")
    with caplog.at_level(logging.WARNING):
        result = apply_gap_policy(bars, report, policy=GapPolicy.REPORT)
    assert result == tuple(bars)
    assert len(result) == 4
    assert all(not bar.synthetic for bar in result)
    assert any("UNFILLED" in record.message for record in caplog.records)


def test_ffill_is_opt_in_marks_rows_and_logs(caplog) -> None:
    bars = _bars_with_interior_gap()
    report = detect_gaps(bars, "1h")
    with caplog.at_level(logging.WARNING):
        result = apply_gap_policy(bars, report, policy="ffill")
    assert len(result) == 5
    synthetic = [bar for bar in result if bar.synthetic]
    assert len(synthetic) == 1
    assert synthetic[0].open_time_ms == hour_ms(2)
    assert synthetic[0].open == synthetic[0].high == synthetic[0].low == synthetic[0].close
    assert synthetic[0].volume == 0.0
    assert any("EXPLICITLY ENABLED" in record.message for record in caplog.records)


def test_ffill_refuses_leading_gap_without_a_previous_close() -> None:
    bars = [make_bar(hour_ms(1)), make_bar(hour_ms(2))]
    report = detect_gaps(
        bars, "1h", expected_first_open_ms=hour_ms(0), expected_last_open_ms=hour_ms(2)
    )
    with pytest.raises(GapDetectedError, match="cannot fill leading gap"):
        apply_gap_policy(bars, report, policy="ffill")


def test_default_build_rejects_a_gap(build_store) -> None:
    with pytest.raises(GapDetectedError, match="policy=reject"):
        build_store(skip_opens=(hour_ms(2),))


def test_build_report_policy_stores_unfilled_bars_and_records_gap(build_store) -> None:
    config, result = build_store(skip_opens=(hour_ms(2),), gap_policy="report")
    key = "BTCUSDT:1h"
    assert result.row_counts[key] == 5
    assert result.gaps[key]["missing_bars"] == 1
    assert result.gaps[key]["ok"] is False


def test_build_ffill_policy_persists_synthetic_bar(build_store) -> None:
    config, result = build_store(skip_opens=(hour_ms(2),), gap_policy="ffill")
    from src.data.store import bars_path, read_bars

    rows = read_bars(bars_path(config.data_root, config.venue, "BTCUSDT", "1h"))
    assert len(rows) == 6
    assert [row.synthetic for row in rows] == [False, False, True, False, False, False]
