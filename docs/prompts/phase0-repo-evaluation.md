# Phase 0 — Repository Evaluation

Four independent workers, one wave, no dependencies. Each produces one report.
Each must read the **source**, not the marketing.

All paths are relative to `/home/natural/projects/crypto-trading-team`.

---

## Spec A — Live-trading bot frameworks

**Target**
`candidates/freqtrade/`, `candidates/hummingbot/`, `candidates/jesse/`

**Change**
Produce `analysis/phase0-A-live-bot-frameworks.md`: a comparative evaluation of these
three as the **live execution shell** of the trading system. For each repository answer
every question in *Required questions* below with cited evidence, then assign a verdict
of `backbone` / `supporting-library` / `reject` with a one-sentence reason.

**Constraints**
- `candidates/` is **read-only**. Do not modify, format, or run any tool that writes there.
- Do not `pip install`, do not build, do not start a bot, do not contact any exchange.
  This is a static source reading task.
- Every factual claim cites `path:line` relative to the repo root. A claim you cannot
  cite must be labeled `HYPOTHESIS:` in the text.
- Distinguish **present in the code** from **mentioned in the README**. Only the former
  counts toward the verdict.
- Note the license file and quote the license identifier. If a dependency's license is
  non-permissive, name it.
- Do not compare against repositories outside your three. Phase 0 Spec B/D cover those.

**Ownership**
You own exactly one file: `analysis/phase0-A-live-bot-frameworks.md`. You may create
no other file, modify no source, and touch no other repo. If you believe another spec's
repo is relevant, note it in your report — do not analyze it.

**Observable acceptance**
- `analysis/phase0-A-live-bot-frameworks.md` exists and contains:
  1. A comparison table with columns:
     `Repo | Language | License | Exchange support | Perp/futures | Strategy coupling | Backtest engine | Dry-run fidelity | Live exec | Extensibility | Verdict`
  2. A `## Required questions` section where every one of the questions below has an
     answer with at least one `path:line` citation.
  3. A `## Evidence` subsection per repository (minimum 5 citations each).
  4. A final `## Recommendation` naming one repository as the preferred execution
     shell and the single strongest reason, plus the one risk that would disqualify it.
- The report contains no sentence asserting a capability that is not cited.
- `worker_done` is sent with `--report-path analysis/phase0-A-live-bot-frameworks.md`.

**Required questions** (answer all)
1. Can the strategy logic be **replaced or driven from outside** the framework — i.e. can
   an external Python process feed signals in, or is the strategy welded into the
   framework's own plugin/class system? Cite the extension point.
2. Which exchanges are implemented? Cite the concrete exchange module directory.
3. Are perpetual futures supported, and is **funding rate** accounted for in PnL? Cite it.
4. What does "dry run" actually do — a local simulator, or a real exchange testnet?
   Cite the implementation. This decides whether it can serve as the paper-trading phase.
5. What is the oldest supported Python version, and how heavy is the dependency set?
6. Is there a test suite? Give the test file count and the framework's own CI config path.
7. What is the operational risk profile of a live run (kill switches, position limits,
   dry-run-to-live promotion path, log/alerting)?
8. Could this repo be vendored and modified, or does it depend on a hosted control plane
   that we would not have?

---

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

## Spec C — AI / LLM / RL decision layers

**Target**
`candidates/TradingAgents/`, `candidates/FinRL/`

**Change**
Produce `analysis/phase0-C-ai-rl-decision-layers.md`: an evaluation of these two as the
**decision layer** that sits above the strategy engine. For each repository answer every
question in *Required questions* below with cited evidence, then assign a verdict of
`backbone` / `supporting-library` / `reject` with a one-sentence reason.

**Constraints**
- `candidates/` is **read-only**. Do not modify, format, or run any tool that writes there.
- Do not `pip install`, do not download models, do not call any LLM or API, do not run a
  training loop. This is a static source reading task.
- Every factual claim cites `path:line` relative to the repo root. A claim you cannot
  cite must be labeled `HYPOTHESIS:` in the text.
- Be explicit about **what data the model actually consumes** and **how a decision is
  produced** — text/LLM reasoning, a trained policy, or a fitted statistical model.
  These have very different latency, cost, and reproducibility profiles.
- Note the license file and quote the license identifier. Check whether a bundled model
  weight or a vendor LLM API is required and whether that creates a runtime dependency.
- Do not analyze repositories outside your two.

**Ownership**
You own exactly one file: `analysis/phase0-C-ai-rl-decision-layers.md`. You may create no
other file, modify no source, and touch no other repo.

**Observable acceptance**
- `analysis/phase0-C-ai-rl-decision-layers.md` exists and contains:
  1. A comparison table with columns:
     `Repo | Approach | Model/API needed | Input data | Output | Latency profile | Determinism | Trainable offline | Verdict`
  2. A `## Required questions` section answering every question below with at least one
     `path:line` citation each.
  3. A `## Evidence` subsection per repository (minimum 5 citations each).
  4. A `## Recommendation` naming the preferred decision layer and the single strongest
     reason, plus the one risk that would disqualify it.
  5. A `## Overfitting risk` subsection: what in this design invites a model that
     looks good in-sample and dies out-of-sample, and what would have to be done to
     detect that.
