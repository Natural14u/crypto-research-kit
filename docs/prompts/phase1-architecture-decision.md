# Phase 1 — Architecture Decision Record

**Blocked by:** Phase 0 complete. **Gates:** creates GATE-1 (human).

**Target**
`docs/decisions/ADR-001-trading-stack.md` plus `docs/decisions/stack-diagram.md`.

**Change**
Produce one Architecture Decision Record that selects, from the Phase 0 matrix, the four
stack roles — **execution engine**, **research/backtest engine**, **decision layer**,
**exchange connectivity** — and specifies how they compose. It must resolve, for each
role, one of: `adopt`, `adopt-with-modifications`, `adopt-as-library`, `reject`, and
name the concrete upstream project, version tag, and license.

The ADR must also specify the **signal interface** between decision layer and execution
engine (the single most important boundary in the system), and the **data interface**
between the data pipeline and everything downstream.

**Constraints**
- Every selection must be traceable to a Phase 0 report citation (`file#section`) or to
  source evidence in `candidates/`. A preference with no evidence is not a decision.
- Do not write production code. This phase produces a decision, not an implementation.
- Do not select a role that no Phase 0 report marked `backbone` **without** explicitly
  writing the disagreement and why you overrode it. Overriding a `reject` requires a
  named, specific reason — "it looked good" is not a reason.
- Do not introduce a component that was not evaluated in Phase 0. If the matrix shows a
  gap (e.g. no candidate covers order-book imbalance), name the gap in a
  `## Gaps and what we will build ourselves` section and specify what we build.
- Prefer fewer components. A four-component stack with a clean boundary beats a
  six-component stack with a leaky one. Justify any added component against a named cost.
- Assume a single operator (one human, this machine), a Python-first team, and a
  monthly compute budget under $50. Any component that requires a hosted control plane
  or a GPU cluster is rejected on that basis and you must say so.

**Ownership**
You own exactly two files: `docs/decisions/ADR-001-trading-stack.md` and
`docs/decisions/stack-diagram.md`. You may read `analysis/` and `candidates/` freely.
You may not modify any Phase 0 report, and you may not create implementation code.

**Observable acceptance**
`docs/decisions/ADR-001-trading-stack.md` exists and contains, in order:
1. `## Context` — the problem, the constraints, and what "done" means.
2. `## Decision` — a table: `Role | Project | Version | License | Adopted how | Why | Evidence | Rejected alternatives and why`.
3. `## Signal interface` — the exact contract between decision layer and execution
   engine: what is emitted, in what schema, at what frequency, and how the execution
   engine rejects a malformed or stale signal. Include a concrete JSON example.
4. `## Data interface` — the data contract: what series, what granularity, what
   timestamp semantics, how a "now" is defined, and how the pipeline guarantees a
   consumer can never read a bar newer than its own decision time.
5. `## Composition` — a component diagram (Mermaid is fine) and a one-paragraph
   description of the runtime flow from market data to order.
6. `## Risks` — at least 3, each with a likelihood, an impact, and a mitigation.
7. `## Gaps and what we will build ourselves` — anything not covered by a candidate.
8. `## What would make us change this decision` — the falsifying conditions, stated so
   they can be checked later.

`docs/decisions/stack-diagram.md` contains a Mermaid diagram that renders, and every
edge is labeled with the data that flows on it.

**Observable acceptance, additionally**
- `worker_done` is sent with `--report-path docs/decisions/ADR-001-trading-stack.md`.
- The ADR explicitly states whether the chosen execution engine supports **perpetual
  futures** and whether **funding rate** is included in its PnL accounting, because the
  Phase 4 criteria assume perps.

---

## After the ADR: GATE-1

The coordinator creates a decision gate on this task:

```bash
orca-ide orchestration gate-create --task <task_id> \
  --question "Approve the stack selected in ADR-001 (execution=<X>, research=<Y>, decision=<Z>, connectivity=<W>)? Reply with: approve | approve-with-changes | reject" \
  --options '["approve","approve-with-changes","reject"]' --from <coordinator_handle> --json
```

Nothing in Phase 2 may start until GATE-1 is resolved `approve` or
`approve-with-changes`. If it is resolved `approve-with-changes`, the ADR must be
amended and re-approved before Phase 2 starts.
