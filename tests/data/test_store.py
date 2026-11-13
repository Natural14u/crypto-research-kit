"""Storage layout, self-description, checksums and two-run reproducibility."""

from __future__ import annotations

import json
import pytest

from src.data import SCHEMA_VERSION, SchemaVersionError, StoreError, read_manifest, verify_store
from src.data.pipeline import build_dataset, compare_builds
from src.data.store import bars_path, dataset_sha256, write_bars
from conftest import hour_ms, make_bar


def test_partition_layout_and_self_describing_schema(build_store) -> None:
    config, result = build_store()
    expected = (
        config.data_root
        / f"schema_version={SCHEMA_VERSION}"
        / "venue=bybit"
        / "symbol=BTCUSDT"
        / "timeframe=1h"
        / "bars.parquet"
    )
    assert expected.exists()
    assert (
        config.data_root
        / f"schema_version={SCHEMA_VERSION}"
        / "venue=bybit"
        / "symbol=BTCUSDT"
        / "funding"
        / "funding.parquet"
    ).exists()

    schema = json.loads((config.data_root / "schema.json").read_text())
    assert schema["schema_version"] == SCHEMA_VERSION
    assert schema["datasets"]["bars"]["primary_key"] == ["open_time_ms"]
    assert "close_time_ms" in schema["datasets"]["bars"]["columns"]

    manifest = read_manifest(config.data_root)
    assert manifest["schema_version"] == SCHEMA_VERSION
    assert manifest["venue"] == "bybit"
    assert manifest["range"]["start_ms"] == int(config.start.timestamp() * 1000)
    assert manifest["dataset_sha256"] == result.dataset_sha256
    assert {entry["kind"] for entry in manifest["files"]} == {"bars", "funding"}


def test_manifest_has_no_data_outside_configured_range(build_store) -> None:
    config, result = build_store()
    start_ms = int(config.start.timestamp() * 1000)
    end_ms = int(config.end.timestamp() * 1000)
    for entry in result.files:
        assert entry.first_time_ms >= start_ms
        assert entry.last_time_ms <= end_ms


def test_two_builds_are_bit_identical_and_have_identical_checksums(make_config, synthetic_client, tmp_path) -> None:
    start = make_config().start
    end = make_config().end
    left = build_dataset(
        make_config(data_root=tmp_path / "left"),
        client=synthetic_client(),
        probe=False,
    )
    right = build_dataset(
        make_config(data_root=tmp_path / "right"),
        client=synthetic_client(),
        probe=False,
    )
    comparison = compare_builds(left, right)
    assert comparison["identical"] is True
    assert comparison["left_dataset_sha256"] == comparison["right_dataset_sha256"]
    assert comparison["differing_partitions"] == []
    for left_entry, right_entry in zip(
        sorted(left.files, key=lambda e: e.path), sorted(right.files, key=lambda e: e.path)
    ):
        assert left_entry.sha256_file == right_entry.sha256_file
        assert left_entry.sha256_content == right_entry.sha256_content


def test_parquet_writer_is_deterministic(tmp_path) -> None:
    bars = [make_bar(hour_ms(0)), make_bar(hour_ms(1))]
    left = write_bars(tmp_path / "left", "bybit", "BTCUSDT", "1h", bars)
    right = write_bars(tmp_path / "right", "bybit", "BTCUSDT", "1h", bars)
    assert left.sha256_file == right.sha256_file
    assert left.sha256_content == right.sha256_content


def test_verify_store_accepts_clean_store(build_store) -> None:
    config, _ = build_store()
    assert verify_store(config.data_root) == []


def test_verify_store_detects_tampered_file(build_store) -> None:
    config, _ = build_store()
    write_bars(
        config.data_root,
        config.venue,
        "BTCUSDT",
        "1h",
        [make_bar(hour_ms(0), close=777.0)],
    )
    problems = verify_store(config.data_root)
    assert any("checksum mismatch" in problem for problem in problems)


def test_verify_store_detects_missing_file(build_store) -> None:
    config, _ = build_store()
    bars_path(config.data_root, config.venue, "BTCUSDT", "1h").unlink()
    problems = verify_store(config.data_root)
    assert any("missing file" in problem for problem in problems)


def test_missing_manifest_raises(tmp_path) -> None:
    with pytest.raises(StoreError, match="manifest not found"):
        read_manifest(tmp_path)


def test_schema_version_mismatch_raises(build_store) -> None:
    config, _ = build_store()
    manifest_path = config.data_root / "manifest.json"
    payload = json.loads(manifest_path.read_text())
    payload["schema_version"] = SCHEMA_VERSION + 999
    manifest_path.write_text(json.dumps(payload))
    with pytest.raises(SchemaVersionError, match="schema_version"):
        read_manifest(config.data_root)


def test_dataset_checksum_changes_when_data_changes(build_store) -> None:
    config, result = build_store()
    other = write_bars(
        config.data_root, config.venue, "BTCUSDT", "1h", [make_bar(hour_ms(0), close=999.0)]
    )
    assert dataset_sha256([other]) != result.dataset_sha256
