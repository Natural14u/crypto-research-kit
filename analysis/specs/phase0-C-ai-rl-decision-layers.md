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

