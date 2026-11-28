# Spec — Project 3, Worker D: reusable cockpit templates and read-only verifier

**Run:** `run_dcec9d94a309`
**Role:** Worker D. You own only the files listed in "Ownership".
**Worktree:** `/home/natural/projects/crypto-trading-team` (Orca worktree
`072911a2-663b-42ff-a22f-ac35cae35a1c::/home/natural/projects/crypto-trading-team`).
**Repo state:** commit `0c110b5` (project 1) is HEAD; working tree was clean at Run creation.

## Target

Create the reusable artifacts that make the Orca + Hermes cockpit sellable: blank Run, worker,
gate, and notification templates, plus a read-only verification script. They must encode the
protocol actually used in project 1, not an imagined one.

## Protocol facts to preserve

- CLI: `/home/natural/.local/bin/orca-ide`. Bare `orca` is the GNOME screen reader.
- Orchestration order: `run-create` → `task-create` → `worker-start` → worker `worker_done` to
  `run:<run_id>` → coordinator `check --ack <delivery_id>` → disk verification → `worker-release`
  → `gate-resolve`.
- A Run is a namespace and home inbox; it schedules nothing by itself. Workers are placed by
  `worker-start`.
- Always pass an explicit worktree selector from a non-Orca shell, e.g.
  `--worktree id:<repo-id>::<path>`; `--worktree current` resolved to a different worktree in an
  observed incident. Pass `--from <coordinator terminal handle>` when calling from outside a live
  Orca terminal.
- A worker spec is self-contained: Target / Change with exact paths / Constraints / Ownership /
  Observable acceptance / Completion. Completion requires one `worker_done` with outcome,
  three-sentence summary, both lifecycle IDs, `--files-modified`, `--report-path`, then end of turn.
- A gate blocks a task and is resolved only by the owner. Record the question, options, blocked
  work, and where the resolution is stored.
- Hermes notifications go to a platform conversation; all templates must use a placeholder such as
  `<telegram_chat_id>`, never a real personal ID.
- Read-only verification: `orca-ide status --json` returns JSON with `app.running`,
  `runtime.state`, `runtime.reachable`, `runtime.connectionState`. The installed user autostart
  entry is `/home/natural/.config/autostart/orca-ide.desktop` with `Exec=/opt/Orca/orca-ide %U`.

## Change — produce exactly these files

1. `templates/orca/run-spec.md` — blank Run template: objective, coordinator handle, worker roster
   with roles, task dependency map, gates and owner decision points, shared constraints, and
   definition of settled. Fillable placeholders only.
2. `templates/orca/worker-spec.md` — blank worker contract with the six sections listed above,
   including the "no commit, no push, no staging by workers" rule and the completion protocol.
3. `templates/orca/gate-spec.md` — blank decision-gate template: task ID, question, options, owner
   affirmation requirement, what stays blocked until resolution, and where the resolution is
   recorded.
4. `templates/hermes/notification.md` — notification templates for `status`, `escalation`,
   `worker_done`, and `decision_gate` with placeholder targets. Include the rule that worker
   messages go to the Run inbox and owner notifications go through Hermes only at gates and
   escalations. No real chat IDs.
5. `scripts/verify-cockpit.sh` — executable, read-only, stdlib-only verifier that checks, in order,
   with PASS/FAIL per step and a non-zero exit on any failure:
   1. `/home/natural/.config/autostart/orca-ide.desktop` exists and its `Exec=` line targets
      `/opt/Orca/orca-ide`;
   2. `/home/natural/.local/bin/orca-ide status --json` reports `app.running == true` and
      `runtime.reachable == true` (parse JSON with `python3`, do not mutate Orca state);
   3. every relative Markdown link in `docs/agent-cockpit/**/*.md`, `templates/orca/*.md` and
      `templates/hermes/*.md` resolves to an existing path, skipping `http(s)` and mailto links;
   4. no Parquet file is tracked or staged (`git ls-files` and `git diff --cached --name-only`).
   The script must be idempotent, create no files, and make no network calls.
6. `analysis/agent-cockpit-D-report.md` — files written, exact commands run and outcomes, link
   result, and open questions for the owner.

## Constraints — non-negotiable

- Never commit, push, or stage. Leave all changes unstaged.
- Do not modify any file outside your Ownership list. Worker C owns `docs/agent-cockpit/`; do not
  touch those files, but your verifier must check their links.
- No keys, no venue network calls, no trading R&D, no sealed-slice reads, no new measurements, no
  new numbers, no pricing numbers. No real personal identifiers.
- Do not change system autostart config; it is already installed by the coordinator.
- Every relative Markdown link you add must resolve to an existing file in the repo.

## Observable acceptance

- `bash -n scripts/verify-cockpit.sh` succeeds; the script is executable (`chmod +x`).
- `bash scripts/verify-cockpit.sh` reports PASS on every step in the current environment (Worker
  C's docs may land while you work; re-run at the end).
- All six owned files exist and are non-empty.
- `git status --short` shows only your owned files plus Worker C's files; nothing staged; no new commit.

## Completion

Inspect your own work, then send exactly one `worker_done` from your dispatched terminal with
`--outcome succeeded` (or `failed` if blocked), a three-sentence executive summary, both lifecycle
IDs from your preamble, `--files-modified` with real paths, and
`--report-path analysis/agent-cockpit-D-report.md`. Then end your turn and idle.
