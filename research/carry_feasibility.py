"""GATE-3' carry feasibility study (pre-registered 2026-11-10).

This is a *research* simulator, not the D2 event-driven engine.  It exists to
answer one question before any engine code is written: does any of the four
pre-registered policies clear all twelve fixed criteria?

Design decisions that are binding (see ``analysis/gate3prime-preregistration.md``):

* Bybit only, spot (``data/spot``) + linear USDT perp (``data/history``).
* 1h bars, visibility bounded by bar **close** time.
* Long ``N`` USDT spot, short ``N`` USDT perp at entry, committed capital
  ``1.33 N`` (margin ``m = 0.33``, i.e. 3x on the perp leg, isolated).
* Trailing-only signals: a decision taken at the close of bar ``i`` uses
  funding settlements with ``funding_time_ms <= close_time_ms`` and basis
  statistics whose window closes strictly before bar ``i``.
* The sealed test slice ``2025-07-01 .. 2026-10-01`` is never read.

Nothing here is fitted.  The thresholds are the ones written down before any
result existed.
"""

from __future__ import annotations

import dataclasses
import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

from src.data import load, load_basis
from src.data.basis import DEFAULT_WINDOW, widening_events

DAY_MS = 86_400_000
HOUR_MS = 3_600_000
WEEK_MS = 7 * DAY_MS
YEAR_DAYS = 365.0

EVAL_START = datetime(2024, 1, 1, tzinfo=timezone.utc)
EVAL_END = datetime(2025, 7, 1, tzinfo=timezone.utc)

SPOT_ROOT = Path("data/spot")
PERP_ROOT = Path("data/history")

#: Committed-capital multiplier: 1 N spot + 0.33 N margin.
CAPITAL_MULT = 1.33
MARGIN_FRAC = 0.33
MAINT_MARGIN_RATE = 0.005
LEVERAGE = 1.0 / MARGIN_FRAC  # 3.03x on the perp leg

#: Pre-registered round-trip cost tiers (4 legs, on notional N).
COST_TIERS = (43.0, 60.0, 80.0)
BASE_COST_BPS = 43.0

ENTRY_THRESHOLD_ANN = 0.25
MIN_HOLD_DAYS = {"B": 7.0, "C": 14.0}
BASIS_K = 3.0
LIQ_BREACH = 0.15
LIQ_MIN = 0.20
DRAWDOWN_HALT = 0.03


# ----------------------------------------------------------------------------
# Data containers
# ----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SymbolData:
    symbol: str
    open_ms: np.ndarray
    close_ms: np.ndarray
    spot_close: np.ndarray
    perp_close: np.ndarray
    funding_ms: np.ndarray
    funding_rate: np.ndarray
    basis_bps: np.ndarray
    basis_sigma: np.ndarray
    basis_event: np.ndarray


@dataclass(slots=True)
class RoundTrip:
    symbol: str
    entry_ms: int
    exit_ms: int
    entry_spot: float
    entry_perp: float
    exit_spot: float
    exit_perp: float
    notional: float
    carry_usd: float
    basis_usd: float
    fees_usd: float
    total_usd: float
    capital: float
    min_liq_distance: float
    min_portfolio_distance: float
    exit_reason: str

    @property
    def hold_days(self) -> float:
        return (self.exit_ms - self.entry_ms) / DAY_MS

    @property
    def return_on_capital(self) -> float:
        return self.total_usd / self.capital

    @property
    def return_on_notional(self) -> float:
        return self.total_usd / self.notional

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "entry": _iso(self.entry_ms),
            "exit": _iso(self.exit_ms),
            "hold_days": round(self.hold_days, 4),
            "carry_bps": round(self.carry_usd / self.notional * 1e4, 4),
            "basis_bps_pnl": round(self.basis_usd / self.notional * 1e4, 4),
            "fees_bps": round(self.fees_usd / self.notional * 1e4, 4),
            "total_bps_notional": round(self.total_usd / self.notional * 1e4, 4),
            "total_ret_capital": round(self.return_on_capital, 8),
            "min_liq_distance": round(self.min_liq_distance, 6),
            "min_portfolio_distance": round(self.min_portfolio_distance, 6),
            "exit_reason": self.exit_reason,
        }


