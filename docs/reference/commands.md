---
description: Every perch command, its options, and how to run it on the Pi, plus the systemd services and their logs.
---

# Command line

Everything Perch does is one program, `perch`, with a command for each job. On the Pi the services run these commands for you; you only need the command line to change settings, reset the password or look at logs.

## On the Pi

Perch is installed in `/opt/perch` and runs as the `perch` user, so run its commands like this:

```bash
sudo -u perch /opt/perch/.venv/bin/perch settings
```

The examples below leave out the `sudo -u perch /opt/perch/.venv/bin/` part. On your computer, with the simulator, use `.venv/bin/perch --data-dir var/sim …` instead.

## Commands

| Command | What it does |
| --- | --- |
| `perch settings` | List every setting and its current value. Secrets are shown as `********`. |
| `perch set NAME VALUE` | Change a setting, such as `perch set post_roll_s 4`. See [Settings](/reference/settings). |
| `perch reset-password` | Go back to the default dashboard login, `perchAdmin` / `perchPassword`. |
| `perch sim` | The whole system on your computer, simulated. See [Try it on your computer](/guide/try-it). |
| `perch capture` | The camera service. `--camera pi` (the default) or `sim`. |
| `perch uploader` | The upload service. |
| `perch web` | The dashboard: `--port` (80) and `--host` (all addresses). `--network nm` also runs the Wi-Fi watchdog and setup mode through NetworkManager, as on the Pi. |

Every command takes these, before the command's name:

| Option | What it does |
| --- | --- |
| `--data-dir PATH` | Where clips, the database and settings are. The default is `$PERCH_DATA_DIR`, or `/var/lib/perch`; for `perch sim`, `./var/sim`. |
| `-v`, `--verbose` | More detailed logs. |

`perch --help` and `perch COMMAND --help` list them all.

### Values for `perch set`

Text settings take the text as it is. Everything else is read as JSON: numbers as they are, `null` for "none", and lists in brackets, quoted for the shell:

```bash
perch set timezone America/Chicago
perch set lens_position 8.5
perch set lens_position null                       # back to autofocus
perch set motion_region '[0.1, 0.3, 0.8, 0.7]'
```

A value that doesn't fit is refused with the reason, and nothing changes.

## The services

On the Pi, three systemd services run Perch: `perch-capture`, `perch-uploader` and `perch-web`. They start when the Pi does, and restart if they crash.

```bash
systemctl status perch-capture perch-uploader perch-web   # are they running?
sudo systemctl restart perch-capture                       # when `perch set` says to: video, motion check or pre-roll
sudo systemctl restart perch-web                           # when `perch set` says to: the setup button or ACT light pin
journalctl -u perch-capture -f                             # follow the camera service's log
journalctl -u perch-web -n 50                              # the dashboard's last 50 lines
```
