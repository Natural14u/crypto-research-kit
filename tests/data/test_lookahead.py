"""Lookahead regression tests.

These are the load-bearing tests for the whole pipeline.  The core assertion is
non-vacuous: the same helper is run against a deliberately broken loader that
filters on *open* time, and it must fail there.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Sequence

import pytest

from src.data import Bar, load
from src.data.store import bars_path, read_bars

UTC = timezone.utc
START = datetime(2026, 10, 1, 0, 0, tzinfo=UTC)
END = datetime(2026, 10, 1, 6, 0, tzinfo=UTC)


def _as_of_ms(value: datetime) -> int:
    return int(value.timestamp() * 1000)


def assert_no_lookahead(bars: Sequence[Bar], as_of_ms: int) -> None:
    """The invariant a correct loader must satisfy."""
    for bar in bars:
        assert bar.close_time_ms <= as_of_ms, (
            f"LOOKAHEAD: bar open={bar.open_time_ms} closes={bar.close_time_ms} "
            f"after as_of={as_of_ms}"
        )


def broken_load_filtering_on_open_time(config, as_of: datetime) -> tuple[Bar, ...]:
    """The classic bug: open-time bound instead of close-time bound.

    At 02:30 this returns the 02:00 bar, whose close/high/low/volume are not
    known until 03:00.  It exists only to prove the regression test can fail.
    """
    rows = read_bars(bars_path(config.data_root, config.venue, "BTCUSDT", "1h"))
    cutoff = _as_of_ms(as_of)
    return tuple(
        bar
        for bar in rows
        if START.timestamp() * 1000 <= bar.open_time_ms <= cutoff
    )


def test_bar_closing_after_as_of_is_absent(build_store) -> None:
    config, _ = build_store()
    as_of = datetime(2026, 10, 1, 2, 30, tzinfo=UTC)

    data = load("BTCUSDT", "1h", START, END, as_of, data_root=config.data_root)

    assert [bar.open_time.hour for bar in data.bars] == [0, 1]
    assert all(bar.open_time.hour != 2 for bar in data.bars), (
        "the 02:00 bar closes at 03:00 and must not be visible at 02:30"
    )
    assert data.last_close_ms == _as_of_ms(datetime(2026, 10, 1, 2, 0, tzinfo=UTC))
    assert_no_lookahead(data.bars, _as_of_ms(as_of))


def test_bar_closing_exactly_at_as_of_is_visible(build_store) -> None:
    config, _ = build_store()
    as_of = datetime(2026, 10, 1, 3, 0, tzinfo=UTC)

    data = load("BTCUSDT", "1h", START, END, as_of, data_root=config.data_root)

    # 02:00 bar closes exactly at 03:00 and is known at that instant.
    assert [bar.open_time.hour for bar in data.bars] == [0, 1, 2]
    assert data.bars[-1].close_time_ms == _as_of_ms(as_of)
    assert_no_lookahead(data.bars, _as_of_ms(as_of))


def test_one_millisecond_early_excludes_the_forming_bar(build_store) -> None:
    config, _ = build_store()
    just_before = datetime(2026, 10, 1, 2, 59, 59, 999_000, tzinfo=UTC)

    data = load("BTCUSDT", "1h", START, END, just_before, data_root=config.data_root)

    assert [bar.open_time.hour for bar in data.bars] == [0, 1]
    assert_no_lookahead(data.bars, _as_of_ms(just_before))


def test_broken_loader_leaks_and_the_same_assertion_catches_it(build_store) -> None:
    """Proves the regression test is not vacuous.

    ``assert_no_lookahead`` passes for the real loader and fails for the
    open-time loader on the exact same store and as_of.
    """
    config, _ = build_store()
    as_of = datetime(2026, 10, 1, 2, 30, tzinfo=UTC)
    as_of_ms = _as_of_ms(as_of)

    correct = load("BTCUSDT", "1h", START, END, as_of, data_root=config.data_root)
    assert_no_lookahead(correct.bars, as_of_ms)  # passes

    broken = broken_load_filtering_on_open_time(config, as_of)
    assert [bar.open_time.hour for bar in broken][-1] == 2  # leaks the 02:00 bar
    with pytest.raises(AssertionError, match="LOOKAHEAD"):
        assert_no_lookahead(broken, as_of_ms)  # fails exactly as intended


def test_as_of_before_start_returns_empty_but_keeps_shape(build_store) -> None:
    config, _ = build_store()
    data = load(
        "BTCUSDT",
        "1h",
        START,
        END,
        datetime(2026, 9, 30, 23, 0, tzinfo=UTC),
        data_root=config.data_root,
    )
    assert data.bars == ()
    assert data.gap_report.ok
    assert data.schema_version == 1


def test_as_of_after_end_is_clamped_by_end(build_store) -> None:
    config, _ = build_store()
    data = load(
        "BTCUSDT",
        "1h",
        START,
        END,
        datetime(2030, 1, 1, tzinfo=UTC),
        data_root=config.data_root,
    )
    assert len(data.bars) == 6
    assert data.last_close_ms == _as_of_ms(END)
    assert_no_lookahead(data.bars, _as_of_ms(END))


def test_default_as_of_uses_now_and_is_timezone_aware(build_store) -> None:
    config, _ = build_store()
    data = load("BTCUSDT", "1h", START, END, data_root=config.data_root)
    assert data.as_of.tzinfo is not None
    assert data.as_of.utcoffset() is not None
    # The fixture range is in the past relative to any real run date.
    assert len(data.bars) == 6
    assert_no_lookahead(data.bars, _as_of_ms(data.as_of))


def test_as_of_string_is_accepted_and_equivalent(build_store) -> None:
    config, _ = build_store()
    dt = load(
        "BTCUSDT", "1h", START, END, "2026-10-01T02:30:00Z", data_root=config.data_root
    )
    obj = load("BTCUSDT", "1h", START, END, datetime(2026, 10, 1, 2, 30, tzinfo=UTC), data_root=config.data_root)
    assert dt.bars == obj.bars
    assert dt.as_of == obj.as_of
