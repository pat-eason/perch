# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Perch is a DIY smart bird-feeder camera for a Raspberry Pi (a Birdbuddy Nook clone): motion-triggered clips, stored locally, uploaded to DigitalOcean Spaces, with a FastAPI dashboard. [SCOPE.md](SCOPE.md) has requirements, parts and milestones; [README.md](README.md) has user-facing run instructions and a status table; [ASSEMBLY.md](ASSEMBLY.md) and `docs/assembly/` are hardware build guides. `docs/` is also the VitePress docs site published to GitHub Pages (https://perch.pateason.dev, a custom domain set in the repository's Pages settings) by `.github/workflows/docs.yml`; it includes `SHOPPING.md` and `ASSEMBLY.md` by line range and serves `docs/assembly/` as-is, and [docs/README.md](docs/README.md) is its maintainer guide. `docs/assembly/perch-assembly.pdf` is printed from `docs/assembly/index.html` and must be committed together with it: the pre-commit hook in `scripts/git-hooks/` does this when it's on (`git config core.hooksPath scripts/git-hooks`); otherwise run `./scripts/build-docs-pdf.sh` and stage the PDF yourself. Python ≥ 3.11, package in `src/perch`.

Several pieces (Picamera2 backend, NetworkManager Wi-Fi, ACT light, focus control) are written and tested only against fakes and are **not yet run on hardware**. Don't assume they work on a real Pi.

## Commands

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'   # setup
.venv/bin/perch sim --fresh        # whole system on this machine; dashboard at http://127.0.0.1:8080 (perchAdmin / perchPassword)
.venv/bin/python -m pytest         # all tests
.venv/bin/python -m pytest tests/test_capture_logic.py -k name   # single test
./deploy/push.sh you@perch.local   # rsync to the Pi and run deploy/install.sh (re-run to update)
./scripts/build-docs-pdf.sh        # rebuild docs/assembly/perch-assembly.pdf from index.html (needs Chrome/Chromium)
cd docs && pnpm install && pnpm dev   # docs site (VitePress) at http://localhost:5173; `pnpm build && pnpm cards && pnpm check` before pushing
.venv/bin/python docs/scripts/capture.py   # retake the docs' annotated screenshots from a fresh simulator
git config core.hooksPath scripts/git-hooks   # once per clone: commits that change index.html rebuild and include the PDF
```

`.claude/launch.json` defines preview servers: `perch-sim`, `perch-sim-new-device` (starts in Wi-Fi setup mode), `assembly-docs`, and `perch-docs` (the docs site). Useful `perch sim` flags: `--bird-interval N` (0 = only on demand), `--video file.mp4`, `--wifi-setup`. There is no linter or formatter config.

CLI commands (`perch capture|uploader|web|settings|set|reset-password`) all take `--data-dir`, defaulting to `$PERCH_DATA_DIR` or `/var/lib/perch`; `sim` defaults to `./var/sim`. Use `--data-dir var/sim` to inspect the simulator's data.

## Architecture

On the Pi, three separate systemd services (`deploy/systemd/`) cooperate **only through the data directory** (SQLite DB plus files), never by calling each other:

- **perch-capture** (`capture/`): owns the camera. `service.py` runs the loop; `motion.py` detects motion on small grayscale frames; `recorder.py` is pure start/stop-clip decision logic (time + motion in, `Decision` out), which is why it's easy to unit test. Camera backends implement the `Camera` ABC in `capture/camera.py` (`pi_camera.py` for Picamera2, `sim_camera.py` for the simulator); `open_camera` picks one.
- **perch-uploader** (`uploader.py`, `spaces.py`): uploads finished clips to S3-compatible Spaces with retries and applies local retention.
- **perch-web** (`web/`): FastAPI + Jinja dashboard. It also runs the Wi-Fi watchdog/setup mode (`network/`) and drives the ACT LED (`status_light.py`) because it has the gpio group.

`perch sim` (`sim.py`) runs all of these in **one process** with the simulated camera, a moto in-process S3 server standing in for Spaces, and `SimWifi`. Tests use the same pieces, so most behaviour can be verified without hardware.

Cross-service conventions worth knowing:

- **Settings** (`settings.py`): a `Settings` dataclass of defaults in code; overrides live in the DB `config` table (`db.py` has schema and migrations). Changing settings via `perch set` or the dashboard needs no restart: the capture service fingerprints the `config` table every ~2 s and applies changes between clips. Exceptions are listed in `settings.py`: `CAPTURE_RESTART_FIELDS` (video size, frame rate, bitrate, motion size and fps, pre-roll) need a perch-capture restart, and `WEB_RESTART_FIELDS` (the setup button and LED GPIO pins) a perch-web restart; `perch set` says which. Secret fields are listed in `SECRET_FIELDS`.
- **Camera page / live view** (`camera_link.py`): perch-web can't touch the camera, so it touches a `preview-request` file and capture writes `preview.jpg` ~1/s only while someone is watching (to spare the SD card).
- **Status light** (`status_light.py`): capture writes a status file in the data dir; perch-web reads it and drives the LED patterns.
- **Wi-Fi** (`network/`): `NetworkService` talks to a backend through the protocol in `network/base.py` (`NmWifi` = NetworkManager via `nmcli` on the Pi, `SimWifi` = pretend). After 90 s without Wi-Fi, or when the setup button is held, it starts a hotspot with a captive portal pointing at the Wi-Fi page. `perch web --network nm` enables it.
- **Clip storage** (`clips.py`): each clip is a folder `YYYYMMDD_HHMMSS-HHMMSS` (start date; end time may be earlier across midnight; `_2` suffix on collision) holding `clip.mp4`, `thumb.jpg`, `meta.json`, plus a row in the `clips` table. In Spaces they go under `<device id>/clips/YYYY/MM/DD/<name>/`.

## Testing

`tests/conftest.py` provides `data_dir`, `storage`, `conn` and `add_clip` fixtures and puts `tests/` on `sys.path` so `fake_picamera2.py` can stand in for Picamera2. `tests/test_e2e.py` has the two end-to-end tests (bird visit → clip → upload → dashboard; Wi-Fi outage → setup mode → rejoin → upload). When adding hardware-facing code, follow the existing pattern: a fake (`fake_picamera2`, fake `nmcli`, fake LED) plus tests against it.

## Deploying

`deploy/install.sh` is idempotent: it installs apt packages, creates the `perch` user and `/var/lib/perch`, copies code to `/opt/perch` (venv created with `--system-site-packages` so apt's numpy/av/picamera2 are reused), installs systemd units, the polkit rule that lets Perch manage Wi-Fi, and the captive-portal dnsmasq file. `var/` (simulator data) is git-ignored.