# ----------------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------------


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def load_symbol(symbol: str) -> SymbolData:
    """Load spot, perp and funding strictly visible before the sealed slice."""
    # as_of == eval_end means no bar with close_time > 2025-07-01 enters.
    spot = load(
        symbol,
        "1h",
        EVAL_START,
        EVAL_END,
        as_of=EVAL_END,
        data_root=SPOT_ROOT,
    )
    perp = load(
        symbol,
        "1h",
        EVAL_START,
        EVAL_END,
        as_of=EVAL_END,
        data_root=PERP_ROOT,
    )
    basis = load_basis(
        symbol,
        "1h",
        EVAL_START,
        EVAL_END,
        as_of=EVAL_END,
        spot_data_root=SPOT_ROOT,
        perp_data_root=PERP_ROOT,
    )

    spot_by_open = {b.open_time_ms: b for b in spot.bars}
    perp_by_open = {b.open_time_ms: b for b in perp.bars}
    common = sorted(set(spot_by_open) & set(perp_by_open))
    if not common:
        raise RuntimeError(f"{symbol}: no aligned spot/perp bars")

    open_ms = np.asarray(common, dtype=np.int64)
    spot_close = np.asarray([spot_by_open[t].close for t in common], dtype=np.float64)
    perp_close = np.asarray([perp_by_open[t].close for t in common], dtype=np.float64)
    close_ms = open_ms + HOUR_MS

    # Basis is computed on the same aligned grid (load_basis aligns internally).
    if basis.open_time_ms.size != open_ms.size or not np.array_equal(basis.open_time_ms, open_ms):
        raise RuntimeError(f"{symbol}: basis grid does not match bar grid")

    from src.data.basis import rolling_sigma

    sigma = rolling_sigma(basis, DEFAULT_WINDOW)
    mean = np.full(basis.basis_bps.size, np.nan)
    v = basis.basis_bps
    windows = np.lib.stride_tricks.sliding_window_view(v, DEFAULT_WINDOW)
    mean[DEFAULT_WINDOW:] = windows[:-1].mean(axis=1)
    with np.errstate(invalid="ignore"):
        event = np.zeros(v.size, dtype=bool)
        valid = np.isfinite(sigma) & (sigma > 0)
        event[valid] = np.abs(v[valid] - mean[valid]) > BASIS_K * sigma[valid]

    funding_ms = np.asarray([f.funding_time_ms for f in perp.funding], dtype=np.int64)
    funding_rate = np.asarray([f.funding_rate for f in perp.funding], dtype=np.float64)

    return SymbolData(
        symbol=symbol,
        open_ms=open_ms,
        close_ms=close_ms,
        spot_close=spot_close,
        perp_close=perp_close,
        funding_ms=funding_ms,
        funding_rate=funding_rate,
        basis_bps=v,
        basis_sigma=sigma,
        basis_event=event,
    )


# ----------------------------------------------------------------------------
# Signals
# ----------------------------------------------------------------------------


def trailing_funding_ann_vec(
    funding_ms: np.ndarray, funding_rate: np.ndarray, close_ms: np.ndarray, lookback_days: float = 7.0
) -> np.ndarray:
    """Vectorised annualised realised funding over the trailing window per bar."""
    cum = np.concatenate([[0.0], np.cumsum(funding_rate)])
    edge_hi = np.searchsorted(funding_ms, close_ms, side="right")
    edge_lo = np.searchsorted(funding_ms, close_ms - int(lookback_days * DAY_MS), side="right")
    totals = cum[edge_hi] - cum[edge_lo]
    has = edge_hi > edge_lo
    out = np.full(close_ms.size, np.nan, dtype=np.float64)
    out[has] = totals[has] * (YEAR_DAYS / lookback_days)
    return out


def trailing_funding_ann(data: SymbolData, idx: int, lookback_days: float = 7.0) -> float:
    """Annualised realised funding over the ``lookback_days`` ending at bar ``idx``."""
    t = int(data.close_ms[idx])
    lo = t - int(lookback_days * DAY_MS)
    hi = int(np.searchsorted(data.funding_ms, t, side="right"))
    lo_i = int(np.searchsorted(data.funding_ms, lo, side="right"))
    if hi <= lo_i:
        return float("nan")
    total = float(np.sum(data.funding_rate[lo_i:hi]))
    return total * (YEAR_DAYS / lookback_days)


def cost_ann_over_hold(round_trip_bps: float, hold_days: float) -> float:
    return (round_trip_bps / 1e4) * (YEAR_DAYS / hold_days)


def _funding_sign_flip_3(funding_ms: np.ndarray, rates: np.ndarray, t_ms: int) -> bool:
    """True when the last three settlements at or before ``t_ms`` are all negative."""
    idx = int(np.searchsorted(funding_ms, t_ms, side="right"))
    if idx < 3:
        return False
    return bool(np.all(rates[idx - 3 : idx] < 0.0))


# ----------------------------------------------------------------------------
# Single-symbol simulation (policies A, B, C)
# ----------------------------------------------------------------------------


