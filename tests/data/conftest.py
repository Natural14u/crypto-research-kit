"""Shared offline fixtures for the Phase-2 data pipeline tests.

No test in this directory touches the network.  A deterministic synthetic venue
client stands in for Bybit; the live client is exercised separately by the
``build`` CLI during the evidence run.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Sequence

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.data import Bar, FundingRate, PipelineConfig  # noqa: E402
from src.data.pipeline import build_dataset  # noqa: E402
from src.data.timeframes import datetime_to_ms, timeframe_ms  # noqa: E402

UTC_START = datetime(2026, 10, 1, 0, 0)
UTC_END = datetime(2026, 10, 1, 6, 0)


class SyntheticClient:
    """Deterministic OHLCV + funding source with optional holes."""

    def __init__(
        self,
        *,
        skip_opens: Sequence[int] = (),
        funding_interval_ms: int = 8 * 60 * 60 * 1000,
        symbols: Sequence[str] = ("BTCUSDT", "ETHUSDT"),
    ) -> None:
        self.skip_opens = set(skip_opens)
        self.funding_interval_ms = funding_interval_ms
        self.symbols = tuple(symbols)

    def _base_price(self, symbol: str) -> float:
        return {"BTCUSDT": 100.0, "ETHUSDT": 50.0}.get(symbol, 25.0)

    @staticmethod
    def _category_offset(category: str) -> float:
        """Make spot and perpetual prices differ so a category mix-up is visible."""
        return {"spot": 1_000.0}.get(category, 0.0)

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        start_ms: int,
        end_ms: int,
        *,
        category: str = "linear",
    ) -> list[Bar]:
        if symbol not in self.symbols:
            from src.data.venues import VenueError

            raise VenueError(f"unknown synthetic symbol {symbol}")
        step = timeframe_ms(timeframe)
        base = self._base_price(symbol) + self._category_offset(category)
        bars: list[Bar] = []
        open_ms = start_ms
        index = 0
        while open_ms < end_ms:
            if open_ms not in self.skip_opens:
                price = base + index
                bars.append(
                    Bar(
                        open_time_ms=open_ms,
                        close_time_ms=open_ms + step,
                        open=price,
                        high=price + 2.0,
                        low=price - 2.0,
                        close=price + 1.0,
                        volume=10.0 + index,
                    )
                )
            open_ms += step
            index += 1
        return bars

    def fetch_funding(
        self, symbol: str, start_ms: int, end_ms: int, *, category: str = "linear"
    ) -> list[FundingRate]:
        if category not in ("linear", "inverse"):
            raise ValueError(
                f"synthetic client has no funding for category={category!r}"
            )
        rows: list[FundingRate] = []
        timestamp = start_ms
        index = 0
        while timestamp <= end_ms:
            rows.append(
                FundingRate(
                    funding_time_ms=timestamp,
                    funding_rate=0.0001 * (index + 1),
                )
            )
            timestamp += self.funding_interval_ms
            index += 1
        return rows


@pytest.fixture
def fixed_range() -> tuple[datetime, datetime]:
    return UTC_START, UTC_END


@pytest.fixture
def make_config(tmp_path: Path):
    def _make(**overrides) -> PipelineConfig:
        values = {
            "start": UTC_START,
            "end": UTC_END,
            "symbols": ("BTCUSDT",),
            "timeframes": ("1h",),
            "data_root": tmp_path / "store",
            "gap_policy": "reject",
            "fetch_funding": True,
        }
        values.update(overrides)
        return PipelineConfig(**values)

    return _make


@pytest.fixture
def synthetic_client():
    return SyntheticClient


@pytest.fixture
def build_store(make_config, synthetic_client):
    """Build a small store offline and return ``(config, BuildResult)``."""

    def _build(
        *,
        skip_opens: Sequence[int] = (),
        client=None,
        probe: bool = False,
        **config_overrides,
    ):
        config = make_config(**config_overrides)
        start_ms = datetime_to_ms(config.start)
        end_ms = datetime_to_ms(config.end)
        active_client = client or synthetic_client(
            skip_opens=skip_opens, symbols=config.symbols
        )
        result = build_dataset(config, client=active_client, probe=probe)
        return config, result

    return _build


def hour_ms(hour: int, *, day: int = 1) -> int:
    return datetime_to_ms(datetime(2026, 10, day, hour, 0))


def make_bar(
    open_ms: int,
    *,
    step_ms: int = 60 * 60 * 1000,
    open_: float = 100.0,
    high: float = 102.0,
    low: float = 98.0,
    close: float = 101.0,
    volume: float = 10.0,
    synthetic: bool = False,
) -> Bar:
    return Bar(
        open_time_ms=open_ms,
        close_time_ms=open_ms + step_ms,
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=volume,
        synthetic=synthetic,
    )


def offset(dt: datetime, **kwargs) -> datetime:
    return dt + timedelta(**kwargs)