- `worker_done` is sent with `--report-path analysis/phase0-C-ai-rl-decision-layers.md`.

**Required questions** (answer all)
1. What is the decision mechanism in one sentence — LLM chain-of-thought, RL policy,
   supervised model, or classical model? Cite the class/function that produces the signal.
2. What **input data** does it consume (OHLCV, news, sentiment, social, on-chain, funding,
   order book)? Cite the prompt template or the feature builder.
3. What **external service or model weights** does it need at inference time? If an
   LLM API is required, name the provider and where the call is made. Is there a
   fully-offline path?
4. Is the output a **discrete action** (buy/sell/hold) or a continuous allocation? Cite
   the action space.
5. Is the pipeline **deterministic** given a seed? Where is the seed set, if anywhere?
6. Is there a **built-in backtest and evaluation harness**, and does it include
   walk-forward or only in-sample? Cite the evaluation script.
7. What is the **inference latency** implied by the design (number of LLM calls per
   decision, per bar)? Cite the agent graph or loop.
8. How many **LLM calls per decision** does the default configuration make? This sets
   the cost model for live trading.
9. Can the decision layer emit its signal into an **external execution engine** over a
   simple interface (file, socket, HTTP, callback)? Cite the integration point.
10. What is the state of the project — is the default configuration runnable end-to-end,
    and are there pinned model versions?

---

## Spec D — Exchange connectivity & execution infrastructure

**Target**
`candidates/ccxt/`, `candidates/StockSharp/`

**Change**
Produce `analysis/phase0-D-exchange-connectivity.md`: an evaluation of these two as the
**exchange connectivity and order-execution layer**. For each repository answer every
question in *Required questions* below with cited evidence, then assign a verdict of
`backbone` / `supporting-library` / `reject` with a one-sentence reason.

**Constraints**
- `candidates/` is **read-only**. Do not modify, format, or run any tool that writes there.
- Do not `pip install`, do not authenticate to any exchange, do not place any order, do
  not call a public API. This is a static source reading task.
- Every factual claim cites `path:line` relative to the repo root. A claim you cannot
  cite must be labeled `HYPOTHESIS:` in the text.
- `ccxt` is a large generated/uniform codebase — cite the **exchange implementation
  file** for each claim about a specific exchange, not a generic README statement.
- Note the license file and quote the license identifier.
- Do not analyze repositories outside your two.

**Ownership**
You own exactly one file: `analysis/phase0-D-exchange-connectivity.md`. You may create no
other file, modify no source, and touch no other repo.

**Observable acceptance**
- `analysis/phase0-D-exchange-connectivity.md` exists and contains:
  1. A comparison table with columns:
     `Repo | Language | License | Exchange count | Perp support | Order types | WebSocket | Rate limit handling | Testnet support | Verdict`
  2. A `## Required questions` section answering every question below with at least one
     `path:line` citation each.
  3. A `## Evidence` subsection per repository (minimum 5 citations each).
  4. A `## Recommendation` naming the preferred connectivity layer and the single
     strongest reason, plus the one risk that would disqualify it.
  5. A `## Exchange coverage for our intended universe` table: for the exchanges this
     project plausibly targets (Binance, Bybit, OKX, Coinbase, Kraken, Hyperliquid,
     dYdX), mark each as `implemented / partial / absent` with the implementing file
     path as evidence.
- `worker_done` is sent with `--report-path analysis/phase0-D-exchange-connectivity.md`.

**Required questions** (answer all)
1. How many exchanges are implemented, and how is that list maintained? Cite the
   directory or registry.
2. Are **perpetual futures** (swap contracts) supported, and can funding rate and
   mark/index price be fetched? Cite it.
3. What **order types** are supported (market, limit, stop, stop-limit, OCO, reduce-only,
   post-only)? Cite the unified API method names.
4. Is **WebSocket** streaming available, and is it used for order-book/trade updates or
   only for tickers? Cite the streaming module.
5. How are **rate limits** handled — per-exchange limit maps, retry, backoff? Cite the
   mechanism.
6. Is **testnet** support per-exchange, and how is it selected? Cite the configuration
   path.
7. How is a **new or custom exchange** added — is there a base class to subclass, or is
   it codegen? This decides whether we can support a venue the library does not ship.
8. What is the **error/exception model** — typed errors, a generic exception, or raw
   dicts? Cite the exception hierarchy. This determines how much defensive code our
   execution layer needs.
9. What is the **latency and architecture** of order placement — synchronous REST,
   async, batched? Cite the implementation.
10. What is the maintenance posture — release cadence, CI, and whether a stale exchange
    implementation is a realistic risk?
