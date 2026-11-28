# Cockpit setup guide

Operator procedure for the Orca + Hermes cockpit template. It follows the workflow observed in the
project-1 Run and uses only CLI forms exercised there. Nothing in this guide creates keys, contacts
a venue, or changes a system service.

## Prerequisites

- Orca CLI: `/home/natural/.local/bin/orca-ide`. The app binary is `/opt/Orca/orca-ide`. Bare
  `orca` is the GNOME screen reader, not the IDE app.
- An explicit worktree selector for the repository. The selector used in the observed Run was
  `id:072911a2-663b-42ff-a22f-ac35cae35a1c::/home/natural/projects/crypto-trading-team`.
- A Hermes platform conversation target kept as the placeholder `<telegram_chat_id>`. Never place a
  real personal chat ID, account handle, or phone number in the repository.
- Fillable contracts: [`templates/orca/run-spec.md`](../../templates/orca/run-spec.md),
  [`templates/orca/worker-spec.md`](../../templates/orca/worker-spec.md),
  [`templates/orca/gate-spec.md`](../../templates/orca/gate-spec.md), and
  [`templates/hermes/notification.md`](../../templates/hermes/notification.md).

## Verify the app

```sh
/home/natural/.local/bin/orca-ide status --json
```

Read `app.running`, `app.pid`, `runtime.state`, `runtime.reachable`, and
`runtime.connectionState` from the JSON. This is a read-only check. If the app was not launched
after a reboot, see [the autostart note](autostart.md) before starting any Run.

## Create the Run

```sh
orca orchestration run-create --objective "<objective>" --json
```

A Run is a namespace and a home inbox. It does not schedule or place workers by itself; workers
are placed by `worker-start`.

## Create tasks

```sh
orca orchestration task-create \
  --spec "<self-contained worker spec>" \
  --task-title "<title>" \
  --run <run_id> --json
```

Use the Run contract to record the worker roster, dependency map, gates, shared constraints, and
what "settled" means before placing anyone. Pass `--deps` only where the task map actually has a
dependency.

## Start workers with an explicit worktree and `--from`

```sh
orca orchestration worker-start \
  --task <task_id> \
  --worktree id:072911a2-663b-42ff-a22f-ac35cae35a1c::/home/natural/projects/crypto-trading-team \
  --agent <agent> \
  --run <run_id> \
  --from <coordinator terminal handle> --json
```

**Why the explicit selector:** in the observed incident `--worktree current`, invoked from a
non-Orca shell, resolved to a different worktree. Naming `id:<repo-id>::<path>` pins the worktree
the worker is meant to own. This is the observed failure mode, not a claim that `current` is wrong
in every shell.

**Why `--from`:** when orchestration is invoked outside a live Orca terminal, the coordinator must
pass its terminal handle explicitly so the message is attributed to the intended sender. From a
dispatched worker terminal, the injected preamble supplies the correct `--from` value; do not
substitute a different handle.

## Give each worker a self-contained spec

Every spec must stand on its own, with no reliance on a conversation the worker cannot see:

- **Target** — what is being built or documented and why.
- **Change** — exact owned files and exact paths, with nothing outside that list.
- **Constraints** — explicit prohibitions (no commit, push, or staging; no keys; no venue calls;
  no unrelated files) and the patterns to follow.
- **Ownership** — the complete file list, repeated so it cannot be missed.
- **Observable acceptance** — checks an inspector can re-run, such as file existence, a read-only
  verifier, and a clean staging state.
- **Completion** — one `worker_done` carrying an outcome, a three-sentence summary, both lifecycle
  IDs, `--files-modified`, and `--report-path`, followed by end of turn and idle.

```sh
orca orchestration send \
  --type worker_done --subject "<short status>" \
  --body "<three-sentence summary: what you did, what you found, what's left>" \
  --task-id <task_id> --dispatch-id <dispatch_id> \
  --outcome succeeded \
  --files-modified "<comma-separated owned file paths>" \
  --report-path <report path> \
  --from <worker terminal handle>
```

A worker sending from its active Dispatch can omit `--to` and use its Run mailbox; a sender with no
active Dispatch uses `--to run:<run_id>`. Send `worker_done` exactly once.

## Wait, acknowledge, inspect, release

```sh
orca orchestration check --run <run_id> --wait --json
orca orchestration check --run <run_id> --ack <delivery_id> --json
git status --short
git diff --cached --name-only
bash scripts/verify-cockpit.sh
orca orchestration worker-release --dispatch <dispatch_id>
```

`check` returns the whole FIFO delivery batch, so read every message in the batch before
acknowledging it. **Why acknowledgement matters:** in the observed Run a bound Run replayed the
same delivery until it was acknowledged (or its messages were marked read), so skipping `--ack`
could make an already-handled batch look like new work. That is the behavior seen here, not a
promise about every Run. Inspect the artifacts on disk and re-run the read-only commands yourself;
the message alone is not evidence. Release only a settled Dispatch.

## Create and resolve gates only with owner affirmation

```sh
orca orchestration gate-create \
  --task <task_id> --question "<question>" \
  --options '["<option_a>","<option_b>"]' --json
```

A gate blocks its task until the owner resolves it. Record the question, the options, the work
that stays blocked, and where the resolution will be stored. Notify the owner through Hermes at
the gate, using the placeholder target:

```text
Target: telegram:<telegram_chat_id>
Type: decision_gate
Body: <question>, <options>, <blocked work>, <where the resolution is recorded>
```

Resolve only after the owner affirms a decision; never invent or infer approval:

```sh
orca orchestration gate-resolve --id <gate_id> --resolution "<owner affirmation>" --json
```

## Escalate through Hermes

When a worker is blocked or a failure cannot be settled inside the spec, raise an escalation in
the Run and notify the owner through Hermes:

```sh
orca orchestration send --type escalation --subject "<short status>" \
  --body "<blocked work and what is needed>" --task-id <task_id> \
  --dispatch-id <dispatch_id> --run <run_id> --from <coordinator terminal handle>
```

```text
Target: telegram:<telegram_chat_id>
Type: escalation
Body: <what is blocked>, <what is needed from the owner>, <current safe state>
```

Keep routine worker lifecycle traffic in the Run inbox; use Hermes for gates and escalations only.
No real personal identifier belongs in any template or committed file.

## Definition of settled

A task is settled when its worker has reported an outcome, the coordinator has acknowledged the
delivery, the artifacts have been inspected on disk, the Dispatch has been released, and any gate
has been resolved by the owner. Nothing is committed, pushed, or staged along the way unless the
owner explicitly directs it.
