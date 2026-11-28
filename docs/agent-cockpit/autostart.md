# Autostart: root cause, installed fix, verification

## Root cause

The repeated "Orca has crashed" messages were **not** crashes. After a reboot the IDE app was
never launched. The only autostart entry named "orca" was
`/etc/xdg/autostart/orca-autostart.desktop`, whose `Exec=orca` starts the GNOME **screen reader**,
not the IDE.

## Installed fix

The coordinator installed the user-level desktop entry at
`/home/natural/.config/autostart/orca-ide.desktop`. Its key fields are:

```desktop
[Desktop Entry]
Exec=/opt/Orca/orca-ide %U
Terminal=false
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=3
```

`X-GNOME-Autostart-Delay=3` requests a 3-second startup delay. After
`systemctl --user daemon-reload`, systemd generated the unit
`app-orca\x2dide@autostart.service` from that desktop entry, with `ExecStart=:/opt/Orca/orca-ide`
and `After=graphical-session.target`.

The fix is already installed in the observed environment. This page documents it only: do not
re-apply it, edit it, or change any system configuration as part of using the cockpit template.

## Read-only verification

```sh
/home/natural/.local/bin/orca-ide status --json
grep -E '^(Exec|Terminal|X-GNOME-Autostart-enabled|X-GNOME-Autostart-Delay)=' /home/natural/.config/autostart/orca-ide.desktop
systemctl --user cat 'app-orca\x2dide@autostart.service'
```

`status --json` reports `app.running`, `app.pid`, `runtime.state`, `runtime.reachable`, and
`runtime.connectionState`. None of these commands changes Orca or systemd state. The read-only
cockpit verifier referenced in the [overview](README.md) and the [setup guide](setup-guide.md)
checks similar facts without mutating them.

## Warning: leave the accessibility entry alone

Bare `orca` is the GNOME screen reader. `/etc/xdg/autostart/orca-autostart.desktop` is an
accessibility service: do **not** remove or edit it to "fix" the IDE. Use the full CLI path
`/home/natural/.local/bin/orca-ide` and the app binary `/opt/Orca/orca-ide` whenever the IDE is
being identified.
