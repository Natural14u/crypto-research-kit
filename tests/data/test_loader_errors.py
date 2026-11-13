"""Loader guard rails: missing data and corrupt stores fail loudly."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from src.data import DataNotFoundError, SchemaVersionError, load
from src.data.store import write_bars

from conftest import hour_ms, make_bar

UTC = timezone.utc


def test_missing_symbol_raises(build_store) -> None:
    config, _ = build_store()
    with pytest.raises(DataNotFoundError, match="no bars for"):
        load("SOLUSDT", "1h", config.start, config.end, data_root=config.data_root)


def test_wrong_venue_raises(build_store) -> None:
    config, _ = build_store()
    with pytest.raises(DataNotFoundError, match="store venue"):
        load("BTCUSDT", "1h", config.start, config.end, venue="binance", data_root=config.data_root)


def test_end_before_start_raises(build_store) -> None:
    config, _ = build_store()
    with pytest.raises(ValueError, match="end must be after start"):
        load("BTCUSDT", "1h", config.end, config.start, data_root=config.data_root)


def test_verify_checksums_flag_detects_tamper(build_store) -> None:
    config, _ = build_store()
    write_bars(
        config.data_root,
        config.venue,
        "BTCUSDT",
        "1h",
        [make_bar(hour_ms(0), close=777.0)],
    )
    with pytest.raises(DataNotFoundError, match="verification failed"):
        load(
            "BTCUSDT",
            "1h",
            config.start,
            config.end,
            data_root=config.data_root,
            verify_checksums=True,
        )


def test_schema_mismatch_raises_on_load(build_store) -> None:
    config, _ = build_store()
    manifest_path = config.data_root / "manifest.json"
    payload = json.loads(manifest_path.read_text())
    payload["schema_version"] = 999
    manifest_path.write_text(json.dumps(payload))
    with pytest.raises(SchemaVersionError):
        load("BTCUSDT", "1h", config.start, config.end, data_root=config.data_root)


def test_funding_respects_as_of(build_store) -> None:
    start = datetime(2026, 10, 1, 0, 0, tzinfo=UTC)
    end = datetime(2026, 10, 2, 0, 0, tzinfo=UTC)
    config, _ = build_store(start=start, end=end)

    early = load(
        "BTCUSDT",
        "1h",
        start,
        end,
        datetime(2026, 10, 1, 9, 0, tzinfo=UTC),
        data_root=config.data_root,
    )
    assert [row.funding_time.hour for row in early.funding] == [0, 8]

    late = load(
        "BTCUSDT",
        "1h",
        start,
        end,
        datetime(2026, 10, 1, 17, 0, tzinfo=UTC),
        data_root=config.data_root,
    )
    assert [row.funding_time.hour for row in late.funding] == [0, 8, 16]
    cutoff = datetime(2026, 10, 1, 9, 0, tzinfo=UTC)
    assert all(row.funding_time <= cutoff for row in early.funding)
