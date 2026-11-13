# Phase D2 spec — ledger, event-driven simulator, risk, funding strategy

**Run:** `run_a144a57d51a4` · **ADR:** `docs/decisions/ADR-002-delta-neutral-engine.md`
**Depends on:** Phase D1 accepted **and** the feasibility study in
`analysis/gate3prime-preregistration.md` returning at least one feasible policy.
**Pre-registration is binding:** the thresholds in that document are fixed before this lane starts.

---

## 1. Goal

Build the **acceptance engine**: an event-driven simulator with a real two-leg ledger, the funding
strategy, and the risk rules — enough to evaluate GATE-3′ on the validation slice.

Out of scope for this lane (deliberately deferred, not dropped):
`engine/core/exchange_client.py` (async REST/WS) and `engine/execution/router.py` are **D3**, after
GATE-3′ passes. The async client cannot change the acceptance result; the simulator can.

## 2. Frozen interface contract

Both lanes and the later D3 work import these names. Field names are contractual.

```python
# engine/core/models.py  (pydantic v2, frozen models)
Category = Literal["spot", "linear"]

class Instrument(BaseModel):      # frozen
    symbol: str; venue: Literal["bybit"]; category: Category
    base: str; quote: str

class FundingQuote(BaseModel):    # frozen
    symbol: str; rate: float; next_funding_time_ms: int
    mark_price: float; best_bid: float; best_ask: float

class Position(BaseModel):        # frozen
    symbol: str; category: Category; size: float          # signed base units
    entry_price: float; mark_price: float
    liquidation_price: float | None; margin: float
    unrealized_pnl: float

class OrderRequest(BaseModel):    # frozen
    symbol: str; category: Category; side: Literal["buy", "sell"]
    qty: float; order_type: Literal["limit", "market"]
    price: float | None = None; post_only: bool = False
    reduce_only: bool = False; client_order_id: str

class Fill(BaseModel):            # frozen
    order_id: str; symbol: str; category: Category; qty: float
    price: float; fee: float; ts_ms: int

class AccountState(BaseModel):    # frozen
    cash: float; equity: float; margin_used: float
    realized_carry: float; realized_price_pnl: float; fees_paid: float
```

Reuse `src.data.Bar` and `src.data.FundingRate` — do not redefine them.

## 3. Ledger — `engine/core/ledger.py`

1. Holds spot inventory and perp positions in **separate books** and reports them separately.
2. `apply_fill(fill)` — updates size, average entry, cash, fees.
3. `apply_funding(mark_prices, funding_rate)` — for every open perp position:
   `payment = signed_size × mark_price × rate`, credited/debited to `cash`, accumulated in
   `realized_carry`. **Never** merged into price PnL.
4. `mark_to_market(prices)` — updates `equity`, unrealized PnL, and liquidation distance.
5. `delta(symbol)` returns `Δ_spot + Δ_perp` in base units; `assert_neutral(tol=1e-9)` raises
   `DeltaBreach` otherwise.
6. Decomposition invariant: `equity − initial_cash == realized_carry + realized_price_pnl +
   unrealized − fees_paid`, asserted after every event in the simulator.

Sign convention (unit-tested): positive funding rate → **shorts receive**, longs pay.

## 4. Risk — `engine/risk/manager.py`

- **Liquidation buffer:** distance = `|mark − liquidation| / mark` for each perp leg. Below **15%**
  → emergency deleverage (reduce the perp leg to the size that restores ≥20%, never add risk).
- **Basis widening:** trailing σ of the basis series over a configurable window (default 7 days),
  computed **only from bars closed at or before the decision time**. If the current basis change
  exceeds `k·σ` (default 3.0), block new entries and rebalancing for a cooldown (default 24h).
- **Leverage cap:** reject any order that would push margin usage above the configured cap.
- **Drawdown halt:** equity drawdown from peak above the cap → close both legs, stop trading.
- Every risk event is recorded with timestamp, rule, and input values; no silent actions.

## 5. Simulator — `engine/backtest/simulator.py`

Event order at each 1h step, strictly:

1. if a funding settlement falls in `(t_prev, t]`, call `ledger.apply_funding` with that bar's mark;
2. mark to market at the bar close;
3. evaluate risk rules (buffer, basis pause, drawdown);
4. evaluate exits;
5. evaluate entries **at the next bar's open** with costs — no same-bar fill;
6. record equity, positions, decomposition.

