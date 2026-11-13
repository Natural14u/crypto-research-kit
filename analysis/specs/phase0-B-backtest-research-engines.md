## Spec B — Backtesting & research engines

**Target**
`candidates/vectorbt/`, `candidates/backtrader/`, `candidates/Lean/`, `candidates/TradeMaster/`

**Change**
Produce `analysis/phase0-B-backtest-research-engines.md`: a comparative evaluation of
these four as the **research / backtesting engine** of the trading system. For each
repository answer every question in *Required questions* below with cited evidence, then
assign a verdict of `backbone` / `supporting-library` / `reject` with a one-sentence reason.

**Constraints**
- `candidates/` is **read-only**. Do not modify, format, or run any tool that writes there.
- Do not `pip install`, do not run a backtest, do not download market data.
  This is a static source reading task.
- Every factual claim cites `path:line` relative to the repo root. A claim you cannot
  cite must be labeled `HYPOTHESIS:` in the text.
- A backtest engine that **cannot be shown to have no lookahead** is disqualified as a
  `backbone` on that basis alone. Say so explicitly if you find a leak vector.
- Note the license file and quote the license identifier.
- Do not analyze repositories outside your four.

**Ownership**
You own exactly one file: `analysis/phase0-B-backtest-research-engines.md`. You may
create no other file, modify no source, and touch no other repo.

**Observable acceptance**
- `analysis/phase0-B-backtest-research-engines.md` exists and contains:
  1. A comparison table with columns:
     `Repo | Language | License | Vectorized | Event-driven | Walk-forward | Purged/CV | Fees+Slippage | Funding | Multi-asset | Param sweep | Verdict`
  2. A `## Required questions` section answering every question below with at least one
     `path:line` citation each.
  3. A `## Evidence` subsection per repository (minimum 5 citations each).
  4. A `## Recommendation` naming the preferred research engine and the single strongest
     reason, plus the one risk that would disqualify it.
- `## Lookahead audit` — an explicit subsection per repository stating where signal is
  computed vs where it is consumed, with the citation that proves no future bar is
  visible at decision time. If you cannot prove it, write `CANNOT PROVE` and cite why.
- `worker_done` is sent with `--report-path analysis/phase0-B-backtest-research-engines.md`.

**Required questions** (answer all)
1. Is the engine **vectorized** (whole-array, NumPy/Numba) or **event-driven** (bar-by-bar
   loop)? Cite the core loop. Which one do we need for a fast parameter sweep, and which
   for realistic intrabar execution?
2. Is there a built-in **walk-forward** splitter, and a **purged/embargoed** cross
   validator (no label leakage across the train/test boundary)? Cite it.
3. How are **fees, slippage, and perpetual funding** modeled? Cite the parameter and
   where it is applied. Which of the three is missing, if any?
4. How is **position sizing** defined (fixed fractional, Kelly, risk-per-trade, custom)?
5. Is there a **parameter sweep / optimizer** built in, and what are its inputs?
6. How many **strategies are shipped** in the repo, and how much of the value of the repo
   is the bundled strategy library versus the engine? Give file counts.
7. What is the **performance ceiling** — a vectorized engine that takes 3 hours for one
   backtest is disqualifying for a research loop. Cite the benchmark scripts or docs.
8. How easy is it to plug a **custom strategy class** written outside the repo? Cite the
   base class / registration point.
9. What is the Python version support and dependency weight?

---

