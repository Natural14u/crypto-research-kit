# Orca + Hermes agent cockpit template

A documentation-and-template package for running supervised, file-scoped agent work in Orca while
keeping the owner informed through Hermes at decision points. It records the workflow actually
used in the project-1 Run; it makes no new claims about what the tooling can do.

## What the template contains

- This overview, the operator [setup guide](setup-guide.md), and an
  [autostart note](autostart.md) covering the observed reboot incident.
- Fillable Run, worker, gate, and notification templates under
  [`templates/orca/`](../../templates/orca/) and [`templates/hermes/`](../../templates/hermes/).
- A read-only cockpit verifier at [`scripts/verify-cockpit.sh`](../../scripts/verify-cockpit.sh)
  covering the installed autostart entry, app status, documentation links, and staging state.

## Who it is for

An operator who wants to split a repository change into explicitly owned file sets, run each set
in a named worktree under a coordinator, and stop for owner confirmation when a decision cannot be
made from the spec. The operator drives the CLI; the template supplies the contracts and the
checkpoints. The documentation describes observed behavior on this host, not a universal guarantee
about every Orca installation.

## The two-agent collaboration pattern

- **Coordinator agent** — creates the Run and its tasks, places workers with an explicit worktree
  selector, waits for and acknowledges delivery batches, inspects artifacts on disk, releases
  settled dispatches, and resolves gates only after owner affirmation.
- **Worker agent** — receives a self-contained spec with exact owned files and hard constraints,
  works only in that worktree, sends exactly one `worker_done` with an outcome and evidence, then
  ends its turn and idles.

Hermes is the owner-facing notification path: at a gate or escalation the coordinator sends a
message to a platform conversation using a placeholder target such as `<telegram_chat_id>`. The
Run inbox carries agent-to-agent lifecycle messages; it is not a channel to the owner.

## What this explicitly does not do

- No trading signals, market forecasts, or research claims.
- No exchange keys, credentials, venue network calls, or order execution.
- No guaranteed profit, no guaranteed model savings, and no guarantee that a workflow produces a
  particular result.
- No autonomous owner approval: a gate stays blocked until the owner affirms a resolution.
- No commits, pushes, or staging by workers; changes remain unstaged unless the owner directs
  otherwise.
- A Run is a namespace and home inbox; it schedules nothing by itself.

## Pricing

- **Template:** $299 one-time.
- **Setup consulting:** $499 per session.
- **Bundle (template + one setup session):** $699.

These launch prices were approved by the owner gate. Nothing here claims trading returns, reduced
model bills, or any particular result from using the template.

## Read next

- [Setup guide](setup-guide.md)
- [Autostart: root cause, installed fix, verification](autostart.md)
- [Orca templates](../../templates/orca/)
