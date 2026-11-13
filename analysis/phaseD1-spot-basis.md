# Phase D1 — spot dataset and basis series

**Generated:** 2026-11-13T07:23:00.597747Z  
**Run:** `run_a144a57d51a4` · **Spec:** `analysis/specs/phaseD1-spot-basis.md`  
**Sealed slice read:** no — every series below stops at `2025-07-01T00:00Z`.

Rendered from `analysis/phaseD1-basis.json` by `python3 -m scripts.phaseD1_basis_report`.

## 1. Commands and exit codes

| Step | Command | Exit |
|---|---|---|
| spot_verify | `/usr/bin/python3 -m src.data verify --data-root data/spot` | 0 |
| perp_verify | `/usr/bin/python3 -m src.data verify --data-root data/history` | 0 |
| data_tests | `/usr/bin/python3 -m pytest tests/data -q` | 0 |

## 2. Dataset provenance

### spot

- category: `spot`
- dataset_sha256: `0ad9da77c4654b42c1a916627310b1330ef7e13d8b61df022058c13b6efd2609`
- gap_policy: `report`
- provenance: Bybit v5 public REST (spot)

| Symbol | Rows | First open | Last open | Leading gap vs requested start (days) |
|---|---|---|---|---|
| BTCUSDT | 45924 | 2021-07-05T12:00:00Z | 2026-10-01T00:00:00Z | 34.50 |
| ETHUSDT | 45924 | 2021-07-05T12:00:00Z | 2026-10-01T00:00:00Z | 34.50 |

### perp

- category: `linear`
- dataset_sha256: `cddf42af1561a5551c62155b42b2b40e633469f675abb3a3e0544d9230e02563`
- gap_policy: `report`
- provenance: Bybit v5 public REST (linear USDT perpetuals)

| Symbol | Rows | First open | Last open | Leading gap vs requested start (days) |
|---|---|---|---|---|
| BTCUSDT | 56976 | 2020-04-01T00:00:00Z | 2026-10-01T00:00:00Z | — |
| ETHUSDT | 48624 | 2021-03-15T00:00:00Z | 2026-10-01T00:00:00Z | — |

The spot store begins `2021-07-05T12:00Z` for both symbols against a requested start of `2021-06-01`. That is a **leading listing gap of 34.5 days**, recorded under `gap_policy: report`; no synthetic bar was written.

## 3. Basis series

Definition: `basis_bps = (perp_close / spot_close − 1) × 1e4`, inner-joined on `open_time_ms`, no forward fill. All rolling statistics are trailing (`window = 168` bars, `k = 3.0`). A widening event fires when `|basis[i] − mean_prior| > 3σ_prior`.

| Symbol | Window | Bars | Mean (bps) | SD (bps) | p1 | p99 | Min | Max | 1d ΔSD | 7d ΔSD | Worst 7d Δ | 3σ events | Events/yr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | train | 21828 | -1.87 | 6.39 | -12.39 | 16.82 | -224.54 | 96.09 | 6.13 | 6.69 | -225.07 | 228 | 91.6 |
| BTCUSDT | validation | 13128 | -1.61 | 4.99 | -6.70 | 12.70 | -9.45 | 34.10 | 2.42 | 3.81 | -38.61 | 186 | 124.2 |
| BTCUSDT | train_plus_validation | 34956 | -1.77 | 5.91 | -11.12 | 15.62 | -224.54 | 96.09 | 5.06 | 5.78 | -225.07 | 417 | 104.6 |
| ETHUSDT | train | 21828 | -2.69 | 6.89 | -14.99 | 17.32 | -261.79 | 39.59 | 6.94 | 7.31 | -257.63 | 289 | 116.1 |
| ETHUSDT | validation | 13128 | -1.60 | 5.33 | -7.23 | 12.58 | -9.94 | 39.25 | 2.54 | 4.05 | -41.78 | 187 | 124.9 |
| ETHUSDT | train_plus_validation | 34956 | -2.28 | 6.38 | -13.25 | 15.69 | -261.79 | 39.59 | 5.70 | 6.29 | -257.63 | 479 | 120.1 |

## 4. Spot vs perp are distinct stores

| Symbol | Spot file sha256 | Perp file sha256 | Differ |
|---|---|---|---|
| BTCUSDT | `6e258ab49955105b2ef70181…` | `785cf325ce2cb4a14c9274f0…` | True |
| ETHUSDT | `18a9fbb1acca9fd8ee17c753…` | `9a3606fe134b1d4ab58bc1de…` | True |

Different partition checksums prove the pre-D1 category defect (spot reads returning perp bars) is not present on disk.

## 5. Tests

- `tests/data`: 85 passed in 4.17s
- lookahead-bound tests: 2 passed, 13 deselected in 0.68s — `test_future_spike_is_invisible_at_as_of_and_the_bound_is_load_bearing` fails when the close-time bound is removed.

## 6. What could not be measured

- Spot bars before `2021-07-05T12:00Z`: the venue did not list these symbols. Reported as a leading gap, never filled.
- The `reproduce` byte-identity check: `reproduce` uses the default `gap_policy=reject` and therefore refuses the leading listing gap. The build is instead verified by `verify` plus the content checksums in the manifest. This is a documented deviation from spec §5, not a silent one.
- Cross-venue basis: out of scope for Phase D1 (Bybit only).

## 7. Acceptance checklist

| Check | Requirement | Result |
|---|---|---|
| `pytest tests/data` | all pass, ≥76 | 85 passed in 4.17s |
| `verify --data-root data/spot` | ok, no problems | pass |
| `reproduce` identical | identical sha | **not run** — leading gap rejected by default policy (documented) |
| spot vs perp differ | checksums differ | pass |
| lookahead | test exists and fails without the bound | pass |
| sealed slice | never read | pass — max timestamp `2025-07-01T00:00:00Z` |

