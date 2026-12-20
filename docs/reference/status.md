---
title: What works today
description: Which parts of Perch are built and tested, which are written but not yet run on a Raspberry Pi, and what comes next.
---

# What works today

Perch is being built in the open. The software runs from end to end in the simulator on a computer; the Pi and the feeder come next.

| Piece | State |
| --- | --- |
| Capture: motion detection, pre-roll, clip naming and storage | Built, tested with the simulated camera |
| Dashboard: login, clips, playback, Activity, Camera, Wi-Fi, System, Account | Built, tested |
| Uploader: Spaces uploads with retries, and clearing old clips from the SD card | Built, tested against a local stand-in for Spaces |
| Wi-Fi: watchdog, setup hotspot, captive portal, the Wi-Fi page | Built, tested with simulated Wi-Fi |
| Settings that apply without a restart | Built, tested |
| Raspberry Pi camera (Picamera2), including focus | Written and tested against a stand-in; **not yet run on a Pi** |
| Wi-Fi through NetworkManager, and the setup button | Written and tested against a stand-in; **not yet run on a Pi** |
| The ACT status light | Written and tested against a stand-in; **not yet run on a Pi** |
| The feeder itself | Designed, with [picture instructions](/build/instructions); **not yet built** |
| Species ID | Not started |
| Power manager: sunrise and sunset schedule, battery readings, power-saving modes | Not started |
| A settings page in the dashboard (settings are shown, and changed with `perch set`) | Not started |

## Milestones

| # | Milestone | Done when |
| --- | --- | --- |
| 0 | Bring-up: flash the Pi, SSH in, test the camera | A 10-second 1080p test clip plays on a computer |
| 1 | Capture service | Waving a hand makes correctly named clips, and a 24-hour test runs without a crash |
| 2 | Dashboard | You can browse and play clips from a laptop at `perch.local` |
| 3 | Uploader | After an hour with Wi-Fi off, the backlog uploads on reconnecting |
| 4 | Wi-Fi setup mode | A fresh install can be moved to a new network with only a phone |
| 5 | Species ID | About 50 real feeder clips identified, with accuracy and time per clip measured |
| 6 | Power: the Pi Zero 2 W, Witty Pi, solar kit and power manager | A week on the battery and panels, with daily energy use measured |
| 7 | The feeder, outdoors | A week outside with no water inside, no overheating and no crashes |
| 8 | Polish: charts, a settings page, config backup, updates | |

Milestones 1 to 4 are built and tested in the simulator. What's left for each of them is its "done when" check on a real Pi.

## Planned

- **Species ID**, with a model that runs on the Pi, working through clips from a queue rather than as they're recorded. The clip list and Activity page already have places for it.
- **Power off overnight.** The Pi will shut down after sunset, once uploads finish, and the Witty Pi will wake it at sunrise. With less charge left, it will record at 720p, batch its uploads and, lower still, only record.

## Not planned for the first version

- 4K video: the Pi's hardware encoder tops out at 1080p and 30 frames a second.
- Recording or opening the dashboard at night, while the Pi is powered off.
- A phone app, notifications or live streaming.
- Reaching the dashboard from outside your home network. [Tailscale](https://tailscale.com/) works for that, if you need it.

Later, maybe: birdsong with the clips and identifying birds by sound, recognising individual birds, and cat alerts.
