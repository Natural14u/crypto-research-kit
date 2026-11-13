"""Shared real-data fixtures for the Phase-3 strategy tests.

All fixtures read ``data/history`` through the guarded split loader, so the
sealed test slice cannot enter the suite.  If the store is absent the suite
fails loudly rather than silently skipping the equality/lookahead proofs.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.strategy.series import BarSeries  # noqa: E402
from src.strategy.splits import DATA_ROOT, SYMBOLS, load_slice  # noqa: E402


@pytest.fixture(scope="session")
def train_series() -> dict[str, BarSeries]:
    assert DATA_ROOT.exists(), f"missing Phase-2b store at {DATA_ROOT}"
    return {
        symbol: BarSeries.from_market_data(load_slice("train", symbol))
        for symbol in SYMBOLS
    }


@pytest.fixture(scope="session")
def validation_series() -> dict[str, BarSeries]:
    assert DATA_ROOT.exists(), f"missing Phase-2b store at {DATA_ROOT}"
    return {
        symbol: BarSeries.from_market_data(load_slice("validation", symbol))
        for symbol in SYMBOLS
    }


@pytest.fixture(scope="session")
def small_train(train_series) -> BarSeries:
    """First 6,000 train bars of BTCUSDT — enough warmup for the longest window."""
    return train_series["BTCUSDT"].truncate(6000)
