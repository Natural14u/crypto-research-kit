# Phase D1 spec — spot dataset + basis series

**Run:** `run_a144a57d51a4` · **ADR:** `docs/decisions/ADR-002-delta-neutral-engine.md`
**Depends on:** GATE-1′ (human) — do not start before it is resolved `approve*`.
**Owner of this lane:** one worker, one worktree. Writes only the files listed in §4.

---

## 1. Goal

Produce the data foundation for delta-neutral funding capture on **Bybit, single venue**:

1. a spot OHLCV dataset for BTCUSDT and ETHUSDT that is provably distinct from the linear-perp
   dataset, and
2. a lookahead-safe spot-vs-perp **basis series** with rolling 3σ widening statistics.

No strategy, ledger, execution or risk code in this phase.

## 2. Context the worker must not re-derive

- The `category` plumbing defect is already fixed (commit-free, on disk): `src/data/pipeline.py`
  forwards `category=`, refuses spot+funding, and refuses cross-category overwrite. Six tests in
  `tests/data/test_pipeline_category.py`. `tests/data` = 70 passed. Do not "fix" it again.
- `data/history` holds linear perps: BTCUSDT 56,976 bars / 7,123 funding; ETHUSDT 48,624 bars /
  6,513 funding. `category: linear`. **Do not modify it.**
- Split dates (authoritative, `src/strategy/splits.py`): train `2021-06-01..2024-01-01`,
  validation `2024-01-01..2025-07-01`, **test sealed `2025-07-01..2026-10-01`**.
- Spot listing dates differ from perp listing dates. A pre-listing window must be reported as a
  leading gap, never forward-filled silently.

## 3. Work

### 3.1 Build the spot dataset

```
python3 -m src.data build \
  --start 2021-06-01 --end 2026-10-01 \
  --symbols BTCUSDT,ETHUSDT --timeframes 1h \
  --category spot --no-funding \
  --data-root data/spot
```

Then `verify` and a second independent build compared with `reproduce`. Record
`dataset_sha256`, row counts, and any leading gaps per symbol.

### 3.2 Basis module — `src/data/basis.py`

Pure functions over two bar partitions:

- `align_spot_perp(spot, perp) -> aligned frame` on `open_time_ms`, inner join, **no forward fill**;
  report the number of unmatched bars per side.
- `basis_bps = (perp_close / spot_close - 1) * 1e4`, plus a `basis_bps` series with
  `decimal`-safe arithmetic (float is acceptable if documented).
- `rolling_sigma(basis, window)` and `widening_events(basis, k=3.0)` returning event timestamps;
  the σ estimate at time *t* must use only bars with `close_time_ms <= t` (no centred window, no
  future leak).
- `basis_summary(...) -> dict` with mean, sd, p1, p99, min, max, 1d and 7d change sd, worst/best
  1d and 7d change, and the count/rate of 3σ widening events.

All functions take explicit arrays or a loader-provided frame; none read the sealed slice.

### 3.3 Wire into the loader

Expose the basis series through the existing `as_of`-bounded loader path so a later backtest cannot
accidentally read a future spot bar. If that requires a new function in `loader.py`, add it there
with the same close-time visibility rule.

### 3.4 Tests — `tests/data/test_basis.py`

At minimum:

1. alignment drops unmatched bars and reports the counts (construct a 2-bar hole on each side);
2. basis sign convention: perp above spot → positive bps;
3. 3σ detector fires on a synthetic 4σ jump and not on stationary noise (fixed seed);
4. **lookahead regression:** a future basis spike must not change any statistic computed with
   `as_of` before the spike, and the test must fail if the close-time bound is removed;
5. `basis_summary` returns the documented keys and no NaN for a clean window;
6. spot/perp partition checksums differ (guard against the §2 defect regressing).

## 4. File ownership

**May create/modify**

- `data/spot/**`
- `src/data/basis.py`
- `src/data/loader.py` (additive only; do not change existing signatures)
- `src/data/__init__.py` (export only)
- `tests/data/test_basis.py`
- `analysis/phaseD1-spot-basis.md` (report)
- `analysis/phaseD1-basis.json` (machine numbers)

**Must not touch**

- `data/history/**`, `data/market/**`
- `src/strategy/**`, `src/backtest/**`, `tests/strategy/**`, `tests/backtest/**`
- `docs/**`, `analysis/STATUS.md`, `analysis/phase0-matrix.md` (coordinator writes those)
- `candidates/**`

## 5. Acceptance criteria

| Check | Requirement |
|---|---|
| `python3 -m pytest tests/data -q` | all pass, ≥76 tests |
| `python3 -m src.data verify --data-root data/spot` | `ok: true`, no problems |
| `reproduce` on the spot config | `identical: true`, identical `dataset_sha256` |
| Spot vs perp | partition checksums differ; at least one test asserts it |
| Lookahead | test exists and is shown to fail when the close-time bound is removed |
| Sealed slice | never read; state the guard check in the report |
| Report provenance | every table rendered from `phaseD1-basis.json`; no hand-typed numbers |
| Reproducibility | the exact commands are in the report |

## 6. Report shape

`analysis/phaseD1-spot-basis.md`:

1. commands run, exit codes;
2. dataset provenance: sha256, rows, first/last timestamp, leading gaps per symbol;
3. basis table per symbol (mean, sd, tails, 1d/7d change, 3σ event count);
4. what could not be measured and why;
5. acceptance checklist with evidence.

Machine numbers go to `analysis/phaseD1-basis.json`; the report is rendered from it.

## 7. Failure protocol

If any of the following occurs, stop and report rather than work around it:

- spot history has a gap the `reject` policy refuses and the gap is not a known listing date;
- spot and perp timestamps do not align on the same grid;
- the basis σ is implausibly small (e.g. exactly zero) — that is the 2026-11-10 defect class;
- reproducing the build is not byte-identical.
