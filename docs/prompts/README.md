# Crypto Trading Team — Prompt Library

These are the **Orca task specs** the agent team executes. Orca's orchestration
contract requires every spec to be self-contained and to name five things. A spec
missing any of the five is not dispatchable.

## The task-spec contract

| Part | Question it answers | Failure mode it prevents |
|---|---|---|
| **Target** | Which files / component / environment are in scope? | Worker wanders outside its lane |
| **Change** | What concrete result must exist when you are done? | Worker reports activity instead of output |
| **Constraints** | What invariants, compatibility rules, and do-not-touch boundaries hold? | Worker breaks the build, rewrites shared code, or fakes evidence |
| **Ownership** | What may this worker edit, and where is the coordination boundary? | Two workers collide on the same file |
| **Observable acceptance** | What test / output / evidence proves completion? | Worker claims success with nothing to show |

## Dispatch rules (from the Orca orchestration guide)

1. **One Task = one Deliverable.** If a spec needs two files to be meaningful, split it.
2. **Parallel waves over deep chains.** Prefer independent waves. Do not build chains
   deeper than 3–4 steps.
3. **Evidence over assertion.** Every claim about a third-party repo must cite
   `path:line`. A claim that cannot be cited is a hypothesis, and must be labeled as one.
4. **Code, not marketing.** READMEs and docs are claims; source is evidence. When they
   disagree, the source wins and the disagreement is itself a finding.
5. **Never edit a candidate repo.** `candidates/` is a read-only corpus.
6. **No network in analysis workers.** Evaluation is offline against the local clone.
7. **Every worker ends with `worker_done`**, carrying both lifecycle IDs, an explicit
   `--outcome`, and `--report-path` pointing at the artifact it produced.
8. **No worker starts live trading.** Live trading requires a human-resolved gate.

## Phase map

| Phase | Deliverable | Gate before it starts |
|---|---|---|
| 0 | Repository evaluation matrix (4 parallel reports) | — |
| 1 | Architecture decision record | `GATE-1` user approves the backbone choice |
| 2 | Market data pipeline (no lookahead, reproducible) | `GATE-2` data provenance verified |
| 3 | Strategy lab (indicator ensemble, walk-forward) | — |
| 4 | Backtest + robustness suite (purged walk-forward, MC) | `GATE-3` robustness criteria met |
| 5 | Paper trading on a live exchange | `GATE-4` paper results confirm backtest |
| 6 | Live trading (small size) | `GATE-5` user explicitly authorizes capital |

## Files

- [`gates-and-acceptance.md`](gates-and-acceptance.md) — the gate definitions and the
  performance acceptance criteria. **Read this before writing any strategy code.**
- [`phase0-repo-evaluation.md`](phase0-repo-evaluation.md) — the 4 wave-1 specs (ready to dispatch).
- [`phase1-architecture-decision.md`](phase1-architecture-decision.md)
- [`phase2-data-pipeline.md`](phase2-data-pipeline.md)
- [`phase3-strategy-lab.md`](phase3-strategy-lab.md)
- [`phase4-backtest-robustness.md`](phase4-backtest-robustness.md)
- [`phase5-paper-trading.md`](phase5-paper-trading.md)
- [`phase6-live-trading.md`](phase6-live-trading.md)

## Dispatching one spec

```bash
# 1. create the Run once, and bind it
orca-ide orchestration run-create --objective "<run objective>" --json

# 2. start a worker directly from its spec (creates Task + Dispatch in one call)
orca-ide orchestration worker-start \
  --spec "$(cat docs/prompts/phase0-repo-evaluation.md | sed -n '/^## Spec A/,/^## Spec B/p')" \
  --worktree current --agent opencode --json

# 3. wait for the wave
orca-ide orchestration check --wait \
  --types "worker_done,escalation,question" --timeout-ms 900000 --json
```

`worker-start --spec` composes placement, terminal readiness, prompt injection, and
supervised resource ownership. Use `task-create` + `worker-start --task <id>` when the
wave has real dependencies or a retry.

## Outcome reality check

The performance target is **≥65% win rate**. Win rate alone is a trap: a strategy that
takes 1% per trade and eats a 40% drawdown has a 90% win rate and loses money. Every
performance gate in this library therefore scores win rate **together with** expectancy,
profit factor, drawdown, and robustness. See
[`gates-and-acceptance.md`](gates-and-acceptance.md) for the compound criteria. A
backtest that hits 65% win rate but fails the compound criteria **does not pass**.