def simulate_symbol(
    data: SymbolData,
    policy: str,
    *,
    notional: float = 1_000_000.0,
    round_trip_bps: float = BASE_COST_BPS,
    funding_override: np.ndarray | None = None,
) -> tuple[list[RoundTrip], np.ndarray, np.ndarray]:
    """Run policy A/B/C on one symbol.  Returns (trips, equity, times)."""
    capital = notional * CAPITAL_MULT
    entry_cost = notional * (round_trip_bps / 2.0) / 1e4
    exit_cost = notional * (round_trip_bps / 2.0) / 1e4

    rates = data.funding_rate if funding_override is None else funding_override
    ann_series = trailing_funding_ann_vec(data.funding_ms, rates, data.close_ms)

    min_hold = MIN_HOLD_DAYS.get(policy, 0.0)
    # Entry must recover the full round trip over the minimum hold, and clear
    # the directive's 25% floor.
    entry_thr = max(ENTRY_THRESHOLD_ANN, cost_ann_over_hold(round_trip_bps, min_hold or 1.0))
    # Exit compares *future* 7-day carry against the *marginal* cost of leaving
    # (the exit legs only; the entry cost is already sunk).
    exit_be = cost_ann_over_hold(round_trip_bps / 2.0, 7.0) if min_hold else 0.0

    trips: list[RoundTrip] = []
    equity = np.empty(data.close_ms.size, dtype=np.float64)
    equity[:] = capital
    equity_realised = capital

    in_pos = False
    entry_idx = 0
    qty_spot = qty_perp = 0.0
    entry_spot = entry_perp = 0.0
    carry = 0.0
    funding_cursor = 0
    min_liq = 1.0
    min_port = 1.0

    n = data.close_ms.size
    peak_equity = capital

    def close_position(i: int, reason: str) -> None:
        nonlocal in_pos, equity_realised, carry, funding_cursor, min_liq, min_port
        sp, pp = data.spot_close[i], data.perp_close[i]
        spot_pnl = qty_spot * (sp - entry_spot)
        basis_pnl = qty_perp * (entry_perp - pp)  # short perp
        gross_pnl = spot_pnl + basis_pnl + carry
        fees = entry_cost + exit_cost
        # ``entry_cost`` was already deducted from realised equity at entry; the
        # incremental equity change on exit is therefore gross minus exit cost.
        equity_realised += gross_pnl - exit_cost
        trips.append(
            RoundTrip(
                symbol=data.symbol,
                entry_ms=int(data.close_ms[entry_idx]),
                exit_ms=int(data.close_ms[i]),
                entry_spot=float(entry_spot),
                entry_perp=float(entry_perp),
                exit_spot=float(sp),
                exit_perp=float(pp),
                notional=notional,
                carry_usd=float(carry),
                basis_usd=float(spot_pnl + basis_pnl),
                fees_usd=float(fees),
                total_usd=float(gross_pnl - fees),
                capital=capital,
                min_liq_distance=float(min_liq),
                min_portfolio_distance=float(min_port),
                exit_reason=reason,
            )
        )
        in_pos = False
        carry = 0.0
        min_liq = 1.0
        min_port = 1.0

    # Funding settlements strictly after entry are credited as they arrive.
    def accrue_funding(i: int) -> None:
        nonlocal carry, funding_cursor
        if not in_pos:
            return
        t_lo = int(data.close_ms[entry_idx])
        t_hi = int(data.close_ms[i])
        pay = 0.0
        j = funding_cursor
        while j < data.funding_ms.size and data.funding_ms[j] <= t_hi:
            if data.funding_ms[j] > t_lo:
                mark = data.perp_close[i]
                pay += rates[j] * qty_perp * mark
            j += 1
        funding_cursor = j
        carry += pay

    for i in range(n):
        t = int(data.close_ms[i])

        # Accrue funding that settled during this bar.
        if in_pos:
            accrue_funding(i)
            liq_price = entry_perp * (1.0 + 1.0 / LEVERAGE - MAINT_MARGIN_RATE)
            dist = (liq_price - data.perp_close[i]) / data.perp_close[i]
            min_liq = min(min_liq, dist)
            mtm_now = equity_realised + qty_spot * (data.spot_close[i] - entry_spot) + qty_perp * (entry_perp - data.perp_close[i]) + carry
            maint = MAINT_MARGIN_RATE * qty_perp * data.perp_close[i]
            notional_now = qty_perp * data.perp_close[i]
            min_port = min(min_port, (mtm_now - maint) / notional_now)

        if policy == "A":
            if not in_pos and i == 0:
                in_pos = True
                entry_idx = i
                entry_spot, entry_perp = data.spot_close[i], data.perp_close[i]
                qty_spot = notional / entry_spot
                qty_perp = notional / entry_perp
                funding_cursor = 0
                carry = 0.0
                min_liq = 1.0
                min_port = 1.0
                equity_realised -= entry_cost
                entry_fee_paid = True
            elif in_pos and i == n - 1:
                close_position(i, "end_of_eval")
            equity[i] = equity_realised
            if in_pos:
                sp, pp = data.spot_close[i], data.perp_close[i]
                equity[i] = equity_realised + qty_spot * (sp - entry_spot) + qty_perp * (entry_perp - pp) + carry
            continue

        ann = float(ann_series[i])

        if not in_pos:
            if (
                math.isfinite(ann)
                and ann > entry_thr
                and not data.basis_event[i]
                and i < n - 1
            ):
                in_pos = True
                entry_idx = i
                entry_spot, entry_perp = data.spot_close[i], data.perp_close[i]
                qty_spot = notional / entry_spot
                qty_perp = notional / entry_perp
                funding_cursor = 0
                carry = 0.0
                min_liq = 1.0
                min_port = 1.0
                equity_realised -= entry_cost
        else:
            hold_days = (t - int(data.close_ms[entry_idx])) / DAY_MS
            reason = None
            if i == n - 1:
                reason = "end_of_eval"
            elif min_liq < LIQ_BREACH:
                reason = "liquidation_buffer"
            elif _funding_sign_flip_3(data.funding_ms, rates, t):
                reason = "funding_sign_flip_3"
            elif data.basis_event[i]:
                reason = "basis_widening_3sigma"
            else:
                mtm = equity_realised
                mtm += qty_spot * (data.spot_close[i] - entry_spot)
                mtm += qty_perp * (entry_perp - data.perp_close[i])
                mtm += carry
                if mtm < peak_equity * (1.0 - DRAWDOWN_HALT):
                    reason = "drawdown_halt"
                elif hold_days >= min_hold and ann < exit_be:
                    reason = "funding_below_breakeven"
            if reason:
                close_position(i, reason)

        equity[i] = equity_realised
        if in_pos:
            sp, pp = data.spot_close[i], data.perp_close[i]
            equity[i] = equity_realised + qty_spot * (sp - entry_spot) + qty_perp * (entry_perp - pp) + carry
        if equity[i] > peak_equity:
            peak_equity = equity[i]

    # Close any dangling position at the final bar for accounting completeness.
    if in_pos:
        close_position(n - 1, "forced_final")

    return trips, equity, data.close_ms.copy()


