"""Phase 4 robustness harness for walk-forward evaluation."""
from __future__ import annotations

from .audit import (
    LookaheadInjectedCandidate,
    disqualification_audit,
    funding_evidence,
    lookahead_evidence,
    lookahead_probe,
)
from .engine import IMPACT_BPS, BacktestEngine, EngineConfig
from .metrics import (
    aggregate_trades,
    chain_equity,
    curve_metrics,
    monthly_breakdown,
    per_symbol_breakdown,
    portfolio_curve,
    to_jsonable,
)
from .regimes import adx, regime_profile
from .robustness import (
    fee_slippage_stress,
    funding_on_off,
    monte_carlo,
    monthly_slices,
    parameter_stability,
)
from .trades import TradeRecord, extract_trades, max_holding_bars
from .walkforward import PurgedWalkForward, WalkForwardSplit, slice_series

__all__ = [
    "BacktestEngine",
    "EngineConfig",
    "IMPACT_BPS",
    "PurgedWalkForward",
    "WalkForwardSplit",
    "slice_series",
    "TradeRecord",
    "extract_trades",
    "max_holding_bars",
    "aggregate_trades",
    "chain_equity",
    "portfolio_curve",
    "curve_metrics",
    "monthly_breakdown",
    "per_symbol_breakdown",
    "to_jsonable",
    "adx",
    "regime_profile",
    "monte_carlo",
    "parameter_stability",
    "fee_slippage_stress",
    "monthly_slices",
    "funding_on_off",
    "disqualification_audit",
    "lookahead_evidence",
    "lookahead_probe",
    "funding_evidence",
    "LookaheadInjectedCandidate",
]
