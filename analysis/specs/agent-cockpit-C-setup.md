# Spec — Project 3, Worker C: cockpit overview, setup guide, autostart documentation

**Run:** `run_dcec9d94a309`
**Role:** Worker C. You own only the files listed in "Ownership".
**Worktree:** `/home/natural/projects/crypto-trading-team` (Orca worktree
`072911a2-663b-42ff-a22f-ac35cae35a1c::/home/natural/projects/crypto-trading-team`).
**Repo state:** commit `0c110b5` (project 1) is HEAD; working tree was clean at Run creation.

## Target

Write the customer-facing documentation for a **sellable Orca + Hermes multi-agent cockpit
template**. This is a documentation task based only on facts observed during the project-1 Run.
Do not invent capabilities, numbers, prices, or guarantees.

## Observed facts you may use

- The Orca CLI is `/home/natural/.local/bin/orca-ide`. Bare `orca` is the GNOME screen reader,
  not the IDE app. The app binary is `/opt/Orca/orca-ide`.
- `orca-ide status --json` reports `app.running`, `app.pid`, `runtime.state`, `runtime.reachable`
  and `runtime.connectionState`.
- The repeated "Orca has crashed" messages were **not** crashes: after a reboot the IDE app was
  never launched. The only autostart entry named "orca" was
  `/etc/xdg/autostart/orca-autostart.desktop`, whose `Exec=orca` starts the GNOME **screen reader**.
- The coordinator installed `/home/natural/.config/autostart/orca-ide.desktop` with
  `Exec=/opt/Orca/orca-ide %U`, `Terminal=false`, `X-GNOME-Autostart-enabled=true`, and a 3-second
  `X-GNOME-Autostart-Delay`. After `systemctl --user daemon-reload`, systemd generated
  `app-orca\x2dide@autostart.service` from that file with
  `ExecStart=:/opt/Orca/orca-ide` and `After=graphical-session.target`. Do not remove or edit the
  GNOME screen-reader entry; it is an accessibility service.
- Orchestration workflow actually used: `run-create` → `task-create` → `worker-start` →
  workers send `worker_done` to `run:<run_id>` → coordinator `check --ack <delivery_id>` →
  coordinator inspects files and re-runs commands → `worker-release` → `gate-resolve`.
  `gate-create` blocks a task until the owner resolves it.
- `--worktree current` resolved to the wrong worktree when invoked from a non-Orca shell; the
  correct form is an explicit selector,
  `--worktree id:072911a2-663b-42ff-a22f-ac35cae35a1c::/home/natural/projects/crypto-trading-team`.
  When invoking orchestration from outside a live Orca terminal, pass `--from <coordinator terminal handle>`.
- Every worker spec must be self-contained: target, exact owned files, hard constraints, observable
  acceptance, and a completion protocol (one `worker_done` with outcome, three-sentence summary,
  both lifecycle IDs, `--files-modified`, `--report-path`, then end turn and idle).
- Hermes bridge can send messages to platform conversations; use a placeholder such as
  `<telegram_chat_id>` in all templates. Never write a real personal chat ID into the repo.

## Change — produce exactly these files

1. `docs/agent-cockpit/README.md` — product overview: what the template contains, who it is for,
   the two-agent collaboration pattern, what it explicitly does **not** do (no trading signals, no
   exchange keys, no execution, no guaranteed profit or guaranteed model savings), and pricing as
   exactly `TBD — pending owner gate`. Link to the setup guide and to `templates/orca/`.
2. `docs/agent-cockpit/setup-guide.md` — step-by-step operator guide using the observed facts:
   verify the app with `orca-ide status --json`; create a Run; create tasks; start workers with an
   explicit worktree selector and `--from`; give each worker a self-contained spec; wait on
   `check --wait`, acknowledge each delivery batch, inspect artifacts on disk, release dispatch;
   create and resolve gates only with owner affirmation; notify the owner through Hermes at gates
   and escalations. Explain *why* the explicit worktree selector and delivery acknowledgement exist,
   using the observed incidents, without claiming any universal guarantee.
3. `docs/agent-cockpit/autostart.md` — root cause, installed fix, and verification. Include the
   exact desktop entry path, the key fields, the generated systemd unit name and ExecStart, and a
   read-only verification command. Warn that bare `orca` is the GNOME screen reader and that the
   system accessibility entry must be left alone.
4. `analysis/agent-cockpit-C-report.md` — files written, sources used, link-check result, and open
   questions for the owner.

## Constraints — non-negotiable

- Never commit, push, or stage. Leave all changes unstaged.
- Do not modify any file outside your Ownership list. In particular, do not touch `src/`,
  `research/`, `scripts/`, `tests/`, `data/`, project-1 documents, or any system config. The
  autostart fix is already installed; document it, do not re-apply it.
- No new measurements or numbers, no trading claims, no keys, no network calls to venues, no
  sealed-slice reads, no engine work.
- No real personal identifiers in documentation (chat IDs, account handles, phone numbers).
- Pricing stays `TBD — pending owner gate` everywhere you write.
- Every relative Markdown link you add must resolve to an existing file in the repo. Note that
  Worker D is creating `templates/orca/` and `templates/hermes/` in parallel; links to those exact
  paths are acceptable if you name them as `../../templates/orca/...` from `docs/agent-cockpit/`.

## Observable acceptance

- All four owned files exist and are non-empty.
- No numeric claim appears that is not in the Observed facts section.
- Relative Markdown links resolve (check them yourself with a read-only script or command).
- `git status --short` shows only your owned files plus Worker D's files; nothing staged; no new commit.

## Completion

Inspect your own work, then send exactly one `worker_done` from your dispatched terminal with
`--outcome succeeded` (or `failed` if blocked), a three-sentence executive summary, both lifecycle
IDs from your preamble, `--files-modified` with real paths, and
`--report-path analysis/agent-cockpit-C-report.md`. Then end your turn and idle.