# ----------------------------------------------------------------------------
# Pooled rotation (policy D)
# ----------------------------------------------------------------------------


def simulate_rotation(
    datasets: dict[str, SymbolData],
    *,
    notional: float = 1_000_000.0,
    round_trip_bps: float = BASE_COST_BPS,
    funding_override: dict[str, np.ndarray] | None = None,
) -> tuple[list[RoundTrip], np.ndarray, np.ndarray]:
    """Policy D: hold the single highest-yielding asset, rotate immediately."""
    capital = notional * CAPITAL_MULT
    entry_cost = notional * (round_trip_bps / 2.0) / 1e4
    exit_cost = notional * (round_trip_bps / 2.0) / 1e4

    symbols = sorted(datasets)
    # All symbols share the same hourly grid (built from the same venue).
    base = datasets[symbols[0]]
    if any(not np.array_equal(datasets[s].close_ms, base.close_ms) for s in symbols):
        raise RuntimeError("rotation requires an identical hourly grid across symbols")

    n = base.close_ms.size
    rates = {s: (datasets[s].funding_rate if funding_override is None else funding_override[s]) for s in symbols}

    ann = {s: trailing_funding_ann_vec(datasets[s].funding_ms, rates[s], datasets[s].close_ms) for s in symbols}

    trips: list[RoundTrip] = []
    equity = np.empty(n, dtype=np.float64)
    equity_realised = capital

    held: str | None = None
    entry_idx = 0
    qty_spot = qty_perp = 0.0
    entry_spot = entry_perp = 0.0
    carry = 0.0
    funding_cursor = 0
    min_liq = 1.0
    min_port = 1.0

    def close(spot_symbol: str, i: int, reason: str) -> None:
        nonlocal equity_realised, carry, held, min_liq, min_port
        d = datasets[spot_symbol]
        sp, pp = d.spot_close[i], d.perp_close[i]
        spot_pnl = qty_spot * (sp - entry_spot)
        basis_pnl = qty_perp * (entry_perp - pp)
        gross_pnl = spot_pnl + basis_pnl + carry
        fees = entry_cost + exit_cost
        equity_realised += gross_pnl - exit_cost
        trips.append(
            RoundTrip(
                symbol=spot_symbol,
                entry_ms=int(d.close_ms[entry_idx]),
                exit_ms=int(d.close_ms[i]),
                entry_spot=float(entry_spot),
                entry_perp=float(entry_perp),
                exit_spot=float(sp),
                exit_perp=float(pp),
                notional=notional,
                carry_usd=float(carry),
                basis_usd=float(spot_pnl + basis_pnl),
                fees_usd=float(fees),
                total_usd=float(gross_pnl - fees),
                capital=capital,
                min_liq_distance=float(min_liq),
                min_portfolio_distance=float(min_port),
                exit_reason=reason,
            )
        )
        held = None
        carry = 0.0
        min_liq = 1.0
        min_port = 1.0

    def open_(sym: str, i: int) -> None:
        nonlocal held, entry_idx, qty_spot, qty_perp, entry_spot, entry_perp, carry, funding_cursor, min_liq, min_port, equity_realised
        d = datasets[sym]
        held = sym
        entry_idx = i
        entry_spot, entry_perp = d.spot_close[i], d.perp_close[i]
        qty_spot = notional / entry_spot
        qty_perp = notional / entry_perp
        funding_cursor = 0
        carry = 0.0
        min_liq = 1.0
        min_port = 1.0
        equity_realised -= entry_cost

    for i in range(n):
        t = int(base.close_ms[i])

        if held is not None:
            d = datasets[held]
            pay = 0.0
            j = funding_cursor
            while j < d.funding_ms.size and d.funding_ms[j] <= t:
                if d.funding_ms[j] > int(d.close_ms[entry_idx]):
                    pay += rates[held][j] * qty_perp * d.perp_close[i]
                j += 1
            funding_cursor = j
            carry += pay

            liq_price = entry_perp * (1.0 + 1.0 / LEVERAGE - MAINT_MARGIN_RATE)
            dist = (liq_price - d.perp_close[i]) / d.perp_close[i]
            min_liq = min(min_liq, dist)
            mtm_now = equity_realised + qty_spot * (d.spot_close[i] - entry_spot) + qty_perp * (entry_perp - d.perp_close[i]) + carry
            maint = MAINT_MARGIN_RATE * qty_perp * d.perp_close[i]
            min_port = min(min_port, (mtm_now - maint) / (qty_perp * d.perp_close[i]))

        # Rank by trailing annualised funding; policy D rotates to any higher one.
        ranking = sorted(
            (s for s in symbols if math.isfinite(ann[s][i])),
            key=lambda s: ann[s][i],
            reverse=True,
        )
        best = ranking[0] if ranking else None
        positive = best is not None and ann[best][i] > 0

        if held is not None:
            if i == n - 1:
                close(held, i, "end_of_eval")
            elif not positive:
                close(held, i, "funding_not_positive")
            elif best != held and ann[best][i] > ann[held][i]:
                close(held, i, "rotate")
                if i < n - 1:
                    open_(best, i)
        else:
            if positive and i < n - 1:
                open_(best, i)

        equity[i] = equity_realised
        if held is not None:
            d = datasets[held]
            sp, pp = d.spot_close[i], d.perp_close[i]
            equity[i] = equity_realised + qty_spot * (sp - entry_spot) + qty_perp * (entry_perp - pp) + carry

    return trips, equity, base.close_ms.copy()


