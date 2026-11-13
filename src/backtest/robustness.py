"""Robustness computations: Monte Carlo, parameter stability, cost stress and
real calendar-month slices.

All backtests run through :class:`BacktestEngine`, so fee + slippage + the
non-zero market-impact term are always applied unless a function explicitly
changes the cost model (funding-off audit, 2x stress).
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np

from src.strategy.costs import BYBIT_DEFAULTS, CostModel
from src.strategy.series import BarSeries

from .engine import BacktestEngine
from .metrics import monthly_breakdown
from .trades import TradeRecord


def monte_carlo(
    trade_returns: np.ndarray,
    n_resamples: int = 1000,
    seed: int = 12345,
) -> dict[str, Any]:
    returns = np.asarray(trade_returns, dtype=np.float64)
    if returns.size == 0:
        return {
            "n_resamples": n_resamples,
            "median_final_equity": None,
            "p5_final_equity": None,
            "p95_final_equity": None,
            "median_max_dd": None,
            "p5_max_dd": None,
            "p95_max_dd": None,
            "frac_profitable": None,
            "reason": "not computed — no trades",
        }
    rng = np.random.default_rng(seed)
    finals: list[float] = []
    mdds: list[float] = []
    for _ in range(n_resamples):
        sample = rng.choice(returns, size=returns.size, replace=True)
        equity = np.cumprod(1.0 + sample)
        finals.append(float(equity[-1]) if equity.size else 1.0)
        curve = np.concatenate(([1.0], equity))
        peak = np.maximum.accumulate(curve)
        mdds.append(float(np.max(1.0 - curve / peak)))
    finals_arr = np.asarray(finals)
    mdds_arr = np.asarray(mdds)
    return {
        "n_resamples": n_resamples,
        "median_final_equity": float(np.median(finals_arr)),
        "p5_final_equity": float(np.percentile(finals_arr, 5)),
        "p95_final_equity": float(np.percentile(finals_arr, 95)),
        "median_max_dd": float(np.median(mdds_arr)),
        "p5_max_dd": float(np.percentile(mdds_arr, 5)),
        "p95_max_dd": float(np.percentile(mdds_arr, 95)),
        "frac_profitable": float(np.mean(finals_arr > 1.0)),
    }


def parameter_stability(
    candidate,
    series: BarSeries,
    base_params: Mapping[str, float] | None = None,
    grid_factor: float = 0.2,
    engine: BacktestEngine | None = None,
) -> dict[str, Any]:
    """Perturb every numeric parameter by ±``grid_factor`` and re-run.

    Grid size = ``2 * number_of_parameters + 1`` (both perturbations plus the
    base point).  The rejected report quoted 7/9/11 while the JSON held
    21/21/27; the grid is built from every parameter, so 10/10/13 parameters
    produce 21/21/27 points.
    """
    engine = engine or BacktestEngine()
    p0 = candidate.params(base_params)
    grid: list[dict[str, float]] = []
    for key in p0:
        value = float(p0[key])
        grid.append({**p0, key: value * (1.0 - grid_factor)})
        grid.append({**p0, key: value * (1.0 + grid_factor)})
    grid.append(dict(p0))

    profitable = 0
    failures = 0
    finals: list[float] = []
    for params in grid:
        try:
            bundle = candidate.vectorized(series, params)
            result = engine.run(series, bundle)
        except Exception:
            failures += 1
            continue
        finals.append(result.metrics.final_equity)
        if result.metrics.final_equity > 1.0:
            profitable += 1

    total = len(grid)
    frac = float(profitable / total) if total else None
    return {
        "grid_size": total,
        "profitable_count": profitable,
        "fraction_evaluated": float(len(finals) / total) if total else 0.0,
        "failures": failures,
        "frac_profitable": frac,
        "grid_factor": grid_factor,
        "params_perturbed": len(p0),
        "description": (
            f"±{int(grid_factor * 100)}% perturbation over {len(p0)} params "
            f"(2 points each + base); surface "
            f"{'narrow spike' if frac is not None and frac < 0.8 else 'broad'}"
        ),
    }


def fee_slippage_stress(
    candidate,
    series: BarSeries,
    params: Mapping[str, float] | None = None,
    engine: BacktestEngine | None = None,
) -> dict[str, Any]:
    """Run the same signals at 1x and 2x the full transaction cost."""
    engine = engine or BacktestEngine()
    bundle = candidate.vectorized(series, params)
    out: dict[str, Any] = {}
    for label, scale in (("1x", 1.0), ("2x", 2.0)):
        result = engine.run(series, bundle, scale=scale)
        out[label] = {
            "scale": scale,
            "one_way_bps": engine.config.effective_cost(scale).one_way_bps,
            "final_equity": result.metrics.final_equity,
            "total_return": result.metrics.total_return,
            "trades": result.metrics.trades,
            "expectancy": result.metrics.expectancy,
            "funding_paid": result.metrics.funding_paid,
            "profitable": bool(result.metrics.final_equity > 1.0),
        }
    return out


def monthly_slices(trades: Sequence[TradeRecord]) -> dict[str, Any]:
    """Real calendar-month OOS slices (never an ``aggregate`` pseudo-month)."""
    return monthly_breakdown(trades)


def funding_on_off(
    candidate,
    series: BarSeries,
    engine: BacktestEngine | None = None,
    params: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Side-by-side final equity with funding charged and disabled."""
    engine = engine or BacktestEngine()
    bundle = candidate.vectorized(series, params)
    on = engine.run(series, bundle, charge_funding=True)
    off = engine.run(series, bundle, charge_funding=False)
    return {
        "on_final_equity": on.metrics.final_equity,
        "off_final_equity": off.metrics.final_equity,
        "difference": on.metrics.final_equity - off.metrics.final_equity,
        "funding_paid": on.metrics.funding_paid,
        "trades": on.metrics.trades,
    }
