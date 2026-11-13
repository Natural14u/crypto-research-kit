"""Phase 4 gate runner (moved from the repo-root ``run_phase4.py``).

Reproduce the complete gate with::

    python3 -m src.backtest.cli                    # cohort-1 (default)
    python3 -m src.backtest.cli --registry v2 --out-suffix -v2
    python3 -m src.backtest.cli --registry all --out-suffix -all

The default invocation is byte-identical to the committed Phase-4 artifact
except for ``generated_at_utc``.  ``--registry`` selects the candidate set and
``--out-suffix`` (plus ``--out-prefix`` / ``--report-name``) keeps runs from
clobbering each other.  The command reads only the Phase-2 train and validation
slices, never the sealed test slice, and writes:

* ``analysis/phase4_results.json`` — every number used by the report
* ``analysis/phase4_audit.json`` — evidence-based disqualification audit
* ``analysis/phase4-backtest-robustness.md`` — rendered *from the JSON* by
  :mod:`src.backtest.report`, so the prose cannot drift from the artifacts.

Design choices that address Spec I1:

* OOS folds live entirely in the validation slice (``val_start >= 2024-01-01``)
  and are labelled ``is_oos=True``.
* Training windows are purged by ``max(embargo, measured max holding period)``.
* Market impact is a real 1.0 bps/side term applied by ``BacktestEngine``.
* Monthly slices are calendar months from trade exit timestamps.
* In-sample and out-of-sample tables are both computed.
* Regimes are measured with ADX(14), not hardcoded.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from src.strategy.candidates import CANDIDATES
from src.strategy.candidates.v2 import CANDIDATES_V2
from src.strategy.series import BarSeries
from src.strategy.splits import (
    SYMBOLS,
    TEST,
    TRAIN,
    VALIDATION,
    SealedSliceError,
    load_slice,
)

from .audit import disqualification_audit
from .engine import IMPACT_BPS, BacktestEngine, EngineConfig
from .metrics import (
    aggregate_trades,
    chain_equity,
    chain_open_times,
    curve_metrics,
    monthly_breakdown,
    per_symbol_breakdown,
    portfolio_curve,
    to_jsonable,
)
from .regimes import regime_profile
from .report import render_report
from .robustness import fee_slippage_stress, monte_carlo, parameter_stability
from .trades import extract_trades, max_holding_bars
from .walkforward import PurgedWalkForward, slice_series

ARTIFACT_DIR = Path("analysis")
DEFAULT_PREFIX = "phase4"
REGISTRIES = {
    "cohort1": CANDIDATES,
    "v2": CANDIDATES_V2,
    "all": CANDIDATES + CANDIDATES_V2,
}
EMBARGO_BARS = 240
N_FOLDS = 4


def _to_ms(when: datetime) -> int:
    return int(when.timestamp() * 1000)


def guard_check() -> bool:
    """Prove the sealed-slice guard fires before any test data can be read."""
    try:
        load_slice("test", SYMBOLS[0])
    except SealedSliceError:
        return True
    except Exception:  # pragma: no cover - a different error is not a pass
        return False
    return False


def load_series() -> tuple[dict[str, BarSeries], dict[str, BarSeries]]:
    train = {
        symbol: BarSeries.from_market_data(load_slice("train", symbol))
        for symbol in SYMBOLS
    }
    validation = {
        symbol: BarSeries.from_market_data(load_slice("validation", symbol))
        for symbol in SYMBOLS
    }
    return train, validation


def concat_series(first: BarSeries, second: BarSeries) -> BarSeries:
    if first.symbol != second.symbol:
        raise ValueError("cannot concatenate different symbols")
    return BarSeries(
        symbol=first.symbol,
        open_time_ms=np.concatenate([first.open_time_ms, second.open_time_ms]),
        open=np.concatenate([first.open, second.open]),
        high=np.concatenate([first.high, second.high]),
        low=np.concatenate([first.low, second.low]),
        close=np.concatenate([first.close, second.close]),
        volume=np.concatenate([first.volume, second.volume]),
        funding_time_ms=np.concatenate(
            [first.funding_time_ms, second.funding_time_ms]
        ),
        funding_rate=np.concatenate([first.funding_rate, second.funding_rate]),
    )


def evaluate_symbol(candidate, series: BarSeries, engine: BacktestEngine, scale: float = 1.0):
    bundle = candidate.vectorized(series, candidate.defaults)
    result = engine.run(series, bundle, scale=scale)
    trades = extract_trades(
        series, bundle, engine.cost_for(scale), verify=True
    )
    return result, bundle, trades


def stress_portfolio(
    candidate,
    series_by_symbol: dict[str, BarSeries],
    engine: BacktestEngine,
) -> dict:
    """Equal-weight portfolio final equity at 1x and 2x full transaction cost."""
    out: dict[str, dict] = {}
    for label, scale in (("1x", 1.0), ("2x", 2.0)):
        rows: dict[str, dict] = {}
        finals: list[float] = []
        for symbol, series in series_by_symbol.items():
            result = engine.run(
                series, candidate.vectorized(series, candidate.defaults), scale=scale
            )
            finals.append(result.metrics.final_equity)
            rows[symbol] = {
                "final_equity": result.metrics.final_equity,
                "total_return": result.metrics.total_return,
                "trades": result.metrics.trades,
                "expectancy": result.metrics.expectancy,
                "funding_paid": result.metrics.funding_paid,
                "profitable": bool(result.metrics.final_equity > 1.0),
            }
        portfolio_final = float(np.mean(finals)) if finals else None
        out[label] = {
            "scale": scale,
            "one_way_bps": engine.config.effective_cost(scale).one_way_bps,
            "portfolio_final_equity": portfolio_final,
            "portfolio_profitable": bool(
                portfolio_final is not None and portfolio_final > 1.0
            ),
            "per_symbol": rows,
        }
    return out


def regime_block(
    series_by_symbol: dict[str, BarSeries], start: datetime, end: datetime
) -> dict:
    profiles = {
        symbol: regime_profile(series, _to_ms(start), _to_ms(end))
        for symbol, series in series_by_symbol.items()
    }
    values = [profile["regimes_ok"] for profile in profiles.values()]
    regimes_ok = None if any(value is None for value in values) else all(values)
    return {
        "window": {"start": start.isoformat(), "end": end.isoformat()},
        "per_symbol": profiles,
        "regimes_ok": regimes_ok,
    }


def _pct(value: float | None) -> float | None:
    return None if value is None else float(value) * 100.0


def build_criteria(
    aggregate: dict,
    curve: dict,
    mc: dict,
    stab: dict,
    stress_2x: dict,
    monthly: dict,
    regimes_ok: bool | None,
) -> dict:
    def record(value, threshold, passed):
        return {"value": value, "threshold": threshold, "pass": bool(passed)}

    mc_frac = mc.get("frac_profitable")
    stab_frac = stab.get("frac_profitable")
    monthly_frac = monthly.get("frac_positive_expectancy")
    pa = aggregate.get("profit_factor")
    payoff = aggregate.get("payoff")
    max_dd = curve.get("max_drawdown")
    calmar = curve.get("calmar")
    expectancy = aggregate.get("expectancy")
    trades = aggregate.get("trades")
    return {
        "trades>=200": record(trades, 200, trades is not None and trades >= 200),
        "regimes>=2": record(
            regimes_ok,
            "trending and range-bound each >=10% of OOS bars",
            regimes_ok is True,
        ),
        "expectancy>0": record(
            expectancy, 0.0, expectancy is not None and expectancy > 0.0
        ),
        "profit_factor>=1.3": record(
            pa, 1.3, pa is not None and pa >= 1.3
        ),
        "payoff>=0.8": record(
            payoff, 0.8, payoff is not None and payoff >= 0.8
        ),
        "maxDD<=20%": record(
            _pct(max_dd), 20.0, max_dd is not None and max_dd <= 0.20
        ),
        "calmar>=0.5": record(
            calmar, 0.5, calmar is not None and calmar >= 0.5
        ),
        "MC>=95% profitable": record(
            _pct(mc_frac),
            95.0,
            mc_frac is not None and mc_frac >= 0.95,
        ),
        "stability>=80% profitable": record(
            _pct(stab_frac),
            80.0,
            stab_frac is not None and stab_frac >= 0.80,
        ),
        "2x fee/slippage profitable": record(
            stress_2x.get("portfolio_profitable"),
            True,
            bool(stress_2x.get("portfolio_profitable")),
        ),
        ">=70% positive monthly": record(
            _pct(monthly_frac),
            70.0,
            monthly_frac is not None and monthly_frac >= 0.70,
        ),
    }


def verdict_from(criteria: dict, win_rate: float | None) -> tuple[str, list[str]]:
    failed = [name for name, row in criteria.items() if not row["pass"]]
    if not failed:
        return "PASS", []
    joined = ", ".join(failed)
    if win_rate is not None and win_rate >= 0.65:
        return (
            f"FAIL — win rate target met but compound gate failed on {joined}",
            failed,
        )
    return f"FAIL — failed on {joined}", failed


def in_sample_block(
    candidate,
    train_series: dict[str, BarSeries],
    engine: BacktestEngine,
    stab: dict,
    regimes: dict,
) -> dict:
    curves: dict[str, np.ndarray] = {}
    times: dict[str, np.ndarray] = {}
    trades_by_symbol: dict[str, list] = {}
    all_trades = []
    per_symbol_metrics: dict[str, dict] = {}
    for symbol, series in train_series.items():
        result, _bundle, trades = evaluate_symbol(candidate, series, engine)
        curves[symbol] = result.equity
        times[symbol] = series.open_time_ms
        trades_by_symbol[symbol] = trades
        all_trades.extend(trades)
        per_symbol_metrics[symbol] = {
            **result.metrics.to_dict(),
        }

    portfolio = portfolio_curve(curves)
    portfolio_times = times[SYMBOLS[0]]
    curve = curve_metrics(portfolio, portfolio_times)
    aggregate = aggregate_trades(all_trades)
    trade_returns = np.asarray([trade.net_return for trade in all_trades])
    mc = monte_carlo(trade_returns)
    monthly = monthly_breakdown(all_trades)
    stress = stress_portfolio(candidate, train_series, engine)
    per_symbol = per_symbol_breakdown(trades_by_symbol, curves, times)
    criteria = build_criteria(
        aggregate,
        curve,
        mc,
        stab,
        stress["2x"],
        monthly,
        regimes.get("regimes_ok"),
    )
    verdict, failed = verdict_from(criteria, aggregate.get("win_rate"))
    return {
        "aggregate": aggregate,
        "curve": curve,
        "max_dd": curve.get("max_drawdown"),
        "per_symbol": per_symbol,
        "per_symbol_raw": per_symbol_metrics,
        "monthly": monthly,
        "mc": mc,
        "stress": stress,
        "criteria": criteria,
        "failed_criteria": failed,
        "verdict": verdict,
        "gating": False,
        "max_holding_bars": max_holding_bars(all_trades),
        "trades_total": len(all_trades),
    }


def oos_block(
    candidate,
    validation_series: dict[str, BarSeries],
    combined_series: dict[str, BarSeries],
    engine: BacktestEngine,
    in_sample: dict,
    regimes: dict,
) -> dict:
    max_holding = int(in_sample["max_holding_bars"])
    splitter = PurgedWalkForward(
        embargo_bars=EMBARGO_BARS,
        n_folds=N_FOLDS,
        max_holding_bars=max_holding,
    )
    splits = splitter.splits()

    fold_results: list[dict] = []
    trades_by_symbol: dict[str, list] = defaultdict(list)
    curves_by_symbol: dict[str, list] = defaultdict(list)
    times_by_symbol: dict[str, list] = defaultdict(list)
    all_trades = []

    for split in splits:
        for symbol, series in validation_series.items():
            segment = slice_series(series, split.val_start, split.val_end)
            result, _bundle, trades = evaluate_symbol(candidate, segment, engine)
            fold_results.append(
                {
                    **split.to_dict(),
                    "symbol": symbol,
                    "bars": segment.n,
                    "trades": result.metrics.trades,
                    "win_rate": result.metrics.win_rate,
                    "expectancy": result.metrics.expectancy,
                    "profit_factor": result.metrics.profit_factor,
                    "payoff": result.metrics.payoff,
                    "max_dd": result.metrics.max_drawdown,
                    "sharpe": result.metrics.sharpe,
                    "calmar": result.metrics.calmar,
                    "final_equity": result.metrics.final_equity,
                    "total_return": result.metrics.total_return,
                    "funding_paid": result.metrics.funding_paid,
                }
            )
            trades_by_symbol[symbol].extend(trades)
            curves_by_symbol[symbol].append(result.equity)
            times_by_symbol[symbol].append(segment.open_time_ms)
            all_trades.extend(trades)

    symbol_curves = {
        symbol: chain_equity(curves_by_symbol[symbol]) for symbol in validation_series
    }
    symbol_times = {
        symbol: chain_open_times(times_by_symbol[symbol]) for symbol in validation_series
    }
    portfolio = portfolio_curve(symbol_curves)
    portfolio_times = symbol_times[SYMBOLS[0]]
    curve = curve_metrics(portfolio, portfolio_times)
    aggregate = aggregate_trades(all_trades)
    mc = monte_carlo(np.asarray([trade.net_return for trade in all_trades]))
    monthly = monthly_breakdown(all_trades)
    per_symbol = per_symbol_breakdown(trades_by_symbol, symbol_curves, symbol_times)

    stability = parameter_stability(
        candidate, combined_series[SYMBOLS[0]], candidate.defaults, engine=engine
    )
    stability_oos = parameter_stability(
        candidate, validation_series[SYMBOLS[0]], candidate.defaults, engine=engine
    )
    legacy_stress = fee_slippage_stress(
        candidate, combined_series[SYMBOLS[0]], candidate.defaults, engine=engine
    )
    stress_oos = stress_portfolio(candidate, validation_series, engine)

    fold_max_dds = [row["max_dd"] for row in fold_results]
    criteria = build_criteria(
        aggregate,
        curve,
        mc,
        stability,
        stress_oos["2x"],
        monthly,
        regimes.get("regimes_ok"),
    )
    verdict, failed = verdict_from(criteria, aggregate.get("win_rate"))

    audit = disqualification_audit(
        candidate, combined_series, engine, per_symbol_oos=per_symbol
    )

    return {
        "aggregate": aggregate,
        "curve": curve,
        "max_dd": curve.get("max_drawdown"),
        "median_fold_max_dd": float(np.median(fold_max_dds)) if fold_max_dds else None,
        "worst_fold_max_dd": float(np.max(fold_max_dds)) if fold_max_dds else None,
        "per_symbol": per_symbol,
        "monthly": monthly,
        "mc": mc,
        "stab": stability,
        "stab_oos": stability_oos,
        "stress": legacy_stress,
        "stress_oos": stress_oos,
        "fold_results": fold_results,
        "folds": [split.to_dict() for split in splits],
        "criteria": criteria,
        "failed_criteria": failed,
        "verdict": verdict,
        "gating": True,
        "audit": audit,
    }


def flatten_result(candidate, in_sample: dict, oos: dict, regimes: dict) -> dict:
    aggregate = oos["aggregate"]
    curve = oos["curve"]
    return {
        "cand": candidate.key,
        "params": dict(candidate.defaults),
        "trades_oos": aggregate["trades"],
        "win_rate": aggregate["win_rate"],
        "expectancy": aggregate["expectancy"],
        "profit_factor": aggregate["profit_factor"],
        "payoff": aggregate["payoff"],
        "max_dd": oos["max_dd"],
        "max_dd_convention": (
            "concatenated equal-weight OOS equity curve (folds chained "
            "multiplicatively, symbols averaged)"
        ),
        "median_fold_max_dd": oos["median_fold_max_dd"],
        "worst_fold_max_dd": oos["worst_fold_max_dd"],
        "sharpe": curve.get("sharpe"),
        "calmar": curve.get("calmar"),
        "final_equity": curve.get("final_equity"),
        "total_return": curve.get("total_return"),
        "mc_prof": (
            _pct(oos["mc"]["frac_profitable"])
            if oos["mc"].get("frac_profitable") is not None
            else None
        ),
        "stress2x": oos["stress_oos"]["2x"]["portfolio_profitable"],
        "verdict": oos["verdict"],
        "failed_criteria": oos["failed_criteria"],
        "criteria": oos["criteria"],
        "fold_results": oos["fold_results"],
        "folds": oos["folds"],
        "mc": oos["mc"],
        "stab": oos["stab"],
        "stab_oos": oos["stab_oos"],
        "stress": oos["stress"],
        "stress_oos": oos["stress_oos"],
        "monthly": oos["monthly"],
        "per_symbol": oos["per_symbol"],
        "in_sample": in_sample,
        "regimes_ok": regimes.get("regimes_ok"),
        "audit": oos["audit"],
    }


def _command_string(raw_args: list[str]) -> str:
    base = "python3 -m src.backtest.cli"
    return base if not raw_args else f"{base} {' '.join(raw_args)}"


def _normalize_argv(raw_args: list[str]) -> list[str]:
    """Allow the documented ``--out-suffix -v2`` form.

    ``argparse`` treats a value that starts with ``-`` as another option, so the
    spec's ``--out-suffix -v2`` invocation is joined to ``--out-suffix=-v2``.
    """
    normalized: list[str] = []
    index = 0
    while index < len(raw_args):
        token = raw_args[index]
        if token == "--out-suffix" and index + 1 < len(raw_args):
            normalized.append(f"--out-suffix={raw_args[index + 1]}")
            index += 2
            continue
        normalized.append(token)
        index += 1
    return normalized


def _artifact_paths(args: argparse.Namespace) -> tuple[Path, Path, Path]:
    results = ARTIFACT_DIR / f"{args.out_prefix}_results{args.out_suffix}.json"
    audit = ARTIFACT_DIR / f"{args.out_prefix}_audit{args.out_suffix}.json"
    report = (
        Path(args.report_name)
        if args.report_name
        else ARTIFACT_DIR
        / f"{args.out_prefix}-backtest-robustness{args.out_suffix}.md"
    )
    return results, audit, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--registry",
        choices=tuple(REGISTRIES),
        default="cohort1",
        help="candidate registry to evaluate (default: cohort1)",
    )
    parser.add_argument(
        "--out-prefix",
        default=DEFAULT_PREFIX,
        help="artifact filename prefix (default: phase4)",
    )
    parser.add_argument(
        "--out-suffix",
        default="",
        help="appended to artifact names, e.g. -v2 (default: empty)",
    )
    parser.add_argument(
        "--report-name",
        default=None,
        help="override the rendered markdown path (default: derived from prefix)",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="also render the markdown report from the JSON (default: on)",
    )
    raw_args = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(_normalize_argv(raw_args))
    results_path, audit_path, report_path = _artifact_paths(args)
    candidates = REGISTRIES[args.registry]

    guard_ok = guard_check()
    if not guard_ok:
        print("SEALED-SLICE GUARD FAILED — refusing to run", file=sys.stderr)
        return 2

    train_series, validation_series = load_series()
    combined_series = {
        symbol: concat_series(train_series[symbol], validation_series[symbol])
        for symbol in SYMBOLS
    }

    engine = BacktestEngine(EngineConfig(impact_bps=IMPACT_BPS))
    regimes_oos = regime_block(validation_series, VALIDATION.start, VALIDATION.end)
    regimes_in = regime_block(train_series, TRAIN.start, TRAIN.end)

    results: dict[str, dict] = {}
    for candidate in candidates:
        print(f"Evaluating {candidate.key}...")
        # The stability scan is a diagnostic; compute it before the in-sample
        # block only because it is referenced by both in-sample and OOS criteria
        # (the gate's stability artifact is the combined-BTC scan used by the
        # prior JSON; the stricter validation-only scan is stored separately).
        in_sample = in_sample_block(
            candidate, train_series, engine, stability_placeholder := {
                "grid_size": None,
                "profitable_count": None,
                "frac_profitable": None,
            },
            regimes_in,
        )
        # Recompute in-sample criteria with the real stability scan now that the
        # scan is available; the block above is cheap and this keeps the code
        # honest about which value feeds each row.
        stability = parameter_stability(
            candidate, combined_series[SYMBOLS[0]], candidate.defaults, engine=engine
        )
        in_sample["criteria"] = build_criteria(
            in_sample["aggregate"],
            in_sample["curve"],
            in_sample["mc"],
            stability,
            in_sample["stress"]["2x"],
            in_sample["monthly"],
            regimes_in.get("regimes_ok"),
        )
        in_sample["verdict"], in_sample["failed_criteria"] = verdict_from(
            in_sample["criteria"], in_sample["aggregate"].get("win_rate")
        )
        oos = oos_block(
            candidate, validation_series, combined_series, engine, in_sample, regimes_oos
        )
        # Keep the in-sample stability row traceable to the same scan.
        in_sample["stab"] = stability
        results[candidate.key] = flatten_result(candidate, in_sample, oos, regimes_oos)
        print(
            f"  {candidate.key}: OOS trades={oos['aggregate']['trades']} "
            f"wr={oos['aggregate']['win_rate']} exp={oos['aggregate']['expectancy']} "
            f"pf={oos['aggregate']['profit_factor']} "
            f"maxDD={oos['max_dd']} -> {oos['verdict']}"
        )

    meta = {
        "schema_version": 2,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "command": _command_string(raw_args),
        "symbols": list(SYMBOLS),
        "bars": {
            symbol: {
                "train": train_series[symbol].n,
                "validation": validation_series[symbol].n,
                "combined": combined_series[symbol].n,
            }
            for symbol in SYMBOLS
        },
        "sealed_test_guard_passed": guard_ok,
        "sealed_test_window": {
            "start": TEST.start.isoformat(),
            "end": TEST.end.isoformat(),
            "read": False,
        },
        "impact_bps": IMPACT_BPS,
        "cost": {
            "fee_bps_per_side": engine.config.cost.fee_bps,
            "slippage_bps_per_side": engine.config.cost.slippage_bps,
            "impact_bps_per_side": engine.config.impact_bps,
            "one_way_bps": engine.config.effective_cost().one_way_bps,
            "round_trip_bps": 2.0 * engine.config.effective_cost().one_way_bps,
            "funding": "actual historical rates, charged at each settlement",
            "stress": "2x fee + slippage + market impact",
        },
        "embargo_bars": EMBARGO_BARS,
        "n_folds": N_FOLDS,
        "in_sample_definition": (
            f"train slice [{TRAIN.start.isoformat()}, {TRAIN.end.isoformat()}); "
            "descriptive, not gate-eligible"
        ),
        "oos_definition": (
            f"validation slice [{VALIDATION.start.isoformat()}, "
            f"{VALIDATION.end.isoformat()}); every fold val_start >= "
            "2024-01-01 and is_oos=true"
        ),
        "max_dd_convention": (
            "concatenated equal-weight OOS equity curve: per-symbol fold equity "
            "curves chained multiplicatively, then averaged across symbols; the "
            "reported max drawdown is from that single curve. Median/worst fold "
            "drawdowns are stored alongside for transparency."
        ),
        "monthly_bucketing": "calendar month (UTC) of trade exit/realisation time",
        "regime_method": (
            "Wilder ADX(14) on OOS bars: trending >=25, range-bound <=20; gate "
            "requires both >=10% of valid bars for every symbol"
        ),
        "parameter_selection": (
            "candidate.defaults as registered; no Phase-4 parameter selection on "
            "evaluation folds. (The Phase-3 train-only sweep is documented in "
            "analysis/phase3-strategy-lab.md and was not re-tuned here.)"
        ),
        "purge": (
            "train_end = val_start - max(embargo_bars, measured max holding bars); "
            "training samples whose label window could overlap validation are "
            "removed before scoring"
        ),
        "stability_primary_data": (
            "BTCUSDT train+validation combined (continuity with the prior JSON "
            "artifact; grid size 21/21/27)"
        ),
        "stability_oos_data": "BTCUSDT validation-only (stricter diagnostic)",
    }
    # The default cohort-1 payload must stay byte-identical to the committed
    # Phase-4 artifact (only generated_at_utc may differ), so the Phase-4b
    # provenance keys are added only for non-default registries.
    if (
        args.registry != "cohort1"
        or args.out_prefix != DEFAULT_PREFIX
        or args.out_suffix
        or args.report_name
    ):
        meta["artifacts"] = {
            "results": str(results_path),
            "audit": str(audit_path),
            "report": str(report_path),
        }
    if args.registry != "cohort1":
        registry_label = (
            "v2 candidates"
            if args.registry == "v2"
            else "all registered candidates"
        )
        meta["registry"] = args.registry
        meta["phase"] = "4b"
        meta["report_title"] = (
            f"Phase 4b — {registry_label} through the Phase-4 gate "
            "(Spec I2 Task 4)"
        )
        meta["audit_trail"] = (
            "Phase 4 first delivery was rejected (the report contradicted its own "
            "artifacts and three sections were fabricated), reworked, and "
            "independently reproduced by the coordinator. Phase 4b applies the "
            "identical compound gate to the registered candidates without "
            "re-tuning."
        )
    analysis = {
        "guard": {
            "sealed_slice_guard_passed": guard_ok,
            "test_slice_read": False,
            "test_window": {
                "start": TEST.start.isoformat(),
                "end": TEST.end.isoformat(),
            },
        },
        "regimes_in_sample": regimes_in,
        "regimes_oos": regimes_oos,
        "contradictions_resolved": {
            "payoff": "OOS payoff is read from aggregate trades in this JSON",
            "max_dd": "chained OOS portfolio drawdown replaces median-of-folds",
            "stability_grid_size": "grid_size is 2*params+1, stored per candidate",
            "stability_profitable": "profitable_count/grid_size, stored per candidate",
            "vol_breakout_1x_profitable": (
                "stress.1x.profitable is computed, not asserted"
            ),
        },
    }
    # Render both the artifact and the report from the *same* JSON-safe payload,
    # so the report cannot drift from the file it claims to describe.
    payload = to_jsonable({"meta": meta, "analysis": analysis, **results})

    results_path.write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n"
    )
    audit_path.write_text(
        json.dumps(
            to_jsonable(
                {
                    "meta": {
                        "schema_version": 2,
                        "generated_at_utc": meta["generated_at_utc"],
                        "command": meta["command"],
                    },
                    "analysis": {
                        "regimes_oos": regimes_oos,
                        "guard": analysis["guard"],
                    },
                    "candidates": {
                        key: results[key]["audit"] for key in results
                    },
                }
            ),
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )

    report = render_report(payload)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report)
    print(f"Wrote {results_path}, {audit_path}, {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
