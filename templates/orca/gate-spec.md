# Decision gate — blank template

Copy this file to `<gate_spec_path>` and replace every `<placeholder>` before calling `gate-create`.
A gate blocks a task; only the owner can resolve it.

## Gate identity

- Gate ID: `<gate_id>`
- Run: `<run_id>` (inbox `run:<run_id>`)
- Task ID blocked by this gate: `<task_id>`
- Owner (sole resolving authority): <owner>
- Coordinator terminal handle: `<coordinator_terminal_handle>`
- Gate created with: `/home/natural/.local/bin/orca-ide orchestration gate-create ...`
- Gate resolved with: `/home/natural/.local/bin/orca-ide orchestration gate-resolve ...`

## Question requiring owner affirmation

<One unambiguous question the coordinator may not answer on the owner's behalf>

## Options

| Option | Meaning | Consequence if chosen |
|---|---|---|
| A — <option_a_name> | <option_a_meaning> | <option_a_consequence> |
| B — <option_b_name> | <option_b_meaning> | <option_b_consequence> |
| C — <defer_or_other> | <option_c_meaning> | <option_c_consequence> |

Owner affirmation required: the owner must explicitly choose one option in writing. Silence is not affirmation; a worker or coordinator preference is not affirmation.

## What stays blocked until resolution

- Blocked task: `<task_id>` — no `worker-start`, no further edits, and no release for this task.
- Blocked files/paths: <path1>, <path2>
- Blocked decision: <decision>
- Allowed while blocked: read-only inspection and `status --json` verification only.

## Where the resolution is recorded

- Canonical resolution path: `<resolution_path>`
- Expected content: gate ID, chosen option, owner affirmation, date, and the resulting instruction to the worker.
- Notification to owner: Hermes `decision_gate` template in [notification.md](../hermes/notification.md), target `<telegram_chat_id>`.

## Resolution record (fill at resolution time)

- Resolved at: <timestamp>
- Chosen option: <option>
- Owner affirmation (written): <verbatim_affirmation>
- Follow-up command: `gate-resolve` for `<gate_id>` after the worker's delivery is acknowledged and `worker-release` has run.

Protocol reminder: `worker_done` → `check --ack <delivery_id>` → disk verification → `worker-release` → `gate-resolve`.