# ----------------------------------------------------------------------------
# Metrics
# ----------------------------------------------------------------------------


def _daily_equity(equity: np.ndarray, times_ms: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    day = (times_ms // DAY_MS) * DAY_MS
    uniq, idx = np.unique(day, return_index=False), None
    # last sample per day
    last_idx = {}
    for k, d in enumerate(day):
        last_idx[int(d)] = k
    days = np.array(sorted(last_idx), dtype=np.int64)
    vals = np.array([equity[last_idx[int(d)]] for d in days], dtype=np.float64)
    return days, vals


def _max_drawdown(vals: np.ndarray) -> float:
    peak = np.maximum.accumulate(vals)
    dd = vals / peak - 1.0
    return float(np.min(dd))


def _rolling_worst_return(vals: np.ndarray, days: np.ndarray, window_days: int) -> float:
    if vals.size < 2:
        return float("nan")
    worst = float("inf")
    j = 0
    for i in range(vals.size):
        target = days[i] - window_days * DAY_MS
        while j < i and days[j] < target:
            j += 1
        if days[j] <= target:
            r = vals[i] / vals[j] - 1.0
            worst = min(worst, r)
    return float(worst) if math.isfinite(worst) else float("nan")


def _rolling_worst_drawdown(vals: np.ndarray, days: np.ndarray, window_days: int) -> float:
    if vals.size < 2:
        return float("nan")
    worst = 0.0
    j = 0
    for i in range(vals.size):
        target = days[i] - window_days * DAY_MS
        while j < i and days[j] < target:
            j += 1
        if days[j] > target:
            j = max(0, j - 1)
        seg = vals[j : i + 1]
        if seg.size >= 2:
            worst = min(worst, _max_drawdown(seg))
    return float(worst)


def _month_returns(vals: np.ndarray, days: np.ndarray) -> list[float]:
    months: dict[tuple[int, int], list[float]] = {}
    for d, v in zip(days, vals):
        dt = datetime.fromtimestamp(int(d) / 1000.0, tz=timezone.utc)
        months.setdefault((dt.year, dt.month), []).append(v)
    out = []
    for key in sorted(months):
        arr = months[key]
        if len(arr) >= 2:
            out.append(arr[-1] / arr[0] - 1.0)
    return out


def bootstrap_p5(trips: Iterable[RoundTrip], *, n_resamples: int = 10_000, seed: int = 12345) -> float:
    rets = np.array([t.return_on_capital for t in trips], dtype=np.float64)
    if rets.size == 0:
        return float("nan")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, rets.size, size=(n_resamples, rets.size))
    totals = rets[idx].sum(axis=1)
    return float(np.percentile(totals, 5.0))


@dataclass(slots=True)
class PolicyResult:
    policy: str
    symbol: str
    cost_bps: float
    trips: list[RoundTrip]
    equity: np.ndarray
    times_ms: np.ndarray
    capital: float
    metrics: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "policy": self.policy,
            "symbol": self.symbol,
            "cost_bps": self.cost_bps,
            "metrics": self.metrics,
            "round_trips": [t.to_dict() for t in self.trips],
        }


