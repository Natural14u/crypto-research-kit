"""Category plumbing: a spot build must never silently write perpetual data.

Regression for the defect found on 2026-11-10: ``build_dataset`` called the venue
client without ``category=``, so ``--category spot`` produced partitions that were
byte-identical to the linear-perp build while the manifest claimed ``category:
spot``.  These tests fail on the old code in three different ways: the client never
sees the category, the two builds hash the same, and a spot+funding build does not
fail closed.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pytest

from src.data.config import PipelineConfig
from src.data.pipeline import BuildError, build_dataset

from conftest import UTC_END, UTC_START, SyntheticClient

BARS = "schema_version=1/venue=bybit/symbol=BTCUSDT/timeframe=1h/bars.parquet"


class RecordingClient(SyntheticClient):
    """Records the category each venue call receives."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.ohlcv_categories: list[str] = []
        self.funding_categories: list[str] = []

    def fetch_ohlcv(
        self, symbol: str, timeframe: str, start_ms: int, end_ms: int, *, category: str = "linear"
    ):
        self.ohlcv_categories.append(category)
        return super().fetch_ohlcv(
            symbol, timeframe, start_ms, end_ms, category=category
        )

    def fetch_funding(self, symbol: str, start_ms: int, end_ms: int, *, category: str = "linear"):
        self.funding_categories.append(category)
        return super().fetch_funding(symbol, start_ms, end_ms, category=category)


def _config(root: Path, category: str, *, fetch_funding: bool) -> PipelineConfig:
    return PipelineConfig(
        start=UTC_START,
        end=UTC_END,
        symbols=("BTCUSDT",),
        timeframes=("1h",),
        data_root=root,
        category=category,
        fetch_funding=fetch_funding,
        gap_policy="reject",
    )


def _closes(root: Path) -> list[float]:
    con = duckdb.connect()
    try:
        rows = con.execute(
            f"select close from read_parquet('{root / BARS}') order by open_time_ms"
        ).fetchall()
    finally:
        con.close()
    return [row[0] for row in rows]


def test_category_is_forwarded_to_the_venue_client(tmp_path: Path) -> None:
    client = RecordingClient()
    build_dataset(
        _config(tmp_path / "spot", "spot", fetch_funding=False), client=client, probe=False
    )
    assert client.ohlcv_categories == ["spot"]
    assert client.funding_categories == []


def test_perpetual_build_still_requests_its_own_category(tmp_path: Path) -> None:
    client = RecordingClient()
    build_dataset(
        _config(tmp_path / "perp", "linear", fetch_funding=True), client=client, probe=False
    )
    assert client.ohlcv_categories == ["linear"]
    assert client.funding_categories == ["linear"]


def test_spot_and_linear_partitions_are_not_identical(tmp_path: Path) -> None:
    linear = build_dataset(
        _config(tmp_path / "linear", "linear", fetch_funding=False),
        client=SyntheticClient(),
        probe=False,
    )
    spot = build_dataset(
        _config(tmp_path / "spot", "spot", fetch_funding=False),
        client=SyntheticClient(),
        probe=False,
    )
    assert linear.dataset_sha256 != spot.dataset_sha256
    linear_closes = _closes(tmp_path / "linear")
    spot_closes = _closes(tmp_path / "spot")
    assert linear_closes != spot_closes
    assert spot_closes[0] - linear_closes[0] == pytest.approx(1_000.0)


def test_provenance_records_the_real_category(tmp_path: Path) -> None:
    build_dataset(
        _config(tmp_path / "spot", "spot", fetch_funding=False),
        client=SyntheticClient(),
        probe=False,
    )
    manifest = json.loads((tmp_path / "spot" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["category"] == "spot"
    assert manifest["provenance"]["source"] == "Bybit v5 public REST (spot)"


def test_spot_build_with_funding_fails_closed(tmp_path: Path) -> None:
    with pytest.raises(BuildError, match="perpetual-only"):
        build_dataset(
            _config(tmp_path / "spot", "spot", fetch_funding=True),
            client=SyntheticClient(),
            probe=False,
        )


def test_refuses_to_overwrite_a_different_category_in_the_same_root(tmp_path: Path) -> None:
    root = tmp_path / "mixed"
    build_dataset(
        _config(root, "linear", fetch_funding=False), client=SyntheticClient(), probe=False
    )
    with pytest.raises(BuildError, match="refusing to write category='spot'"):
        build_dataset(
            _config(root, "spot", fetch_funding=False), client=SyntheticClient(), probe=False
        )
