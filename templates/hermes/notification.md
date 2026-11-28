# Hermes notification templates

Four copy/paste templates for the Orca + Hermes cockpit. Replace every `<placeholder>`.
All targets below are placeholders — never write a real chat ID or account handle into the repo.

## Routing rule (non-negotiable)

- **Worker messages go to the Run inbox** (`run:<run_id>`). That includes `status` and `worker_done`.
- **Owner notifications go through Hermes only at gates and escalations** (`decision_gate`, `escalation`).
- No unsolicited Hermes pings for routine worker progress; no worker sends directly to the owner's chat.
- Orca CLI: `/home/natural/.local/bin/orca-ide`; bare `orca` is the GNOME screen reader.
- From a non-Orca shell, use an explicit `--worktree id:<repo-id>::<worktree-path>` and `--from <coordinator_terminal_handle>`.
- Lifecycle: `worker_done` → `check --ack <delivery_id>` → disk verification → `worker-release` → `gate-resolve`.
- See [worker contract](../orca/worker-spec.md) and [gate decisions](../orca/gate-spec.md).

## 1. `status` — routine snapshot (Run inbox, not an owner ping)

```text
Target: run:<run_id>            (Hermes mirror target, if requested: <telegram_chat_id>)
Type: status
Run: <run_id> | Task: <task_id> | Handle: <worker_terminal_handle>
Subject: status — <task_id>: <one-line state>

Body:
Sentence 1: what is complete.
Sentence 2: what is in progress.
Sentence 3: what is blocked or next.
Verification: <command> → <outcome>
```

## 2. `escalation` — blocker needing owner attention (Hermes)

```text
Target: <telegram_chat_id>      (Hermes platform conversation placeholder)
Type: escalation
Run: <run_id> | Task: <task_id> | Gate: <gate_id or none>
Subject: escalation — <task_id>: <short blocker>

Body:
Sentence 1: what happened and where (exact path or command).
Sentence 2: why the worker cannot proceed without the owner.
Sentence 3: what decision or action is requested, and by when.
Blocked work: <paths and tasks that stay untouched>
Owner: <owner> | Coordinator terminal handle: <coordinator_terminal_handle>
```

## 3. `worker_done` — completion (Run inbox)

```text
Target: run:<run_id>            (Hermes mirror target, if requested: <telegram_chat_id>)
Type: worker_done
Run: <run_id> | Task: <task_id> | Dispatch: <dispatch_id>
Subject: worker_done — <task_id>: <succeeded|failed>

Body (exactly three sentences):
Sentence 1: what I did.
Sentence 2: what I found.
Sentence 3: what's left.

Orca command:
/home/natural/.local/bin/orca-ide orchestration send \
  --from <worker_terminal_handle> \
  --to run:<run_id> \
  --type worker_done \
  --subject "<short status>" \
  --body "<three sentences>" \
  --task-id <task_id> \
  --dispatch-id <dispatch_id> \
  --outcome <succeeded|failed> \
  --files-modified <path1>,<path2> \
  --report-path <report_path>
```

## 4. `decision_gate` — owner decision (Hermes)

```text
Target: <telegram_chat_id>      (Hermes platform conversation placeholder)
Type: decision_gate
Run: <run_id> | Gate: <gate_id> | Blocked task: <task_id>
Subject: decision_gate — <gate_id>: <short question>

Body:
Question: <one unambiguous question>
Options: A) <option_a>  B) <option_b>  C) <defer>
Owner affirmation required from: <owner> (silence is not affirmation)
Blocked until resolution: <task_id>, <paths>
Resolution recorded at: <resolution_path>
Next step after resolution: check --ack <delivery_id> → worker-release → gate-resolve
```