def evaluate(
    policy: str,
    symbol: str,
    trips: Sequence[RoundTrip],
    equity: np.ndarray,
    times_ms: np.ndarray,
    capital: float,
) -> dict:
    days, vals = _daily_equity(equity, times_ms)
    total_return = float(vals[-1] / vals[0] - 1.0) if vals.size > 1 else 0.0
    span_days = max((int(times_ms[-1]) - int(times_ms[0])) / DAY_MS, 1e-9)
    apy = float((1.0 + total_return) ** (YEAR_DAYS / span_days) - 1.0) if total_return > -1 else -1.0

    carry = sum(t.carry_usd for t in trips)
    basis = sum(t.basis_usd for t in trips)
    fees = sum(t.fees_usd for t in trips)
    totals = sum(t.total_usd for t in trips)

    positive = [t for t in trips if t.total_usd > 0]
    holds = np.array([t.hold_days for t in trips], dtype=np.float64)

    month_rets = _month_returns(vals, days)

    liq_dists = [t.min_liq_distance for t in trips]

    metrics = {
        "net_total_return": total_return,
        "net_apy": apy,
        "span_days": span_days,
        "decomposition": {
            "carry_usd": carry,
            "basis_usd": basis,
            "fees_usd": fees,
            "total_usd": totals,
            "sum_check_usd": carry + basis - fees,
        },
        "round_trips": len(trips),
        "mean_hold_days": float(np.mean(holds)) if holds.size else None,
        "median_hold_days": float(np.median(holds)) if holds.size else None,
        "pct_round_trips_net_positive": (len(positive) / len(trips)) if trips else None,
        "max_drawdown": _max_drawdown(vals),
        "worst_rolling_30d_drawdown": _rolling_worst_drawdown(vals, days, 30),
        "pct_months_net_positive": (sum(1 for r in month_rets if r > 0) / len(month_rets)) if month_rets else None,
        "months_count": len(month_rets),
        "worst_rolling_90d_return": _rolling_worst_return(vals, days, 90),
        "min_liquidation_distance": min(liq_dists) if liq_dists else None,
        "liquidation_breaches_below_15pct": sum(1 for d in liq_dists if d < LIQ_BREACH),
        "min_portfolio_margin_distance": min((t.min_portfolio_distance for t in trips), default=None),
        "portfolio_margin_breaches_below_15pct": sum(1 for t in trips if t.min_portfolio_distance < LIQ_BREACH),
        "bootstrap_p5_total_return": bootstrap_p5(trips),
        "exit_reasons": _count_reasons(trips),
    }
    return metrics


def _count_reasons(trips: Sequence[RoundTrip]) -> dict[str, int]:
    out: dict[str, int] = {}
    for t in trips:
        out[t.exit_reason] = out.get(t.exit_reason, 0) + 1
    return out


# ----------------------------------------------------------------------------
# Pooled equity for A/B/C
# ----------------------------------------------------------------------------


def pooled_series(results: Sequence[PolicyResult]) -> tuple[np.ndarray, np.ndarray, float]:
    if len(results) == 1:
        return results[0].equity.copy(), results[0].times_ms.copy(), results[0].capital
    times = results[0].times_ms
    norm = np.zeros(times.size, dtype=np.float64)
    for r in results:
        if not np.array_equal(r.times_ms, times):
            raise RuntimeError("pooled series requires identical grids")
        norm += r.equity / r.capital
    norm /= len(results)
    capital = results[0].capital
    return norm * capital, times, capital


# ----------------------------------------------------------------------------
# Stress reruns
# ----------------------------------------------------------------------------


def haircut_rates(rates: np.ndarray) -> np.ndarray:
    """Funding -50% haircut: positive carry halved, negative rates unchanged."""
    out = rates.copy()
    out[out > 0] *= 0.5
    return out


def sign_flip_rates(data: SymbolData, rates: np.ndarray, window_days: int = 30) -> np.ndarray:
    """Charge the historical worst (most negative) rate for 30 consecutive days."""
    if rates.size == 0:
        return rates.copy()
    intraday = rates[rates != 0]
    if intraday.size == 0:
        return rates.copy()
    worst_rate = float(np.min(intraday))

    # Locate the worst rolling 30-day funding window inside the evaluation span.
    lo_ms = int(EVAL_START.timestamp() * 1000)
    hi_ms = int(EVAL_END.timestamp() * 1000)
    best_start = lo_ms
    best_sum = float("inf")
    span = window_days * DAY_MS
    start = lo_ms
    while start + span <= hi_ms:
        mask = (data.funding_ms >= start) & (data.funding_ms < start + span)
        if mask.any():
            s = float(np.sum(rates[mask]))
            if s < best_sum:
                best_sum = s
                best_start = start
        start += DAY_MS

    out = rates.copy()
    out[(data.funding_ms >= best_start) & (data.funding_ms < best_start + span)] = worst_rate
    return out


# ----------------------------------------------------------------------------
# Orchestration
# ----------------------------------------------------------------------------


