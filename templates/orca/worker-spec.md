# Worker spec — blank contract

Fill every `<placeholder>` and give the completed file to **one** worker before `worker-start`.
A worker must be able to act without asking the coordinator to restate any of these sections.

## 1. Target

- Run: `<run_id>` (worker reports to `run:<run_id>`)
- Task ID: `<task_id>`
- Dispatch ID: `<dispatch_id>`
- Assigned terminal handle: `<worker_terminal_handle>`
- Goal (one sentence): <goal>
- Background / why now: <context>

## 2. Change — exact paths

| Path | Action | Result |
|---|---|---|
| `<path>` | create / edit | <what the file must contain> |
| `<path>` | create / edit | <what the file must contain> |

Do not create, edit, or delete any path not listed in the Ownership section.

## 3. Constraints

- Use `/home/natural/.local/bin/orca-ide`; bare `orca` is the GNOME screen reader.
- From a non-Orca shell, pass an explicit `--worktree id:<repo-id>::<worktree-path>`; `--worktree current` has resolved to a different worktree in an observed incident.
- Pass `--from <coordinator_terminal_handle>` when calling orchestration from outside a live Orca terminal.
- **No commit, no push, no staging by workers.** Leave all changes unstaged; the owner decides what, if anything, is committed.
- No keys, no venue network calls, no trading R&D, no sealed-slice reads, no new measurements, no new numbers, no pricing numbers.
- No real personal identifiers (chat IDs, account handles) in any file; use placeholders such as `<telegram_chat_id>`.
- Every relative Markdown link added must resolve to an existing file in the repo.
- If blocked, escalate through the Run inbox and wait for the owner at a gate; do not guess a decision.

## 4. Ownership

- You own only: <path1>, <path2>, <path3>
- Other workers own exclusively: <other_worker_path1> (role <other_role>), <other_worker_path2> (role <other_role>).
- Read other files as needed, but never write outside your Ownership list.

## 5. Observable acceptance

- <command or check> → <expected result>
- <command or check> → <expected result>
- `git status --short` → only your owned files appear; nothing staged; no new commit.
- <report path> exists, is non-empty, and states files written, exact commands run with outcomes, and open questions for the owner.

## 6. Completion

1. Inspect your own work: run every acceptance command and read back each owned file.
2. Send **exactly one** `worker_done` to the Run inbox. From outside a live Orca terminal:

```sh
/home/natural/.local/bin/orca-ide orchestration send \
  --from <worker_terminal_handle> \
  --to run:<run_id> \
  --type worker_done \
  --subject "<short status>" \
  --body "<sentence 1: what you did. Sentence 2: what you found. Sentence 3: what's left.>" \
  --task-id <task_id> \
  --dispatch-id <dispatch_id> \
  --outcome succeeded \
  --files-modified <path1>,<path2> \
  --report-path <report_path>
```

3. The `--body` must be exactly three sentences (did / found / left). Include both lifecycle IDs and real paths; use `--outcome failed` if blocked.
4. Then **end your turn and idle**. Do not start unrelated work, do not poll, and do not send a second `worker_done`.
5. The coordinator then runs `check --ack <delivery_id>`, verifies the files and commands on disk, calls `worker-release`, and resolves any gate with `gate-resolve`.

See [gate decisions](gate-spec.md) and [notification routing](../hermes/notification.md).
