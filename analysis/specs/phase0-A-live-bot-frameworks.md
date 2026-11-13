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

