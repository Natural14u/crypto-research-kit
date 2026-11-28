# Run spec — blank template

Copy this file to `<run_spec_path>` and replace every `<placeholder>` before creating the Run.
This document defines a namespace and a home inbox; it does **not** schedule work by itself.
Workers are placed only by `worker-start`.

## 1. Objective

- Objective (one sentence): <objective>
- Run ID (assigned by `run-create`): `<run_id>`
- Run inbox address: `run:<run_id>`
- Owner (gate authority): <owner>
- Coordinator terminal handle: `<coordinator_terminal_handle>`
- Orca CLI: `/home/natural/.local/bin/orca-ide` (bare `orca` is the GNOME screen reader)
- Worktree selector (explicit, from a non-Orca shell): `--worktree id:<repo-id>::<worktree-path>`
- Start-of-run verification: `/home/natural/.local/bin/orca-ide status --json`

## 2. Worker roster

| Role | Task ID | Dispatch ID | Terminal handle | Owned paths (exact) | Depends on |
|---|---|---|---|---|---|
| <role_name> | `<task_id>` | `<dispatch_id>` | `<worker_terminal_handle>` | <path1>, <path2> | <none_or_task_id> |
| <role_name> | `<task_id>` | `<dispatch_id>` | `<worker_terminal_handle>` | <path1>, <path2> | <none_or_task_id> |

Each worker receives its own copy of [the worker contract](worker-spec.md), fully filled in, before `worker-start`.

## 3. Task dependency map

```text
<task_id_A>  ──▶  <task_id_B>  ──▶  <task_id_C>
<task_id_D>  ──▶  <task_id_E>        (independent branch)
```

- Blocking edges: <task_id_A> → <task_id_B>; reason: <reason>
- Parallel tasks: <task_id_list>
- Tasks behind gates: <task_id_list> (see [gate decisions](gate-spec.md))

## 4. Gates and owner decision points

| Gate ID | Blocks task | Question | Resolution recorded at | Owner affirmed? |
|---|---|---|---|---|
| `<gate_id>` | `<task_id>` | <question> | <resolution_path> | <pending_or_yes> |

A gate blocks its task until the **owner** affirms a resolution. The coordinator does not answer on the owner's behalf.

## 5. Shared constraints

- Use `/home/natural/.local/bin/orca-ide`, never bare `orca`.
- Pass an explicit `--worktree id:<repo-id>::<worktree-path>` from any non-Orca shell; `--worktree current` has resolved to a different worktree in an observed incident.
- Pass `--from <coordinator_terminal_handle>` when calling orchestration from outside a live Orca terminal.
- Workers do not commit, push, or stage; all changes stay unstaged.
- Workers write only inside their Ownership list; no worker touches another worker's paths.
- No keys, no venue network calls, no trading R&D, no sealed-slice reads, no new measurements.
- Worker messages go to `run:<run_id>`; owner notifications go through Hermes only at gates and escalations (see [notification templates](../hermes/notification.md)).

## 6. Definition of settled

The Run is settled only when **all** of the following are true:

1. Orchestration order was followed: `run-create` → `task-create` → `worker-start` → worker `worker_done` to `run:<run_id>` → coordinator `check --ack <delivery_id>` → disk verification → `worker-release` → `gate-resolve`.
2. Every worker sent exactly one `worker_done` with outcome, a three-sentence summary, both lifecycle IDs, `--files-modified`, and `--report-path`, then ended its turn.
3. Every delivery batch was acknowledged with `check --ack <delivery_id>`, and the claimed files and commands were verified on disk independently of the worker's report.
4. Every dispatch was released with `worker-release`, and every gate was resolved by the owner with `gate-resolve`.
5. `git status --short` shows only the intended unstaged files: nothing staged and no new commit.
6. `bash scripts/verify-cockpit.sh` reports PASS on every step.