def run_all() -> dict:
    datasets = {s: load_symbol(s) for s in ("BTCUSDT", "ETHUSDT")}
    out: dict = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "eval_window": {"start": _iso(int(EVAL_START.timestamp() * 1000)), "end": _iso(int(EVAL_END.timestamp() * 1000))},
        "sealed_slice_read": False,
        "data": {
            s: {
                "bars": int(d.close_ms.size),
                "first_close": _iso(int(d.close_ms[0])),
                "last_close": _iso(int(d.close_ms[-1])),
                "funding_settlements": int(d.funding_ms.size),
                "basis_mean_bps": float(np.mean(d.basis_bps)),
                "basis_sd_bps": float(np.std(d.basis_bps)),
                "basis_3sigma_events": int(np.sum(d.basis_event)),
            }
            for s, d in datasets.items()
        },
        "policies": {},
    }

    for policy in ("A", "B", "C"):
        policy_block: dict = {}
        for cost in COST_TIERS:
            sym_results = []
            for sym, d in datasets.items():
                trips, eq, times = simulate_symbol(d, policy, round_trip_bps=cost)
                res = PolicyResult(policy, sym, cost, trips, eq, times, 1_000_000.0 * CAPITAL_MULT)
                res.metrics = evaluate(policy, sym, trips, eq, times, res.capital)
                sym_results.append(res)

            pooled_eq, pooled_times, pooled_cap = pooled_series(sym_results)
            pooled_metrics = evaluate(policy, "POOLED", [t for r in sym_results for t in r.trips], pooled_eq, pooled_times, pooled_cap)

            policy_block[str(cost)] = {
                "per_symbol": {r.symbol: r.to_dict() for r in sym_results},
                "pooled": {"policy": policy, "cost_bps": cost, "metrics": pooled_metrics},
            }

            if cost == BASE_COST_BPS:
                # Stresses only at the base cost tier.
                for stress_name, fn in (("funding_haircut_50pct", haircut_rates), ("funding_sign_flip_30d", None)):
                    sym_stress = []
                    for sym, d in datasets.items():
                        if fn is None:
                            ov = sign_flip_rates(d, d.funding_rate)
                        else:
                            ov = fn(d.funding_rate)
                        trips, eq, times = simulate_symbol(d, policy, round_trip_bps=cost, funding_override=ov)
                        m = evaluate(policy, sym, trips, eq, times, 1_000_000.0 * CAPITAL_MULT)
                        sym_stress.append({"symbol": sym, "metrics": m})
                        sym_results_stress = sym_stress
                    policy_block[str(cost)][stress_name] = sym_stress

        out["policies"][policy] = policy_block

    # Policy D pooled rotation at each cost tier.
    d_block: dict = {}
    for cost in COST_TIERS:
        trips, eq, times = simulate_rotation(datasets, round_trip_bps=cost)
        cap = 1_000_000.0 * CAPITAL_MULT
        metrics = evaluate("D", "POOLED", trips, eq, times, cap)
        d_block[str(cost)] = {"policy": "D", "cost_bps": cost, "metrics": metrics, "round_trips": [t.to_dict() for t in trips]}
        if cost == BASE_COST_BPS:
            for stress_name, mode in (("funding_haircut_50pct", "haircut"), ("funding_sign_flip_30d", "flip")):
                ov = {}
                for s, d in datasets.items():
                    ov[s] = haircut_rates(d.funding_rate) if mode == "haircut" else sign_flip_rates(d, d.funding_rate)
                trips_s, eq_s, times_s = simulate_rotation(datasets, round_trip_bps=cost, funding_override=ov)
                d_block[str(cost)][stress_name] = {
                    "metrics": evaluate("D", "POOLED", trips_s, eq_s, times_s, cap)
                }
    out["policies"]["D"] = d_block

    # ------------------------------------------------------------------
    # Diagnostics — explicitly NOT part of the gate.  They exist to show
    # which single modelling assumption binds, so a v2 pre-registration can
    # be written with eyes open.  They never change ``out["decision"]``.
    # ------------------------------------------------------------------
    diag: dict = {}
    for policy in ("B", "C"):
        rows = []
        for sym, d in datasets.items():
            nod = dataclasses.replace(d, basis_event=np.zeros_like(d.basis_event))
            trips, eq, times = simulate_symbol(nod, policy, round_trip_bps=BASE_COST_BPS)
            rows.append({"symbol": sym, "metrics": evaluate(policy, sym, trips, eq, times, 1_000_000.0 * CAPITAL_MULT)})
        diag.setdefault("no_basis_exit", {})[policy] = rows
    out["diagnostics_not_for_gate"] = diag

    out["criteria"] = score_criteria(out)
    out["decision"] = decide(out["criteria"])
    return out


# ----------------------------------------------------------------------------
# Gate scoring
# ----------------------------------------------------------------------------


CRITERIA = [
    ("net_apy_ge_8pct", "Net APY on committed capital at 43 bps >= 8.0%"),
    ("total_return_60bps_gt_0", "Net total return at 60 bps > 0"),
    ("round_trips_positive_ge_70pct", "Completed round trips net-positive >= 70%"),
    ("max_drawdown_le_5pct", "Max drawdown of hedged equity <= 5.0%"),
    ("worst_30d_drawdown_le_3pct", "Worst rolling 30-day drawdown <= 3.0%"),
    ("months_positive_ge_80pct", "Months net-positive >= 80%"),
    ("no_negative_90d_window", "No negative rolling 90-day window"),
    ("no_liq_breach_below_15pct", "Zero liquidation-distance breaches below 15%"),
    ("worst_liq_distance_ge_20pct", "Worst liquidation distance >= 20%"),
    ("sign_flip_net_ge_0", "Funding sign-flip stress net >= 0"),
    ("haircut_net_gt_0", "Funding -50% haircut net > 0"),
    ("bootstrap_p5_gt_0", "Bootstrap 5th-percentile total return > 0"),
]


