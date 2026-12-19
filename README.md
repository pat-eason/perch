# Perch

A DIY smart bird-feeder camera for Raspberry Pi, in the spirit of the Birdbuddy Nook. A camera watches the seed tray and records a clip whenever a bird lands. Clips are stored on the device and uploaded to DigitalOcean Spaces. A dashboard on your home network shows clips, activity and system health. Species identification is coming later.

The plan, parts list and milestones are in [SCOPE.md](SCOPE.md).

## Status

| Piece | State |
|---|---|
| Capture: motion detection, pre-roll, clip naming and storage | Built, tested with the simulated camera |
| Dashboard: login, clips, playback, activity, system | Built, tested |
| Uploader: Spaces uploads with retries, local retention | Built, tested against a local S3 server |
| Raspberry Pi camera backend (Picamera2) | Written and tested against a fake Picamera2; **not yet run on hardware** |
| Species ID, Wi-Fi setup mode, power manager, settings page | Not started |

## Run it on your computer

You don't need a Pi. `perch sim` runs the whole system in one process:
- a simulated camera that draws a feeder and sends cartoon birds
- the real capture service and motion detection
- the real uploader, pointed at a local S3 server standing in for Spaces
- the dashboard

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/perch sim
```

Open http://127.0.0.1:8080 and log in with `perchAdmin` / `perchPassword`. A bird arrives about every 45 seconds, or press **Send a bird** for one now. Its clip shows up when the bird leaves.

Simulator options:

| Option | What it does |
|---|---|
| `--bird-interval 20` | Average seconds between random birds; `0` means only when you send one |
| `--video path/to/feeder.mp4` | Loop a real video as the camera feed instead of the drawn scene |
| `--fresh` | Start with an empty data folder |
| `--port 8080`, `--s3-port 9000` | Ports for the dashboard and the S3 stand-in |

**Data:** Clips, the database and settings go in `./var/sim`.

**S3 stand-in:** It keeps uploads in memory, so it starts empty each run, and clips already on disk upload again. Browse what's in it at http://127.0.0.1:9000/moto-api/.

## Tests

```bash
.venv/bin/python -m pytest
```

The suite includes an end-to-end test. It sends a simulated bird and checks the clip goes all the way through: a playable H.264 file on disk, upload to the local S3 server, and listing and playback in the dashboard.

## Commands

| Command | What it does |
|---|---|
| `perch sim` | Everything on this computer, simulated (see above) |
| `perch capture [--camera pi\|sim]` | The capture service |
| `perch uploader` | The uploader service |
| `perch web [--port 80]` | The dashboard |
| `perch settings` | Show current settings |
| `perch set NAME VALUE` | Change a setting, e.g. `perch set post_roll_s 4` or `perch set timezone America/Chicago` |
| `perch reset-password` | Restore the default dashboard login |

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

```bash
sudo apt install -y python3-picamera2 python3-venv
sudo useradd --system --home /var/lib/perch --groups video perch
sudo mkdir -p /opt/perch /var/lib/perch && sudo chown perch: /var/lib/perch
# copy this repository to /opt/perch, then:
sudo python3 -m venv --system-site-packages /opt/perch/.venv   # so Picamera2 is importable
sudo /opt/perch/.venv/bin/pip install -e /opt/perch
sudo cp /opt/perch/deploy/systemd/*.service /etc/systemd/system/
sudo systemctl enable --now perch-capture perch-uploader perch-web
```

Then open `http://<pi address>/`.

## Layout

```
src/perch/
  capture/     motion detection, clip start/stop logic, camera backends (Pi and simulated), the service
  web/         dashboard (FastAPI + Jinja templates)
  clips.py     naming, folders, the clips table
  uploader.py  uploads and retention
  spaces.py    S3 client for Spaces
  sim.py       `perch sim` and the local S3 stand-in
  settings.py  defaults plus overrides stored in the database
  db.py        SQLite schema and migrations
tests/         unit tests, a fake Picamera2, and the end-to-end test
deploy/        systemd units
```
