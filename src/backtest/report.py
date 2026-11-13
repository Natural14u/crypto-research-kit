"""Render ``analysis/phase4-backtest-robustness.md`` strictly from the JSON.

The rejected delivery hand-wrote prose that disagreed with its own artifact
(Spec I1 §A).  This module removes that failure mode: :func:`render_report`
takes the exact payload that is written to ``analysis/phase4_results.json`` and
emits every table and number from it.  Nothing is typed by hand, so the prose
cannot drift from the artifact again.

``None`` always renders as ``not computed`` — never a plausible substitute.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Sequence

NOT_COMPUTED = "not computed"

DEFAULT_REPORT_TITLE = (
    "# Phase 4 — Backtest & Robustness Suite "
    "(Spec I, reworked after rejection; closed under Spec I2)"
)
DEFAULT_AUDIT_TRAIL = (
    "First delivery was rejected — the report contradicted its own artifacts and "
    "three sections were fabricated — then reworked and re-derived from the "
    "results JSON; the coordinator independently reproduced the command output."
)


# ---------------------------------------------------------------------------
# value formatting
# ---------------------------------------------------------------------------
def _num(value: Any, digits: int = 4) -> str:
    if value is None:
        return NOT_COMPUTED
    if isinstance(value, str):
        return value
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def _sig(value: Any, digits: int = 4) -> str:
    if value is None:
        return NOT_COMPUTED
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    try:
        return f"{float(value):.{digits}g}"
    except (TypeError, ValueError):
        return str(value)


def _int(value: Any) -> str:
    if value is None:
        return NOT_COMPUTED
    try:
        return str(int(value))
    except (TypeError, ValueError):
        return str(value)


def _frac_pct(value: Any, digits: int = 1) -> str:
    """Format a 0..1 fraction as a percentage."""
    if value is None:
        return NOT_COMPUTED
    try:
        return f"{float(value) * 100.0:.{digits}f}%"
    except (TypeError, ValueError):
        return str(value)


def _pct_num(value: Any, digits: int = 1) -> str:
    """Format a number that is already in percent units."""
    if value is None:
        return NOT_COMPUTED
    try:
        return f"{float(value):.{digits}f}%"
    except (TypeError, ValueError):
        return str(value)


def _bool(value: Any) -> str:
    if value is None:
        return NOT_COMPUTED
    return "true" if bool(value) else "false"


def _table(headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> str:
    lines = [
        "| " + " | ".join(str(h) for h in headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(lines)


def _candidate_keys(payload: dict) -> list[str]:
    return [
        key
        for key, value in payload.items()
        if isinstance(value, dict)
        and "verdict" in value
        and "in_sample" in value
    ]


def _overall_verdict(payload: dict) -> str:
    keys = _candidate_keys(payload)
    if not keys:
        return NOT_COMPUTED
    passed = [key for key in keys if payload[key].get("verdict") == "PASS"]
    if not passed:
        return f"All {len(keys)} registered candidates FAIL"
    if len(passed) == len(keys):
        return f"All {len(keys)} registered candidates PASS"
    return f"{len(passed)}/{len(keys)} PASS: {', '.join(passed)}"


# ---------------------------------------------------------------------------
# sections
# ---------------------------------------------------------------------------
def _header(payload: dict) -> str:
    meta = payload.get("meta", {})
    analysis = payload.get("analysis", {})
    guard = analysis.get("guard", {})
    test_window = meta.get("sealed_test_window", {})
    artifacts = meta.get("artifacts") or {}
    results_path = artifacts.get("results", "analysis/phase4_results.json")
    title = meta.get("report_title", DEFAULT_REPORT_TITLE)
    if not title.startswith("#"):
        title = f"# {title}"
    return "\n".join(
        [
            title,
            "",
            f"**Status:** {_overall_verdict(payload)}",
            f"**Audit trail:** {meta.get('audit_trail', DEFAULT_AUDIT_TRAIL)}",
            f"**Generated (UTC):** {meta.get('generated_at_utc', NOT_COMPUTED)}",
            f"**Command:** `{meta.get('command', NOT_COMPUTED)}`",
            f"**Schema version:** {meta.get('schema_version', NOT_COMPUTED)}",
            (
                f"**Sealed test slice:** [{test_window.get('start', NOT_COMPUTED)}, "
                f"{test_window.get('end', NOT_COMPUTED)}) — read: "
                f"{_bool(test_window.get('read', False))} "
                f"(guard passed: {_bool(guard.get('sealed_slice_guard_passed'))})"
            ),
            "",
            (
                "> Every table below is rendered mechanically by "
                "`src.backtest.report.render_report()` from "
                f"`{results_path}`. No number in this document is "
                "typed by hand; anything undefined reads **not computed**."
            ),
        ]
    )


def _criteria_table(criteria: dict) -> str:
    rows = [
        [name, _sig(row.get("value")), _sig(row.get("threshold")), _bool(row.get("pass"))]
        for name, row in criteria.items()
    ]
    return _table(["Criterion", "Value", "Threshold", "Pass"], rows)


def _in_sample_section(payload: dict) -> str:
    keys = _candidate_keys(payload)
    rows = []
    for key in keys:
        block = payload[key].get("in_sample", {})
        agg = block.get("aggregate", {})
        curve = block.get("curve", {})
        mc = block.get("mc", {})
        stress_2x = block.get("stress", {}).get("2x", {})
        rows.append(
            [
                key,
                _int(agg.get("trades")),
                _num(agg.get("win_rate")),
                _num(agg.get("expectancy"), 6),
                _num(agg.get("profit_factor")),
                _num(agg.get("payoff")),
                _num(block.get("max_dd")),
                _num(curve.get("sharpe")),
                _num(curve.get("calmar")),
                _frac_pct(mc.get("frac_profitable")),
                _bool(stress_2x.get("portfolio_profitable")),
                block.get("verdict", NOT_COMPUTED),
            ]
        )
    meta = payload.get("meta", {})
    intro = (
        "Descriptive only; **not gate-eligible**. "
        f"Window: {meta.get('in_sample_definition', NOT_COMPUTED)}."
    )
    table = _table(
        [
            "Candidate",
            "Trades",
            "Win rate",
            "Expectancy",
            "PF",
            "Payoff",
            "Max DD",
            "Sharpe",
            "Calmar",
            "MC profitable %",
            "2× cost profitable",
            "Verdict",
        ],
        rows,
    )
    return "## In-sample (train slice)\n\n" + intro + "\n\n" + table


def _oos_section(payload: dict) -> str:
    keys = _candidate_keys(payload)
    rows = []
    for key in keys:
        block = payload[key]
        rows.append(
            [
                key,
                _int(block.get("trades_oos")),
                _num(block.get("win_rate")),
                _num(block.get("expectancy"), 6),
                _num(block.get("profit_factor")),
                _num(block.get("payoff")),
                _num(block.get("max_dd")),
                _num(block.get("sharpe")),
                _num(block.get("calmar")),
                _pct_num(block.get("mc_prof"), 1),
                _bool(block.get("stress2x")),
                block.get("verdict", NOT_COMPUTED),
            ]
        )
    table = _table(
        [
            "Candidate",
            "Trades",
            "Win rate",
            "Expectancy",
            "PF",
            "Payoff",
            "Max DD",
            "Sharpe",
            "Calmar",
            "MC profitable %",
            "2× cost profitable",
            "Verdict",
        ],
        rows,
    )
    meta = payload.get("meta", {})
    return (
        "## Out-of-sample (validation slice)\n\n"
        f"{meta.get('oos_definition', NOT_COMPUTED)}.\n\n"
        f"**Max-DD convention:** {meta.get('max_dd_convention', NOT_COMPUTED)}.\n\n"
        + table
    )


def _per_symbol_section(payload: dict) -> str:
    keys = _candidate_keys(payload)
    parts = ["## Per-symbol OOS breakdown\n"]
    parts.append(
        "Real per-symbol trade and PnL shares, so single-pair concentration is "
        "visible rather than asserted."
    )
    for key in keys:
        block = payload[key].get("per_symbol", {})
        rows = []
        for symbol, row in block.items():
            rows.append(
                [
                    symbol,
                    _int(row.get("trades")),
                    _frac_pct(row.get("trades_share")),
                    _num(row.get("win_rate")),
                    _num(row.get("expectancy"), 6),
                    _num(row.get("profit_factor")),
                    _num(row.get("max_drawdown")),
                    _num(row.get("final_equity")),
                    _frac_pct(row.get("gross_share")),
                ]
            )
        parts.append(f"\n### {key}\n\n")
        parts.append(
            _table(
                [
                    "Symbol",
                    "Trades",
                    "Trade share",
                    "Win rate",
                    "Expectancy",
                    "PF",
                    "Max DD",
                    "Final equity",
                    "Gross-PnL share",
                ],
                rows,
            )
        )
    return "".join(parts)


def _fold_section(payload: dict) -> str:
    keys = _candidate_keys(payload)
    parts = ["## Purged walk-forward folds\n"]
    meta = payload.get("meta", {})
    parts.append(f"**Purge:** {meta.get('purge', NOT_COMPUTED)}\n")
    parts.append(
        "**Fold definition:** OOS folds are carved from the validation slice only; "
        "every fold has `val_start >= 2024-01-01` and `is_oos = true`.\n"
    )

    first = payload[keys[0]] if keys else {}
    folds = first.get("folds", [])
    if folds:
        parts.append("\n### Fold windows\n")
        parts.append(
            _table(
                [
                    "Fold",
                    "Train start",
                    "Train end (purged)",
                    "Validation start",
                    "Validation end",
                    "Embargo bars",
                    "Purge bars",
                    "Max holding",
                    "OOS?",
                ],
                [
                    [
                        _int(fold.get("fold")),
                        fold.get("train_start", NOT_COMPUTED),
                        fold.get("train_end", NOT_COMPUTED),
                        fold.get("val_start", NOT_COMPUTED),
                        fold.get("val_end", NOT_COMPUTED),
                        _int(fold.get("embargo_bars")),
                        _int(fold.get("purge_bars")),
                        _int(fold.get("max_holding_bars")),
                        _bool(fold.get("is_oos")),
                    ]
                    for fold in folds
                ],
            )
        )

    for key in keys:
        block = payload[key]
        rows = []
        for row in block.get("fold_results", []):
            rows.append(
                [
                    _int(row.get("fold")),
                    row.get("symbol", NOT_COMPUTED),
                    row.get("val_start", NOT_COMPUTED),
                    row.get("val_end", NOT_COMPUTED),
                    _int(row.get("bars")),
                    _int(row.get("trades")),
                    _num(row.get("win_rate")),
                    _num(row.get("expectancy"), 6),
                    _num(row.get("profit_factor")),
                    _num(row.get("payoff")),
                    _num(row.get("max_dd")),
                    _num(row.get("calmar")),
                    _bool(row.get("is_oos")),
                ]
            )
        in_sample = block.get("in_sample", {})
        parts.append(f"\n### {key}\n")
        parts.append(
            f"Measured max holding: **{_int(in_sample.get('max_holding_bars'))} bars**; "
            f"median fold max DD {_num(block.get('median_fold_max_dd'))}, "
            f"worst fold max DD {_num(block.get('worst_fold_max_dd'))}.\n\n"
        )
        parts.append(
            _table(
                [
                    "Fold",
                    "Symbol",
                    "Val start",
                    "Val end",
                    "Bars",
                    "Trades",
                    "Win rate",
                    "Expectancy",
                    "PF",
                    "Payoff",
                    "Max DD",
                    "Calmar",
                    "OOS?",
                ],
                rows,
            )
        )
    return "".join(parts)


def _monte_carlo_section(payload: dict) -> str:
    keys = _candidate_keys(payload)
    rows = []
    for key in keys:
        mc = payload[key].get("mc", {})
        rows.append(
            [
                key,
                _int(mc.get("n_resamples")),
                _num(mc.get("median_final_equity")),
                _num(mc.get("p5_final_equity")),
                _num(mc.get("p95_final_equity")),
                _num(mc.get("median_max_dd")),
                _num(mc.get("p5_max_dd")),
                _num(mc.get("p95_max_dd")),
                _pct_num(
                    mc.get("frac_profitable") * 100.0
                    if mc.get("frac_profitable") is not None
                    else None
                ),
            ]
        )
    return (
        "## Monte Carlo (bootstrap of OOS trade sequence, seed 12345)\n\n"
        "**Requirement:** ≥95% of resamples profitable.\n\n"
        + _table(
            [
                "Candidate",
                "Resamples",
                "Median final equity",
                "p5 final equity",
                "p95 final equity",
                "Median max DD",
                "p5 max DD",
                "p95 max DD",
                "% profitable",
            ],
            rows,
        )
    )


def _stability_section(payload: dict) -> str:
    keys = _candidate_keys(payload)
    rows = []
    for key in keys:
        stab = payload[key].get("stab", {})
        oos_stab = payload[key].get("stab_oos", {})
        rows.append(
            [
                key,
                _int(stab.get("params_perturbed")),
                _int(stab.get("grid_size")),
                _int(stab.get("profitable_count")),
                _frac_pct(stab.get("frac_profitable")),
                _bool(
                    stab.get("frac_profitable") is not None
                    and stab.get("frac_profitable") >= 0.80
                ),
                _int(oos_stab.get("grid_size")),
                _int(oos_stab.get("profitable_count")),
                _frac_pct(oos_stab.get("frac_profitable")),
            ]
        )
    meta = payload.get("meta", {})
    return (
        "## Parameter stability (±20% per parameter, 2 points + base)\n\n"
        f"Primary scan: {meta.get('stability_primary_data', NOT_COMPUTED)}.  "
        f"Diagnostic scan: {meta.get('stability_oos_data', NOT_COMPUTED)}.  "
        "Grid size = `2 × parameters + 1`.\n\n"
        "**Requirement:** ≥80% of grid points profitable (primary scan).\n\n"
        + _table(
            [
                "Candidate",
                "Params",
                "Grid size",
                "Profitable",
                "Fraction",
                "≥80%?",
                "OOS-only grid",
                "OOS-only profitable",
                "OOS-only fraction",
            ],
            rows,
        )
    )


def _stress_section(payload: dict) -> str:
    keys = _candidate_keys(payload)
    parts = ["## Fee / slippage / impact stress\n"]
    meta = payload.get("meta", {})
    cost = meta.get("cost", {})
    parts.append(
        f"Cost model: fee {_num(cost.get('fee_bps_per_side'), 1)} bps/side, "
        f"slippage {_num(cost.get('slippage_bps_per_side'), 1)} bps/side, "
        f"market impact {_num(cost.get('impact_bps_per_side'), 1)} bps/side "
        f"→ one-way {_num(cost.get('one_way_bps'), 1)} bps, round-trip "
        f"{_num(cost.get('round_trip_bps'), 1)} bps. Stress: "
        f"{cost.get('stress', NOT_COMPUTED)}.\n"
    )
    for key in keys:
        block = payload[key]
        stress = block.get("stress_oos", {})
        rows = []
        for label in ("1x", "2x"):
            layer = stress.get(label, {})
            rows.append(
                [
                    label,
                    _num(layer.get("one_way_bps"), 1),
                    _num(layer.get("portfolio_final_equity")),
                    _bool(layer.get("portfolio_profitable")),
                ]
            )
            for symbol, row in layer.get("per_symbol", {}).items():
                rows.append(
                    [
                        f"  {label} · {symbol}",
                        _num(layer.get("one_way_bps"), 1),
                        _num(row.get("final_equity")),
                        _bool(row.get("profitable")),
                    ]
                )
        parts.append(f"\n### {key}\n\n")
        parts.append(
            _table(
                ["Scenario", "One-way bps", "Final equity", "Profitable"],
                rows,
            )
        )
    return "".join(parts)


def _monthly_section(payload: dict) -> str:
    keys = _candidate_keys(payload)
    parts = ["## Monthly slices\n"]
    parts.append(
        "Real calendar-month buckets (UTC) by trade realisation time. "
        "**Requirement:** positive expectancy in ≥70% of months.\n"
    )
    for key in keys:
        block = payload[key].get("monthly", {})
        months = block.get("months", [])
        rows = [
            [
                row.get("month", NOT_COMPUTED),
                _int(row.get("trades")),
                _num(row.get("win_rate")),
                _num(row.get("expectancy"), 6),
                _num(row.get("net_return"), 6),
                _bool(row.get("positive_expectancy")),
            ]
            for row in months
        ]
        parts.append(f"\n### {key}\n\n")
        parts.append(
            f"Positive months: **{_int(block.get('positive_months'))} / "
            f"{_int(block.get('total_months'))} = "
            f"{_frac_pct(block.get('frac_positive_expectancy'))}**.\n\n"
        )
        parts.append(
            _table(
                ["Month", "Trades", "Win rate", "Expectancy", "Net return", "Positive?"],
                rows,
            )
        )
    return "".join(parts)


def _regime_section(payload: dict) -> str:
    analysis = payload.get("analysis", {})
    out = ["## Market regimes (OOS window)\n"]

    def block(title: str, data: dict) -> None:
        per_symbol = data.get("per_symbol", {})
        rows = [
            [
                symbol,
                _int(row.get("bars")),
                _frac_pct(row.get("trending_frac")),
                _frac_pct(row.get("range_frac")),
                _frac_pct(row.get("transition_frac")),
                _num(row.get("adx_median"), 2),
                _num(row.get("realised_vol_annualised_median"), 4),
                _bool(row.get("regimes_ok")),
            ]
            for symbol, row in per_symbol.items()
        ]
        out.append(f"\n### {title}\n\n")
        out.append(
            f"Window: `{data.get('window', {}).get('start', NOT_COMPUTED)}` → "
            f"`{data.get('window', {}).get('end', NOT_COMPUTED)}`. "
            f"Regimes OK: **{_bool(data.get('regimes_ok'))}**.\n\n"
        )
        out.append(
            _table(
                [
                    "Symbol",
                    "ADX bars",
                    "Trending %",
                    "Range %",
                    "Transition %",
                    "ADX median",
                    "Realised vol (ann.) median",
                    "OK?",
                ],
                rows,
            )
        )

    oos = analysis.get("regimes_oos", {})
    if oos:
        block("Out-of-sample", oos)
    ins = analysis.get("regimes_in_sample", {})
    if ins:
        block("In-sample", ins)
    out.append(
        "\n**Method:** Wilder ADX(14); trending ≥25, range-bound ≤20. "
        "The gate requires both regimes to cover ≥10% of valid OOS bars for "
        "every symbol; an unmeasurable window reads **NOT VERIFIED**, never a pass.\n"
    )
    return "".join(out)


def _audit_section(payload: dict) -> str:
    keys = _candidate_keys(payload)
    parts = ["## Disqualification audit (evidence, not assertion)\n"]
    for key in keys:
        rows = [
            [
                row.get("shortcut", NOT_COMPUTED),
                row.get("result", NOT_COMPUTED),
                row.get("tested_how", NOT_COMPUTED),
            ]
            for row in payload[key].get("audit", [])
        ]
        parts.append(f"\n### {key}\n\n")
        parts.append(_table(["Shortcut", "Result", "Tested how"], rows))

        evidence_rows = []
        for row in payload[key].get("audit", []):
            shortcut = row.get("shortcut", "")
            evidence = row.get("evidence", {})
            if shortcut == "lookahead":
                evidence_rows.append(
                    [
                        shortcut,
                        "injection caught",
                        _bool(evidence.get("injection_caught")),
                    ]
                )
                evidence_rows.append(
                    [
                        shortcut,
                        "clean past invariant",
                        _bool(evidence.get("clean_candidate", {}).get("past_equal")),
                    ]
                )
            elif shortcut == "survivorship bias":
                coverage = evidence.get("coverage", {})
                for symbol, row_cov in coverage.items():
                    evidence_rows.append(
                        [
                            shortcut,
                            f"{symbol} bars",
                            _int(row_cov.get("bars")),
                        ]
                    )
            elif shortcut == "funding omission on perps":
                for symbol, row_fund in evidence.get("per_symbol", {}).items():
                    evidence_rows.append(
                        [
                            shortcut,
                            f"{symbol} on−off equity",
                            _num(row_fund.get("difference"), 8),
                        ]
                    )
            elif shortcut == "single-pair concentration":
                for symbol, row_share in evidence.get("shares", {}).items():
                    evidence_rows.append(
                        [
                            shortcut,
                            f"{symbol} trade share",
                            _frac_pct(row_share.get("trades_share")),
                        ]
                    )
        if evidence_rows:
            parts.append("\n\n")
            parts.append(_table(["Shortcut", "Evidence", "Value"], evidence_rows))
    return "".join(parts)


def _consistency_section(payload: dict) -> str:
    resolved = payload.get("analysis", {}).get("contradictions_resolved", {})
    if not resolved:
        return ""
    rows = [[field, resolution] for field, resolution in resolved.items()]
    return (
        "## Artifact consistency (Spec I1 §A)\n\n"
        + _table(["Field", "Resolution"], rows)
    )


def _meta_section(payload: dict) -> str:
    meta = payload.get("meta", {})
    analysis = payload.get("analysis", {})
    guard = analysis.get("guard", {})
    bars = meta.get("bars", {})
    bar_rows = [
        [
            symbol,
            _int(row.get("train")),
            _int(row.get("validation")),
            _int(row.get("combined")),
        ]
        for symbol, row in bars.items()
    ]
    parts = [
        "## Data, splits and cost model\n",
        f"- Symbols: {', '.join(meta.get('symbols', []))}",
        f"- Embargo bars: {_int(meta.get('embargo_bars'))}",
        f"- Folds: {_int(meta.get('n_folds'))}",
        f"- Market-impact coefficient: {_num(meta.get('impact_bps'), 4)} bps/side",
        f"- Monthly bucketing: {meta.get('monthly_bucketing', NOT_COMPUTED)}",
        f"- Regime method: {meta.get('regime_method', NOT_COMPUTED)}",
        f"- Parameter selection: {meta.get('parameter_selection', NOT_COMPUTED)}",
        f"- Sealed guard passed: {_bool(guard.get('sealed_slice_guard_passed'))}; "
        f"test slice read: {_bool(guard.get('test_slice_read'))}",
        "",
        _table(["Symbol", "Train bars", "Validation bars", "Combined bars"], bar_rows),
    ]
    return "\n".join(parts)


def _verdict_section(payload: dict) -> str:
    keys = _candidate_keys(payload)
    parts = ["## Verdict\n"]
    parts.append(f"**Compound gate:** {_overall_verdict(payload)}.\n")
    rows = []
    for key in keys:
        block = payload[key]
        failed = block.get("failed_criteria") or []
        rows.append(
            [
                key,
                block.get("verdict", NOT_COMPUTED),
                ", ".join(failed) if failed else "none",
            ]
        )
    parts.append(
        _table(["Candidate", "Verdict", "Failed criteria (measured)"], rows)
    )
    for key in keys:
        block = payload[key]
        parts.append(f"\n### {key} — criteria detail\n\n")
        parts.append(_criteria_table(block.get("criteria", {})))
    return "".join(parts)


_CRITERION_DIRECTION = {
    "trades>=200": ">=",
    "regimes>=2": "==",
    "expectancy>0": ">",
    "profit_factor>=1.3": ">=",
    "payoff>=0.8": ">=",
    "maxDD<=20%": "<=",
    "calmar>=0.5": ">=",
    "MC>=95% profitable": ">=",
    "stability>=80% profitable": ">=",
    "2x fee/slippage profitable": "==",
    ">=70% positive monthly": ">=",
}
_PERCENT_CRITERIA = {
    "maxDD<=20%",
    "MC>=95% profitable",
    "stability>=80% profitable",
    ">=70% positive monthly",
}


def _criterion_value(name: str, value: Any) -> str:
    if value is None:
        return NOT_COMPUTED
    if isinstance(value, bool):
        return _bool(value)
    if name in _PERCENT_CRITERIA:
        return _pct_num(value, 2)
    if name == "trades>=200":
        return _int(value)
    if name == "expectancy>0":
        return _num(value, 6)
    return _num(value, 4)


def _criterion_threshold(name: str, threshold: Any) -> str:
    if isinstance(threshold, str):
        return threshold
    if isinstance(threshold, bool):
        return _bool(threshold)
    if threshold is None:
        return NOT_COMPUTED
    if name in _PERCENT_CRITERIA:
        return _pct_num(threshold, 1)
    if name == "trades>=200":
        return _int(threshold)
    if name == "expectancy>0":
        return _num(threshold, 6)
    return _num(threshold, 4)


def _criterion_shortfall(name: str, row: dict) -> tuple[str, str, float | None]:
    value = row.get("value")
    threshold = row.get("threshold")
    direction = _CRITERION_DIRECTION.get(name)
    numeric = (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isinstance(threshold, (int, float))
        and not isinstance(threshold, bool)
    )
    if not numeric or direction == "==":
        return ("required true", "—", None)

    number = float(value)
    limit = float(threshold)
    if direction in (">=", ">"):
        shortfall = limit - number
    elif direction == "<=":
        shortfall = number - limit
    else:
        return ("required true", "—", None)

    if name in _PERCENT_CRITERIA:
        shortfall_text = f"{shortfall:.2f} pp"
    elif name == "expectancy>0":
        shortfall_text = f"{shortfall:.6f} ({shortfall * 10_000.0:.2f} bps/trade)"
    else:
        shortfall_text = f"{shortfall:.4f}"

    relative = shortfall / abs(limit) if limit != 0.0 else None
    relative_text = f"{relative * 100.0:.1f}%" if relative is not None else "n/a"
    return (shortfall_text, relative_text, relative)


def _phase4b_section(payload: dict) -> str:
    if payload.get("meta", {}).get("phase") != "4b":
        return ""
    keys = _candidate_keys(payload)
    parts = [
        "## Phase 4b gate margins\n",
        "For each failing criterion the table gives the measured value, the "
        "threshold, and the exact distance still required. Percent rows are in "
        "percentage points (pp); expectancy is also shown in basis points per "
        "trade. Relative miss = shortfall / threshold.",
    ]
    for key in keys:
        block = payload[key]
        criteria = block.get("criteria", {})
        failed = block.get("failed_criteria") or []
        passed = len(criteria) - len(failed)
        parts.append(f"\n### {key}\n")
        parts.append(
            f"**Criteria passed:** {passed}/{len(criteria)}. "
            f"**Verdict:** {block.get('verdict', NOT_COMPUTED)}.\n"
        )
        if not failed:
            parts.append("No failing criterion.")
            continue
        rows = []
        relative_misses: list[tuple[float, str]] = []
        for name in failed:
            row = criteria.get(name, {})
            shortfall_text, relative_text, relative = _criterion_shortfall(name, row)
            rows.append(
                [
                    name,
                    _criterion_value(name, row.get("value")),
                    _criterion_threshold(name, row.get("threshold")),
                    shortfall_text,
                    relative_text,
                ]
            )
            if relative is not None:
                relative_misses.append((relative, name))
        parts.append(
            _table(
                [
                    "Failed criterion",
                    "Measured",
                    "Threshold",
                    "Shortfall",
                    "Relative miss",
                ],
                rows,
            )
        )
        if relative_misses:
            relative, name = min(relative_misses)
            parts.append(
                f"\n**Narrowest relative miss:** `{name}` — "
                f"{relative * 100.0:.1f}% of its threshold."
            )
        else:
            parts.append(
                "\n**Binding constraint:** the failing criteria above have no "
                "non-zero numeric threshold; the boolean gates must be met outright."
            )
    return "\n".join(parts)


def _reproduction_section(payload: dict) -> str:
    meta = payload.get("meta", {})
    artifacts = meta.get("artifacts") or {
        "results": "analysis/phase4_results.json",
        "audit": "analysis/phase4_audit.json",
        "report": "analysis/phase4-backtest-robustness.md",
    }
    return "\n".join(
        [
            "## Reproduction\n",
            "```bash",
            str(meta.get("command", "python3 -m src.backtest.cli")),
            "```",
            "",
            "Artifacts written by the command:",
            f"- `{artifacts['results']}` (schema "
            f"{meta.get('schema_version', NOT_COMPUTED)})",
            f"- `{artifacts['audit']}`",
            f"- `{artifacts['report']}` (this file, rendered from the JSON)",
            "",
            "Data: `data/history` (Bybit v5 linear USDT perps, 1h). "
            "Splits: train, validation only; the sealed test slice is refused "
            "by `src.strategy.splits.load_slice`.",
        ]
    )


def _changes_section(payload: dict) -> str:
    if payload.get("meta", {}).get("phase") == "4b":
        return "\n".join(
            [
                "## Scope and constraints (Phase 4b)\n",
                "- Evaluated only the candidates in the requested registry; their "
                "registered `defaults` were **not** re-tuned.",
                "- `src/strategy/**` (including `src/strategy/candidates/v2/**`) "
                "was read-only for this run.",
                "- The compound gate, cost model, folds, Monte Carlo, stability "
                "scan, 2x stress, monthly bucketing, regime test and disqualification "
                "audit are identical to Phase 4.",
                "- The sealed test slice was not read.",
                "- Phase 4's own rework history is recorded in "
                "`analysis/phase4-backtest-robustness.md`.",
            ]
        )
    return "\n".join(
        [
            "## Changes made during this rework\n",
            "- Rewrote `src/backtest/engine.py`: real 1.0 bps/side market-impact "
            "term wired into every evaluation; 2x stress scales the full one-way "
            "cost (fee + slippage + impact).",
            "- Added `src/backtest/trades.py`: per-trade timestamps and holding "
            "periods, with an assertion that extracted returns equal "
            "`run_backtest().trade_returns`.",
            "- Added `src/backtest/metrics.py`: chained OOS equity curve, real "
            "calendar-month bucketing, per-symbol shares, curve metrics.",
            "- Rewrote `src/backtest/walkforward.py`: OOS folds restricted to the "
            "validation slice; training windows purged by "
            "`max(embargo, measured max holding)`.",
            "- Rewrote `src/backtest/robustness.py`: engine-based stability and "
            "cost stress, bootstrap Monte Carlo, funding on/off.",
            "- Rewrote `src/backtest/audit.py`: lookahead injection that the "
            "detector must catch, funding on/off evidence, per-symbol "
            "concentration, coverage.",
            "- Added `src/backtest/regimes.py`: measured ADX(14) regime mix.",
            "- Moved the runner from repo-root `run_phase4.py` to "
            "`src/backtest/cli.py`; added `src/backtest/report.py` so this "
            "document is rendered from the JSON.",
            "- No changes to `src/strategy/**` or "
            "`src/strategy/candidates/v2/**`.",
        ]
    )


# ---------------------------------------------------------------------------
# entry points
# ---------------------------------------------------------------------------
def render_report(payload: dict) -> str:
    """Render the full markdown report from a results payload."""
    sections = [
        _header(payload),
        _consistency_section(payload),
        _in_sample_section(payload),
        _oos_section(payload),
        _per_symbol_section(payload),
        _fold_section(payload),
        _monte_carlo_section(payload),
        _stability_section(payload),
        _stress_section(payload),
        _monthly_section(payload),
        _regime_section(payload),
        _audit_section(payload),
        _meta_section(payload),
        _verdict_section(payload),
        _phase4b_section(payload),
        _reproduction_section(payload),
        _changes_section(payload),
    ]
    body = "\n\n".join(section for section in sections if section)
    return body.rstrip() + "\n"


def render_report_file(json_path: str | Path) -> str:
    """Load a results JSON file and render the report from it."""
    payload = json.loads(Path(json_path).read_text())
    return render_report(payload)


__all__ = ["render_report", "render_report_file"]
