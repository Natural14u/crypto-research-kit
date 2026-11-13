"""Phase-3 strategy lab package (research only — no execution, no API calls)."""

from __future__ import annotations

from .backtest import BacktestResult, Metrics, run_backtest
from .candidates import BY_KEY, CANDIDATES, Candidate
from .costs import BYBIT_DEFAULTS, CostModel
from .series import BarSeries, FamilySpec, SignalBundle, execute_positions
from .splits import (
    SLICES,
    TEST,
    TRAIN,
    VALIDATION,
    SealedSliceError,
    assert_not_sealed,
    load_slice,
)
from .sweep import SweepResult, SweepRow, evaluate, run_sweep

__all__ = [
    "BYBIT_DEFAULTS",
    "BY_KEY",
    "BacktestResult",
    "BarSeries",
    "CANDIDATES",
    "Candidate",
    "CostModel",
    "FamilySpec",
    "Metrics",
    "SLICES",
    "SealedSliceError",
    "SignalBundle",
    "SweepResult",
    "SweepRow",
    "TEST",
    "TRAIN",
    "VALIDATION",
    "assert_not_sealed",
    "evaluate",
    "execute_positions",
    "load_slice",
    "run_backtest",
    "run_sweep",
]
