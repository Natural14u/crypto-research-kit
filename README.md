# crypto-trading-team — research record

This repository is a **research record, not a trading system**. It contains the data pipeline,
point-in-time split guard, backtest harness, two pre-registered gates, and the measurements that
killed two trading premises. No engine code, no live keys, no orders.

**Status (2026-11-13): trading R&D is stopped.** Both research programs closed at a failed
pre-registered gate, and the owner has closed the project: this repository is retained as a
**research base**, not an active workspace
([ADR-003](docs/decisions/ADR-003-close-trading-rnd.md)). Nothing is deployed.
Read this page before touching anything.

## Products built from this record

- **Paid pre-registered strategy validation** — $750 per audit, first three at $500:
  [`docs/validation-service.md`](docs/validation-service.md).
- **Orca + Hermes agent cockpit template** — $299 template, $499 setup session, $699 bundle:
  [`docs/agent-cockpit/README.md`](docs/agent-cockpit/README.md).
- **Public landing page** — [`index.html`](index.html), served from the repository root via GitHub
  Pages. See [`LANDING_PAGE.md`](LANDING_PAGE.md) for publish and preview instructions. Intake uses
  the issue templates in `.github/ISSUE_TEMPLATE/`.
- **Payment** — direct stablecoin transfers, reconciled manually through the intake issues. Accepted
  assets and addresses are in [`docs/payments.md`](docs/payments.md).

No Parquet is published; Bybit redistribution terms must be checked before any data is shared.

---

## Bottom line

| Program | Best measured result | Gate | Why it failed |
|---|---|---|---|
| Directional 1h-perp | `asym-trend`: +0.89 bps/trade BTC, +5.56 bps ETH, PF ≈ 1.0 | GATE-3 **FAIL** | No gross edge above the 17 bps round-trip cost |
| Delta-neutral carry | static carry: **+11.06% APY, −0.30% max DD** | GATE-3′ **FAIL** | Isolated 3× perp margin liquidates through a bull market; the min-hold policies are uneconomic |

The consistent lesson across both: **turnover is the binding constraint.** The only structure that
made money net of costs was the one with *one round trip in eighteen months*. Any next experiment
should start from the cost hurdle, not from a signal.

---

## 1. Directional program (closed: GATE-3 FAIL)

Six candidates were built and measured out-of-sample on the validation slice
(`2024-01-01 .. 2025-07-01`) with a 17.0 bps round-trip (5.5 fee + 2.0 slippage + 1.0 impact,
each side). Zero candidates passed. Full evidence:
[`analysis/phase4b-v2-evaluation.md`](analysis/phase4b-v2-evaluation.md),
[`analysis/phase4b_results.json`](analysis/phase4b_results.json).

The decisive measurement was **gross edge vs the cost hurdle**:

| Candidate | Symbol | Gross bps/trade | Net bps/trade | Net PF |
|---|---|---|---|---|
| asym-trend | BTC | +15.91 | **+0.89** | 1.008 |
| asym-trend | ETH | +20.59 | **+5.56** | 1.038 |
| regime-switch | BTC | +1.73 | −13.27 | 0.611 |
| trend-breakout | BTC | +0.51 | −14.48 | 0.879 |

Only `asym-trend` had a gross edge larger than costs, and its net edge is statistically
indistinguishable from breakeven (PF ≈ 1.0) and flips sign between symbols. Five of six candidates
were cost-doomed, not overfit. A 59.3% win rate was also measured and still lost money — the
≥65% win-rate objective is not a standalone target.

Why the premise was paused: [`analysis/premise-reassessment.md`](analysis/premise-reassessment.md).

## 2. Delta-neutral carry program (closed: GATE-3′ FAIL)

Pre-registration, written before any result existed:
[`analysis/gate3prime-preregistration.md`](analysis/gate3prime-preregistration.md). Twelve fixed
criteria; any policy must clear all twelve. Result:
[`analysis/gate3prime-feasibility.md`](analysis/gate3prime-feasibility.md), rendered from
[`analysis/gate3prime-feasibility.json`](analysis/gate3prime-feasibility.json).

| Policy | Net APY (43 bps) | Trips net-positive | Criteria |
|---|---|---|---|
| A — static carry (enter 2024-01, hold) | **+11.06%** | 100% (2 trips) | **10/12** |
| B — min-hold 7 d | −0.68% | 34.4% | 3/12 |
| C — min-hold 14 d | −0.64% | 34.4% | 3/12 |
| D — as-written rotation (control) | −6.84% | 11.1% | 0/12 |

- **D is the harness-validity check and it behaved**: immediate rotation churns 72 round trips and
  loses money, reproducing the funding-only arithmetic (−1,047 bps over 146 BTC spells).
- **A fails only criteria 8 and 9**, the *isolated-margin* liquidation tests: a 3× isolated short
  perp is liquidated by the 2024–2025 rally (worst distance −49.6%). The same book on portfolio
  margin has a worst distance of 59.1% and zero breaches. The hedged equity path is excellent:
  0.30% max drawdown, all months positive, no negative 90-day window.
