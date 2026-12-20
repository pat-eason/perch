# Perch

[![Perch, a DIY bird-feeder camera for Raspberry Pi: its cardinal logo beside the dashboard's grid of today's bird visits](https://perch.pateason.dev/cards/index.jpg)](https://perch.pateason.dev)

A DIY smart bird-feeder camera for Raspberry Pi, in the spirit of the Birdbuddy Nook. A camera watches the seed tray and records a clip whenever a bird lands. Clips are stored on the device and uploaded to DigitalOcean Spaces. A dashboard on your home network shows clips, activity and system health. Species identification is coming later.

The plan, parts list and milestones are in [SCOPE.md](SCOPE.md), and what to buy is in [SHOPPING.md](SHOPPING.md). To build the hardware, follow the [picture instructions](docs/assembly/perch-assembly.pdf) (PDF; source: [docs/assembly/index.html](docs/assembly/index.html)) for the woodwork and fitting, and [ASSEMBLY.md](ASSEMBLY.md) for the bench tests and settings.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/public/screenshots/readme-clips-dark.webp">
  <img src="docs/public/screenshots/readme-clips-light.webp" alt="The Perch dashboard: today's bird visits as a grid of clips">
</picture>

| | |
|---|---|
| ![A clip, with its details](docs/public/screenshots/readme-clip.webp)<br>**A clip**: watch it, download it, or step to the next | ![The Activity page](docs/public/screenshots/readme-activity.webp)<br>**Activity**: visits per day and by time of day |
| ![The Camera page](docs/public/screenshots/readme-camera.webp)<br>**Camera**: live view, focus and the motion area | ![The Wi-Fi page](docs/public/screenshots/readme-wifi.webp)<br>**Wi-Fi**: join a network, or set Perch up from a phone |

📖 **[Read the docs](https://perch.pateason.dev)**: how Perch works, every page of the dashboard with annotated screenshots, the shopping list, and the printable building instructions.

## Status

| Piece | State |
|---|---|
| Capture: motion detection, pre-roll, clip naming and storage | Built, tested with the simulated camera |
| Dashboard: login, clips, playback, activity, system | Built, tested |
| Uploader: Spaces uploads with retries, local retention | Built, tested against a local S3 server |
| Wi-Fi: watchdog, setup hotspot, captive portal, Wi-Fi page | Built, tested with simulated Wi-Fi |
| Raspberry Pi camera backend (Picamera2) | Written and tested against a fake Picamera2; **not yet run on hardware** |
| NetworkManager Wi-Fi backend and setup button | Written and tested against a fake `nmcli`; **not yet run on hardware** |
| ACT status light | Written and tested with a fake LED; **not yet run on hardware** |
| Camera page: live view, focus, motion area; settings apply without a restart | Built, tested in the simulator; focus control **not yet run on hardware** |
| Species ID, power manager, the rest of the settings page | Not started |

## Run it on your computer

You don't need a Pi. `perch sim` runs the whole system in one process:
- a simulated camera that draws a feeder and sends cartoon birds
- the real capture service and motion detection
- the real uploader, pointed at a local S3 server standing in for Spaces
- the Wi-Fi watchdog and setup mode, with pretend networks
- the dashboard

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/perch sim
```

Open http://127.0.0.1:8080 and log in with `perchAdmin` / `perchPassword`. A bird arrives about every 45 seconds, or press **Send a bird** for one now. Its clip shows up when the bird leaves.

The **Camera** tab shows a live view. In the simulator, the focus slider blurs the picture as it would on the Pi: it's sharp at about 12 cm (8.5), where the assembly guide puts the perch. Drag across the picture to set the motion area.

**Light and dark:** The dashboard follows your phone or computer's light or dark setting. To choose one yourself, open the menu under your initial (top right), or the Account page, and pick **Light**, **Dark** or **System**. The choice is kept in that browser only, in `localStorage`, and applied before the page draws, so there's no flash.

**Fonts and the login birds:** The dashboard loads nothing from the internet. Its fonts, [Stint Ultra Expanded](https://fonts.google.com/specimen/Stint+Ultra+Expanded) and [Pontano Sans](https://fonts.google.com/specimen/Pontano+Sans), are served from the device under the SIL Open Font License 1.1. The birds behind the login page are [Vanta.js](https://www.vantajs.com/) on [three.js](https://threejs.org/) r134, both MIT-licensed; they're left out when the device asks for reduced motion. The licences are next to the files in `src/perch/web/static/`.

Simulator options:

| Option | What it does |
|---|---|
| `--bird-interval 20` | Average seconds between random birds; `0` means only when you send one |
| `--video path/to/feeder.mp4` | Loop a real video as the camera feed instead of the drawn scene |
| `--fresh` | Start with an empty data folder |
| `--wifi-setup` | Start like a brand-new Perch with no saved Wi-Fi, so it comes up in setup mode |
| `--port 8080`, `--s3-port 9000` | Ports for the dashboard and the S3 stand-in |

**Data:** Clips, the database and settings go in `./var/sim`.

**S3 stand-in:** It keeps uploads in memory, so it starts empty each run, and clips already on disk upload again. Browse what's in it at http://127.0.0.1:9000/moto-api/.

### Trying Wi-Fi setup in the simulator

The Wi-Fi page has a **Simulated Wi-Fi** panel. It lists pretend networks in range, with their passwords, and has buttons to switch each pretend router off and on. Uploads only get through while the pretend Wi-Fi is connected, as on the Pi.

- **First-time setup:** Run `perch sim --fresh --wifi-setup`. Perch starts in setup mode; pick **Backyard** on the Wi-Fi page, with password `birdseed`. Try a wrong password first to see what happens.
- **Losing Wi-Fi:** Switch Backyard's router off. After 90 s Perch starts setup mode. Clips recorded meanwhile wait, then upload once Perch rejoins.
- **The setup button:** **Hold the setup button** starts setup mode at once.
- **The captive portal:** Your browser plays the phone. This is the check an iPhone makes, and it should be redirected to the Wi-Fi page:

```bash
curl -i -H "Host: captive.apple.com" http://127.0.0.1:8080/hotspot-detect.html
```

## Tests

```bash
.venv/bin/python -m pytest
```

There are two end-to-end tests:
- **A bird visit:** a simulated bird becomes a playable H.264 file on disk, is uploaded to the local S3 server, and is listed and playable in the dashboard.
- **A Wi-Fi outage:** the home router goes down during a visit, Perch starts setup mode, a phone's captive-portal check lands on the Wi-Fi page, Perch rejoins through it, and the waiting clip uploads.

## Editing the picture instructions

`docs/assembly/index.html` is the source of the picture instructions, and `docs/assembly/perch-assembly.pdf` is printed from it by `./scripts/build-docs-pdf.sh` (needs Chrome or Chromium). Turn on the repository's git hooks once per clone:

```bash
git config core.hooksPath scripts/git-hooks
```

From then on, any commit that changes `index.html` rebuilds the PDF from the staged copy and commits it too. If no browser is found, the commit stops and says why; `git commit --no-verify` skips the hook.

## Editing the docs site

The docs at [perch.pateason.dev](https://perch.pateason.dev) are a [VitePress](https://vitepress.dev) site in `docs/`. It is published by `.github/workflows/docs.yml` on every push to `main` that changes it. You need Node 22 or newer and pnpm:

```bash
cd docs && pnpm install && pnpm dev      # http://localhost:5173
```

[docs/README.md](docs/README.md) explains how the site is put together, how to retake the screenshots, and how to check it before pushing.

## Commands

| Command | What it does |
|---|---|
| `perch sim` | Everything on this computer, simulated (see above) |
| `perch capture [--camera pi\|sim]` | The capture service |
| `perch uploader` | The uploader service |
| `perch web [--port 80] [--network nm]` | The dashboard. With `--network nm`, it also runs the Wi-Fi watchdog and setup mode through NetworkManager, as on the Pi. |
| `perch settings` | Show current settings |
| `perch set NAME VALUE` | Change a setting, e.g. `perch set post_roll_s 4` or `perch set timezone America/Chicago`. Focus and the motion area are easier on the dashboard's Camera page. |
| `perch reset-password` | Restore the default dashboard login |

The capture service picks up changed settings within a few seconds, between clips, with no restart. The exceptions are video size, frame rate, bitrate, pre-roll and the motion check's size and speed, which need `perch-capture` restarted, and the setup button and ACT light pins, which need `perch-web` restarted. `perch set` says when a restart is needed.

All commands take `--data-dir`. The default is `$PERCH_DATA_DIR`, or `/var/lib/perch` if that isn't set. To use the commands against the simulator's data, add `--data-dir var/sim`.

### Connecting real Spaces

```bash
perch set spaces_endpoint https://nyc3.digitaloceanspaces.com
perch set spaces_region nyc3
perch set spaces_bucket your-bucket
perch set spaces_key YOUR_ACCESS_KEY
perch set spaces_secret YOUR_SECRET
```

Use a private bucket, and an access key limited to that bucket.

## Wi-Fi and setup mode

Perch joins your Wi-Fi with NetworkManager. If it can't reach a saved network for 90 seconds, or the setup button is held for 5 seconds, it starts a hotspot named `Perch-Setup-XXXX`, with password `perchsetup`.

1. Join the hotspot from your phone. The setup page opens by itself.
2. Log in with your dashboard login.
3. Pick your network and enter its password.

Perch then leaves the hotspot to join your network. If it can't, the hotspot comes back within a minute with the reason. An unused hotspot closes after 15 minutes, and Perch tries its saved networks again. Recording carries on the whole time; clips upload once Perch is back online.

The **Wi-Fi** tab in the dashboard shows the current state and the saved networks, and can start setup mode on purpose, for example to move Perch to a new network.

Settings: `setup_after_s` (90), `setup_timeout_s` (900), `hotspot_password`, and `setup_button_gpio` (27, which is physical pin 13; wire the button from that pin to ground; `null` turns the button off).

The amber ACT light, on `status_led_gpio` (22, physical pin 15, through a 330 Ω resistor), shows what Perch is doing: steady while recording, one blink every 2 s when all is well, two blinks with no Wi-Fi, fast blinking in setup mode, and off if the camera service isn't running. See [Status light](SCOPE.md#status-light).

## How clips are stored

Each clip gets a folder named `YYYYMMDD_HHMMSS-HHMMSS`: the start date and time, then the end time.

```
/var/lib/perch/clips/20261219_081502-081531/
    clip.mp4     H.264 video, starting a few seconds before the motion
    thumb.jpg
    meta.json    times, motion score, camera settings
```

- **Crossing midnight:** A clip keeps its start date, so its end time is earlier than its start (`20261219_235950-000012`).
- **Name collisions:** If a name is already taken (for example, the hour repeated when daylight saving ends), the new clip gets `_2`.
- **In Spaces:** Clips go under `<device id>/clips/YYYY/MM/DD/<clip name>/`.

## On the Raspberry Pi (milestone 0, not yet tried)

Flash Raspberry Pi OS Lite (64-bit) with SSH on, as in [ASSEMBLY.md](ASSEMBLY.md#1-bench-test-the-pi-and-camera). Then, from this folder on your computer:

```bash
./deploy/push.sh <you>@perch.local
```

That copies the repository to the Pi and runs [deploy/install.sh](deploy/install.sh) there. Add `--with-wittypi` to also run UUGear's Witty Pi 4 installer. The installer:
- installs the apt packages (Picamera2, GPIO, I2C tools) and turns on I2C and the serial port's hardware,
- creates the `perch` user and `/var/lib/perch`,
- copies the code to `/opt/perch` and installs it in a venv there,
- installs the systemd services, the polkit rule that lets Perch manage Wi-Fi, and the captive-portal DNS file,
- restarts the services and checks that the dashboard answers.

Run the same command again to update the Pi after changing the code. On the Pi itself, `sudo ./deploy/install.sh` from a copy of the repository does the same.

Then open `http://perch.local/`.

## Layout

```
src/perch/
  capture/     motion detection, clip start/stop logic, camera backends (Pi and simulated), the service
  network/     Wi-Fi watchdog and setup mode; NetworkManager and simulated Wi-Fi backends; setup button
  web/         dashboard (FastAPI + Jinja templates), including the Wi-Fi page and captive portal
  clips.py     naming, folders, the clips table
  uploader.py  uploads and retention
  spaces.py    S3 client for Spaces
  sim.py       `perch sim` and the local S3 stand-in
  status_light.py  the ACT light's patterns, driven by perch-web
  settings.py  defaults plus overrides stored in the database
  db.py        SQLite schema and migrations
tests/         unit tests, a fake Picamera2, and the end-to-end test
deploy/        systemd units, the polkit rule and captive-portal DNS setting
docs/          the docs site (VitePress): guide, build pages, reference, screenshots
docs/assembly/ picture instructions: index.html and the PDF printed from it
scripts/       build-docs-pdf.sh and the git hooks that keep the PDF in step
```
