# Worker C report — cockpit documentation

## Files written

- `docs/agent-cockpit/README.md` — product overview, intended operator, coordinator/worker
  collaboration pattern, explicit non-goals, a pricing section initially left as
  `TBD — pending owner gate`, and links to the guide and the template directories.
- `docs/agent-cockpit/setup-guide.md` — operator procedure from app verification through Run and
  task creation, worker placement with an explicit worktree selector and `--from`, self-contained
  worker specs, delivery acknowledgement, disk inspection, dispatch release, owner-gated
  decisions, Hermes notification, and the definition of settled.
- `docs/agent-cockpit/autostart.md` — root cause of the reported "crashes", the installed user
  desktop entry and its fields, the generated systemd unit, read-only verification commands, and
  the warning to leave the GNOME screen-reader entry untouched.
- `analysis/agent-cockpit-C-report.md` — this report.

## Sources used

- `analysis/specs/agent-cockpit-C-setup.md` (the task spec and its observed facts), and
  `analysis/specs/agent-cockpit-D-templates.md` for the parallel template paths.
- `orca orchestration --help` plus read-only per-command help for `run-create`, `task-create`,
  `worker-start`, `check`, `send`, `gate-create`, `gate-resolve`, and `worker-release`; used for CLI
  syntax only. No state-changing orchestration command was issued by this worker.
- Read-only `/home/natural/.local/bin/orca-ide status --json`.
- Read-only `/home/natural/.config/autostart/orca-ide.desktop` and
  `systemctl --user cat 'app-orca\x2dide@autostart.service'`.
- Read-only `git status --short --untracked-files=all`, `git diff --cached --name-only`, and
  `git rev-parse --short HEAD` (`0c110b5`; nothing staged).
- No keys, venue calls, network access, sealed-slice reads, engine work, or new measurements were
  used.

## Link-check result

A read-only inline Python check over `docs/agent-cockpit/*.md` extracted relative Markdown link
targets, resolved them against each document's directory, and confirmed each target exists in the
worktree. Result: every relative link resolves; no missing targets. Links to
`../../templates/orca/`, `../../templates/hermes/`, their individual template files, and
`../../scripts/verify-cockpit.sh` resolve to the artifacts Worker D created in parallel.
`git diff --cached --name-only` was empty and HEAD remained `0c110b5`; no commit, push, or staging
occurred.

## Open questions for the owner

- **Resolved:** owner gate `gate_eb9486d086b4` approved publication and launch pricing — template
  $299 one-time, setup consulting $499 per session, bundle $699. The overview was updated
  accordingly; no keys, trading claims, or commits were authorized.
- Host-specific paths (CLI location, desktop entry, worktree selector) are written as observed
  facts. Confirm whether sellable copy should generalize them or keep them as a worked example.
- Confirm that `<telegram_chat_id>` and placeholder-only templates are the intended public form,
  and whether any internal Run or worktree identifiers should be stripped from customer-facing
  copies.
- Confirm whether the autostart note should stay host-specific or become a generic checklist once
  the coordinator has validated the fix in another environment.