- **B/C fail on economics**: only ~9% of hours clear the 25% entry threshold, and even with the
  3σ exit disabled they reach only 1.97%/2.22% APY. The Phase-D1 level-based 3σ detector also
  fires on ~1.4% of hours (186/187 events in validation), ~3× the 0.41% assumed in the fit
  assessment — incompatible with a 7-day minimum hold.

**Owner decision (2026-11-13): honour the stop.** Gate `gate_b6b3c2e81cfe` resolved
`stop-per-preregistration`. No engine was built. See
[`analysis/STATUS.md`](analysis/STATUS.md) and
[`docs/decisions/ADR-002-delta-neutral-engine.md`](docs/decisions/ADR-002-delta-neutral-engine.md).

### The one positive anomaly, recorded

Static carry earns ~11%/yr on committed capital with ~0.3% drawdown because it captures the average
funding stream and pays one 43 bps round trip in eighteen months. It was rejected by the
pre-registered *model*, not by its economics. If the carry family is ever revisited, that is the
starting point — and it requires a **new dated pre-registration** with the two model choices
disclosed: portfolio/cross margin (or lower perp leverage) and a change-based, one-sided widening
detector with a re-entry cooldown. The twelve thresholds must not move.

---

## 3. What is reusable

| Asset | Where | Why it matters |
|---|---|---|
| Point-in-time data loader | `src/data/loader.py` | close-time visibility, no lookahead |
| Sealed-slice guard | `src/strategy/splits.py` | a test slice that research code cannot read |
| Cost model | `src/strategy/costs.py`, `research/carry_feasibility.py` | parameterised 43/60/80 bps tiers |
| Robustness harness | `src/backtest/` | purged walk-forward, bootstrap, stress |
| Spot + perp datasets | `data/spot`, `data/history` | built, checksummed, manifests committed |
| Basis module | `src/data/basis.py` | alignment, basis bps, trailing σ, 3σ events |
| Pre-registration template | `analysis/gate3prime-preregistration.md` | the process that made the results credible |

### Data

| Store | Category | Symbols | Bars | Dataset sha256 |
|---|---|---|---|---|
| `data/history` | linear perp + funding | BTCUSDT / ETHUSDT | 56,976 / 48,624 | `cddf42af1561a555…` |
| `data/spot` | spot | BTCUSDT / ETHUSDT | 45,924 / 45,924 | `0ad9da77c4654b42…` |

Bybit v5 only. Spot has a documented 34.5-day leading listing gap (records start 2021-07-05,
`gap_policy: report`, zero synthetic bars).

Splits (authoritative, `src/strategy/splits.py`):
`train 2021-06-01 .. 2024-01-01`, `validation 2024-01-01 .. 2025-07-01`,
**`test 2025-07-01 .. 2026-10-01` sealed — never read in either program**.

---

## 4. How to reproduce

Dependencies (installed): Python 3.12, `pydantic` 2.13, `pandas` 3.1, `numpy` 2.5, `duckdb` 1.5,
`aiohttp` 3.14, `websockets` 15.0, `pytest` 9.1. Exact pins are in `requirements.lock`.

```bash
# one-command verification: tests, data stores, determinism, links
bash scripts/check.sh

# tests — all four suites in one invocation
python3 -m pytest tests -q           # 148 passed

# data integrity
python3 -m src.data verify --data-root data/history
python3 -m src.data verify --data-root data/spot

# GATE-3' feasibility (deterministic; writes the JSON, then renders the report)
python3 -m research.carry_feasibility
python3 -m scripts.gate3prime_report

# Phase D1 spot/basis report
python3 -m scripts.phaseD1_basis_report
```

Freqtrade and ccxt are **not installed**. ADR-001's freqtrade spine was a paper decision,
superseded for the carry family by ADR-002.

---

## 5. Decisions and do-not-do list

Canonical state: [`analysis/STATUS.md`](analysis/STATUS.md). Architecture:
[`docs/decisions/ADR-001-stack-selection.md`](docs/decisions/ADR-001-stack-selection.md),
[`docs/decisions/ADR-002-delta-neutral-engine.md`](docs/decisions/ADR-002-delta-neutral-engine.md).

Do **not**, without a new explicit decision:

- reopen trading R&D — the project is closed (ADR-003); resuming needs a new owner decision *and*
  a new dated pre-registration;
- build `engine/`, install freqtrade/ccxt, or dispatch D2/D3;
- enable `openrouter` or `omniroute` (disabled until funded);
- probe Bybit testnet or create API keys (still `HYPOTHESIS`);
- read the sealed test slice;
- run another 1h directional sweep — that measurement is done;
- commit or push (standing directive: explicit approval required).

The record is closed as of commit `989b29a`. Corrections to factual errors are still allowed;
new research is not.