Rules:

- Entries use the signal from the closed bar only (`close_time_ms <= t`).
- Basis σ is trailing, never centred.
- Costs: extend `src/strategy/costs.py` semantics with `spot_fee_bps` and `perp_fee_bps`;
  default spot 10.0, perp 5.5, slippage 2.0/side, impact 1.0/side → **43.0 bps round trip**.
- A round trip = open both legs → close both legs. Its net return includes funding accrued while
  open, basis PnL, and all four legs' costs.
- Outputs: `SimResult` with round trips (entry/exit ts, net return, carry, basis, fees), daily
  equity, max DD, worst 30-day DD, monthly buckets, worst 90-day return, min liquidation distance,
  breach count, risk-event log.

## 6. Strategy — `engine/strategies/funding_arb.py`

- `scan(quotes) -> ranked list` by annualized net yield
  (`rate × 365×24 / interval_hours`), net of the four-leg cost over an assumed hold.
- `decide(state, quotes, now) -> list[OrderRequest]` implementing the **minimum-hold** policy:
  - entry above the configured annualized threshold after cost;
  - no rotation inside `min_hold_days` (default 7, configurable 14);
  - exit/rotate only when trailing realised annualized funding is below the cost-adjusted
    break-even, or a hard exit fires (`risk/manager`).
- The as-written immediate-rotation policy must **not** be the default. If implemented for the
  control arm, it is a separate class selected by an explicit flag.

## 7. Tests — `tests/engine/`

Mandatory, all offline:

1. funding sign: short perp + positive rate increases cash by `size×mark×rate`; long decreases it;
2. settlement counting: N settlements in a window → N funding events, none on the wrong bar;
3. delta invariant: equal-notional entry → `delta == 0` within tolerance; a 10% price move leaves
   the drift bounded and reported;
4. cash-flow identity from §3.6 holds across a scripted path;
5. liquidation buffer fires at 15% and deleverages to ≥20%, and never before 15%;
6. 3σ basis pause blocks entry on the event bar and through the cooldown;
7. **lookahead regression:** a future basis spike does not change the decision at `t`; the test
   must fail if the trailing window is replaced by a centred one;
8. cost decomposition sums to net round-trip return within 1e-9;
9. no live network: tests use fixtures only (`pytest-socket` or a transport guard);
10. static-carry cross-check: the simulator reproduces the feasibility study's static result
    within 1 bp; if it does not, report the gap rather than adjusting either side.

## 8. File ownership

**May create:** `engine/__init__.py`, `engine/core/{__init__,models,ledger}.py`,
`engine/backtest/{__init__,simulator,cli}.py`, `engine/risk/{__init__,manager}.py`,
`engine/strategies/{__init__,funding_arb}.py`, `tests/engine/**`,
`analysis/phaseD2-*.md`, `analysis/phaseD2-*.json`.

**May modify:** `src/strategy/costs.py` (additive: per-category fees, existing defaults unchanged).

**Must not touch:** `src/data/**`, `src/strategy/**` (except costs), `src/backtest/**`, `data/**`,
`docs/**`, `analysis/STATUS.md`, `candidates/**`, sealed test slice.

## 9. Acceptance

| Check | Requirement |
|---|---|
| `python3 -m pytest tests/engine -q` | all pass |
| `python3 -m pytest tests/data tests/strategy tests/backtest -q` (separately) | unchanged: 70 / 45 / 13 |
| Funding cash flow | proved by test, exact arithmetic, sign convention documented |
| Delta invariant | proved by test, tolerance stated |
| Lookahead | test exists and is shown failing under a centred window |
| CLI | `python3 -m engine.backtest.cli --policy minhold7 --cost-bps 43` emits JSON |
| Report | `analysis/phaseD2-engine.md` rendered from JSON; decomposition shown |
| Sealed slice | never read; guard check reported |
| Added dependencies | none beyond `pydantic`, `pandas`, `numpy` (already installed) |

## 10. Failure protocol

Stop and report, do not work around:

- the simulator cannot reproduce the feasibility study within 1 bp (that indicates the simulator or
  the study is wrong, and neither may be bent to match);
- the cash-flow identity fails on any event;
- a risk rule cannot be evaluated from available data (report **not computed**, which fails);
- implementing the minimum-hold policy requires a parameter not fixed in the pre-registration
  (that is a pre-registration change, not a worker decision).