def _get(block: dict, cost: float, key: str, default=None):
    return (block.get(str(cost)) or {}).get("metrics", {}).get(key, default)


def score_criteria(out: dict) -> dict:
    scored: dict = {}
    for policy in ("A", "B", "C", "D"):
        block = out["policies"][policy]
        base = block.get("pooled") if policy != "D" else block.get("43.0")

        def v(key, cost=43.0):
            if policy == "D":
                m = (block.get(str(cost)) or {}).get("metrics", {})
            else:
                m = (block.get(str(cost)) or {}).get("pooled", {}).get("metrics", {})
            return m.get(key)

        checks = []
        checks.append(("net_apy_ge_8pct", v("net_apy") is not None and v("net_apy") >= 0.08, v("net_apy")))
        checks.append(("total_return_60bps_gt_0", (v("net_total_return", 60.0) or 0) > 0, v("net_total_return", 60.0)))
        checks.append(("round_trips_positive_ge_70pct", v("pct_round_trips_net_positive") is not None and v("pct_round_trips_net_positive") >= 0.70, v("pct_round_trips_net_positive")))
        checks.append(("max_drawdown_le_5pct", v("max_drawdown") is not None and v("max_drawdown") >= -0.05, v("max_drawdown")))
        checks.append(("worst_30d_drawdown_le_3pct", v("worst_rolling_30d_drawdown") is not None and v("worst_rolling_30d_drawdown") >= -0.03, v("worst_rolling_30d_drawdown")))
        checks.append(("months_positive_ge_80pct", v("pct_months_net_positive") is not None and v("pct_months_net_positive") >= 0.80, v("pct_months_net_positive")))
        w90 = v("worst_rolling_90d_return")
        checks.append(("no_negative_90d_window", w90 is not None and w90 >= 0.0, w90))
        checks.append(("no_liq_breach_below_15pct", v("liquidation_breaches_below_15pct") == 0, v("liquidation_breaches_below_15pct")))
        checks.append(("worst_liq_distance_ge_20pct", v("min_liquidation_distance") is not None and v("min_liquidation_distance") >= 0.20, v("min_liquidation_distance")))

        if policy == "D":
            flip = (block.get("43.0") or {}).get("funding_sign_flip_30d", {}).get("metrics", {}).get("net_total_return")
            hair = (block.get("43.0") or {}).get("funding_haircut_50pct", {}).get("metrics", {}).get("net_total_return")
        else:
            flip = _stress_total(block, "funding_sign_flip_30d")
            hair = _stress_total(block, "funding_haircut_50pct")
        checks.append(("sign_flip_net_ge_0", flip is not None and flip >= 0.0, flip))
        checks.append(("haircut_net_gt_0", hair is not None and hair > 0.0, hair))
        p5 = v("bootstrap_p5_total_return")
        checks.append(("bootstrap_p5_gt_0", p5 is not None and p5 > 0.0, p5))

        passed = [cid for cid, ok, _ in checks if ok]
        failed = [cid for cid, ok, _ in checks if not ok]
        scored[policy] = {
            "checks": [{"id": cid, "passed": bool(ok), "value": val} for cid, ok, val in checks],
            "passed": passed,
            "failed": failed,
            "pass": len(failed) == 0,
        }
    return scored


def _stress_total(block: dict, stress_name: str) -> float | None:
    rows = (block.get(str(BASE_COST_BPS)) or {}).get(stress_name)
    if not rows:
        return None
    # Pooled stress total = average of the two symbol totals (50/50 capital).
    vals = [r["metrics"]["net_total_return"] for r in rows if r.get("metrics", {}).get("net_total_return") is not None]
    if not vals:
        return None
    return float(np.mean(vals))


def decide(scored: dict) -> dict:
    passing = [p for p, s in scored.items() if s["pass"]]
    return {
        "any_policy_passes": bool(passing),
        "passing_policies": passing,
        "action": "proceed_to_D2" if passing else "stop_before_engine",
    }


def main() -> int:
    result = run_all()
    out_path = Path("analysis/gate3prime-feasibility.json")
    out_path.write_text(json.dumps(result, indent=2, sort_keys=False))
    print(f"wrote {out_path}")

    for policy in ("A", "B", "C", "D"):
        s = result["criteria"][policy]
        print(f"\nPolicy {policy}: {'PASS' if s['pass'] else 'FAIL'}  "
              f"({len(s['passed'])}/12)")
        for c in s["checks"]:
            print(f"  {'ok ' if c['passed'] else 'FAIL'} {c['id']}: {c['value']}")
    print("\ndecision:", result["decision"])
    return 0 if result["decision"]["any_policy_passes"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
