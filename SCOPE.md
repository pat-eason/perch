# Perch: scope for v1

Perch is a DIY smart bird-feeder camera, modeled on the Birdbuddy Nook. A camera watches a seed tray and records a clip whenever a bird lands. Clips are stored on the device and uploaded to DigitalOcean Spaces. Species are identified later by a local model, and everything shows up on a dashboard on your home network.

_Last updated 2026-12-19._

## Requirements

1. Detect movement and record clips.
2. Store clips locally, namespaced by timestamp: `YYYYMMDD_HHMMSS-HHMMSS`.
3. Upload clips to a DigitalOcean Space.
4. Provide a browser dashboard for clips, activity, metrics and configuration, behind a login (default `perchAdmin` / `perchPassword`).
5. Identify bird species with a local model. This runs from a queue, not in realtime.
6. Join the home Wi-Fi for uploads and other network access.
7. Run its own Wi-Fi network for setup, such as choosing the home network.

## Not in v1

- **4K video.** The Pi's hardware encoder tops out at 1080p30.
- **Overnight recording and dashboard access.** The Pi powers off at night to save battery (see [Power](#power)).
- **Phone app, push notifications and live streaming.**
- **Access from outside the home network.** Use Tailscale if needed.
- **Stretch goals for later:** audio with audio-based ID (BirdNET), naming individual birds, cat alerts.

## Hardware

### Board

| Board | Role |
|---|---|
| Pi Zero 2 WH, **to buy** | The feeder's board. It runs everything. The WH version has the GPIO header fitted. |
| Pi Zero W (ARMv6), **on hand** | Not suitable for the feeder. It has a single core, runs only the 32-bit OS, and has no prebuilt ML runtime for species ID. Keep it for a nest-box camera later, which doesn't need species ID. |
| Pi 3B, **on hand** | The development board until the Zero 2 W arrives. It has the same CPU type (64-bit, quad-core Cortex-A53), so code moves over unchanged. Also the fallback for the feeder if you'd rather not buy a Zero 2 W: it needs a bigger box and uses about twice the power. |

### Parts

Prices are approximate, in USD.

**Electronics**

| Part | Notes | ~$ |
|---|---|---|
| Raspberry Pi Zero 2 WH | Replaces the Zero W for the feeder. The WH has the GPIO header fitted; a plain 2 W needs one soldered on. | 15–18 |
| Raspberry Pi Camera Module 3, standard (not Wide, not NoIR) | 12 MP, autofocus, HDR. Focuses from 10 cm. Its 75° view keeps birds large in the frame, which helps ID. | 25 |
| Pi Zero camera cable, 22→15 pin | Pick a length that suits the enclosure. Not needed with the 3B. | 4 |
| High-endurance microSD, 64–128 GB | For example SanDisk High Endurance or Samsung PRO Endurance. Ordinary cards wear out under constant video writes. | 15–25 |
| Heatsink for the Zero 2 W | | 3 |
| BME280 temperature/humidity sensor | Enclosure health on the dashboard. | 8 |
| Momentary push button, jumper wires | Setup-mode button. | 3 |

**Solar power**

| Part | Notes | ~$ |
|---|---|---|
| UUGear Witty Pi 4 (full size, not the Mini) | Takes 12 V directly (6–30 V input) and supplies the Pi's 5 V. Shuts the Pi down cleanly at night and powers it on before sunrise. Its clock replaces a separate RTC module. Draws about 0.5 mA while the Pi is off. | 35 |
| 12 V LiFePO4 battery, 12 Ah, with low-temperature charge protection | About 150 Wh, roughly 4 days with no sun. For long freezes, see [Power](#power). | 45–70 |
| 12 V monocrystalline solar panel, 50 W | About twice what a sunny southern winter needs. That leaves room to run around the clock later, and covers hot days, when panels produce less. | 45–60 |
| Victron SmartSolar MPPT 75/10 charge controller | LiFePO4 charging profile, stops charging in freezing weather, and a load output that disconnects at low voltage. The Pi reads its live data over Bluetooth, so no extra wiring. | 65–80 |
| Inline blade fuse holder and 10 A fuse | On the battery's positive lead. | 8 |
| MC4 panel extension cable; 18 AWG outdoor two-conductor cable | Panel to controller; controller to the feeder's junction box. | 20–30 |
| Weatherproof box for the battery and controller, about 250×200×100 mm | At the base of the pole, or on the panel's post. | 20–30 |
| Solar panel mounting bracket with adjustable tilt | | 15–25 |
| 40-pin GPIO header extender or splitter | Only if the Witty Pi leaves no room to connect the BME280 and setup button. | 5 |

A budget alternative to the Victron is a generic 10 A PWM controller with a LiFePO4 setting (about $20). It charges less efficiently, and the Pi can't read battery data from it.

**Enclosure and feeder**

| Part | Notes | ~$ |
|---|---|---|
| IP65 ABS junction box, about 150×100×70 mm | Holds the Pi and camera. | 12 |
| Clear acrylic sheet, 2–3 mm, plus silicone sealant | Window for the camera. | 8 |
| PG7 or PG9 cable gland | Where the power cable enters. | 3 |
| M12 breather vent (pressure-equalizing membrane) | Stops condensation fogging the window. | 5 |
| Silica gel packs | Replace each season. | 5 |
| M2.5 nylon standoff kit | Mounts the Pi inside the box. | 8 |
| Untreated cedar boards (1×6), stainless screws, exterior wood glue | Feeder body, tray and roof. | 30–40 |
| 3/8" hardwood dowel | Perch rail at a fixed focus distance. | 3 |
| Feeder pole or 4×4 post, with mount | A rigid mount causes fewer false triggers than a hanging feeder. | 20–30 |
| Squirrel/raccoon baffle | | 15–25 |

**Optional, later**

| Part | Notes | ~$ |
|---|---|---|
| AM312 mini PIR sensor | A second check to reject false triggers. | 2 |
| INMP441 I2S microphone | Audio in clips; BirdNET later. | 6 |
| USB Wi-Fi adapter with external antenna, plus micro-USB OTG adapter | Only if the signal at the feeder is weak. | 15 |

**Rough total:** $75–85 for electronics (including the Zero 2 WH), $250–350 for solar power, and $110–140 for the enclosure and feeder.

### Physical layout

- **Camera:** The junction box sits at the back of the feeder. The camera looks forward across the tray at a perch rail 15–25 cm from the lens. Lock focus at that distance: picamera2's `LensPosition` is 1 ÷ distance in metres, so 20 cm is `5.0`.
- **Roof:** It covers both the tray and the box. This keeps seed dry, shades the lens and keeps rain off the window.
- **Tray:** It needs drainage (mesh or drilled holes). A seed hopper behind or above the tray is optional.
- **Orientation:** Face the camera away from the afternoon sun (roughly north in the northern hemisphere), so birds aren't backlit.
- **Mounting:** On a pole about 5 ft high, with the baffle below the feeder.
- **Solar panel:** In full sun, facing south and tilted steeply for the low winter sun (about your latitude plus 15°). It can sit on top of the feeder pole, doubling as the roof, or on its own post nearby. The battery box goes at the base of the pole.
- **Distance from cover:** About 10 ft from shrubs. That's close enough for birds to escape and far enough that cats can't ambush from cover.
- **Heat:** In a southern summer, heat is the main risk, not cold.
  - Keep both boxes in shade (a panel on top of the pole can shade them) and use light colors.
  - Never leave the battery box in direct sun. LiFePO4 batteries wear faster when hot, and most stop charging above about 45–55 °C.
  - The Zero 2 W slows itself down when it gets hot. The Witty Pi can also shut it down at a set temperature.
  - Humid air makes condensation more likely, so the breather vent and silica gel matter.

### Power

The feeder runs on a solar panel and a battery. A Pi can't sleep the way the Nook's custom hardware does, so it powers off overnight instead. Birds don't feed in the dark, and winter nights are when power is scarcest.

```
solar panel ─► charge controller ─► 12 V LiFePO4 battery
                     │
                     │ load output (disconnects if the battery gets too low)
                     ▼
               Witty Pi 4 (12 V → 5 V, clock, on/off schedule) ─► Pi Zero 2 WH
```

**Daily schedule:** The Witty Pi powers the Pi on 30 minutes before sunrise. About an hour after sunset, Perch finishes its uploads and shuts down cleanly, and the Witty Pi cuts power. Times are calculated from your location with the `astral` library and reset each day.

**Energy budget.** These are estimates; milestone 6 measures the real numbers.

| | Winter | Summer |
|---|---|---|
| Hours on | ~11 | ~16 |
| Pi and camera at ~2 W, plus ~10% conversion loss | ~24 Wh | ~35 Wh |
| Charge controller's own draw, all day | ~5–10 Wh | ~5–10 Wh |
| **Total per day** | **~30–35 Wh** | **~40–45 Wh** |

Running around the clock instead would use about a third more energy in winter.

**Panel size** depends on how much sun you get in December, measured in peak sun hours (PSH). Rule of thumb: panel watts ≈ daily Wh ÷ (PSH × 0.7), plus headroom to recharge after cloudy spells.

| December sun | Example regions | Panel |
|---|---|---|
| 3+ PSH | US South and Southwest | 30 W |
| About 2 PSH | Most of the US | 50 W |
| 1–1.5 PSH | Pacific Northwest, Great Lakes, New England, UK | 100 W |

Perch is in a mild, sunny southern climate, so it gets a 50 W panel. That's more than the table needs, but it costs only about $15 more than 30 W. It's enough to run around the clock, and it covers hot days, when panels produce less.

**Battery:** A 12 V 12 Ah LiFePO4 battery holds about 150 Wh, roughly 4 days with no sun. LiFePO4 can't be charged below freezing (0 °C / 32 °F). Its built-in protection and the Victron both pause charging until it warms up, so in a long freeze it runs on its reserve. If your winters stay below freezing for days at a time, either get a bigger battery (20 Ah or more), or use a 12 V AGM lead-acid battery instead. AGM charges in the cold, but only about half its capacity is usable, so it needs to be 20 Ah or more, and it's much heavier. Perch's mild winters are fine for LiFePO4: the occasional freezing night doesn't matter, because charging happens in the daytime.

**Low battery:** Perch scales back as the battery drains (see [Power manager](#power-manager)). If it still runs low, the Witty Pi shuts the Pi down and restarts it once the voltage recovers. As a last resort, the controller's load output disconnects to protect the battery.

**Undervoltage:** The dashboard also shows the Pi's own undervoltage warnings, read from `vcgencmd get_throttled`.

## Software

The platform is Raspberry Pi OS Lite 64-bit and Python 3. Each part runs as a systemd service. One SQLite database, in WAL mode, holds the clip records, the job queues, metrics and configuration. The database file is readable only by the `perch` user, because it stores the Spaces keys.

```
camera ─► perch-capture ─► /var/lib/perch/clips/<YYYYMMDD_HHMMSS-HHMMSS>/
               │
               ▼
         SQLite (clips, detections, metrics, config, users)
          │               │                  │
   perch-uploader   perch-identify      perch-web ◄── browser (perch.local)
   → DO Spaces      (low priority)     + Wi-Fi watchdog and setup hotspot
                                            ▲
                                            │
                                       perch-power (on/off schedule, battery, power modes)
```

### Services

| Service | Job | Main libraries |
|---|---|---|
| `perch-capture` | Camera, motion detection, recording, thumbnails | picamera2, numpy, PyAV |
| `perch-uploader` | Uploads to Spaces; local retention | boto3 |
| `perch-identify` | Species ID queue | LiteRT (formerly the TFLite runtime), numpy, Pillow |
| `perch-web` | Dashboard, login, settings; the Wi-Fi watchdog, setup hotspot and captive portal | FastAPI, Jinja2, uvicorn; NetworkManager via `nmcli` |
| `perch-power` | Daily on/off schedule, battery readings, power modes, clean evening shutdown | astral, victron-ble, Witty Pi 4 software |

### Capture

- **Streams:** The main stream records 1920×1080 at 30 fps as H.264, about 5 Mbps, all configurable. A second, low-resolution 320×240 stream is used only for motion detection.
- **Motion detection:** Each frame is compared with a running background, within a region you draw around the perch and tray. A clip starts when enough pixels change for several frames in a row.
- **Clip timing:**
  - A 3 s pre-roll comes from a circular buffer, so clips catch the bird landing.
  - Recording continues for 5 s after motion stops.
  - Clips with less than 0.5 s of motion are discarded. (Every clip is at least pre-roll plus post-roll long, so a minimum clip length wouldn't filter anything; motion duration does.)
  - Clips are split at 60 s.
- **Thumbnail:** A JPEG of the frame with the most motion.
- **Nights:** The Pi is powered off overnight (see [Power](#power)), so there's no night recording.
- **Saving:** Clips are written into `incoming/`. The finished clip folder is moved into place in one step, so other services never see a partial clip.

### Clip storage and naming

Each clip gets its own folder, named after its timestamp:

```
/var/lib/perch/clips/
  20261219_081502-081531/
    clip.mp4       # H.264 in MP4 (remuxed, not re-encoded) so browsers play it directly
    thumb.jpg
    meta.json      # times, motion score, camera settings, time-sync flag
```

Dashboard downloads use the full name, for example `20261219_081502-081531.mp4`.

Naming rules:

- **Time zone:** Times use the configured local time zone.
- **Date:** The name carries the start date only. A clip that crosses midnight ends with a time earlier than its start, for example `20261219_235950-000012`.
- **Collisions:** If a name already exists (the repeated hour when daylight saving time ends, or two clips in the same second), add `_2`, `_3` and so on.
- **Unreliable clock:** Clips recorded before the clock is reliable (no RTC and no network yet) are flagged `time_unsynced` in `meta.json`.

**Spaces layout:** Clips go to `<bucket>/<device-id>/clips/YYYY/MM/DD/<clip name>/…`. The device-id prefix lets a second Perch share the bucket. Use a private bucket and an access key limited to that bucket.

**Retention:**

- **On the device:** Delete a clip folder once it has been uploaded and is older than 14 days. If free space drops below 15%, delete earlier, oldest uploaded clips first. Clips that haven't been uploaded are deleted only if free space drops below 5%, and each deletion is logged.
- **In Spaces:** An optional lifecycle rule expires old clips.

**Cost:** Spaces is $5/month for 250 GiB of storage and 1 TiB of outbound transfer, then $0.02/GiB stored.

### Data model (SQLite)

| Table | Fields |
|---|---|
| `clips` | id, name, started_at, ended_at, duration_s, path, size_bytes, motion_score, upload_status, uploaded_at, id_status, top_species, top_confidence |
| `detections` | id, clip_id, species_code, common_name, confidence, frames_seen, source (`model` or `user`) |
| `metrics` | ts, cpu_temp_c, load_1m, mem_used_mb, disk_free_mb, wifi_rssi_dbm, throttled_flags, box_temp_c, box_humidity, battery_v, charge_a, load_a, solar_w, power_mode |
| `config` | key, value |
| `users` | username, password_hash, must_change_password |

### Species ID

1. Take pending clips oldest first. Decode about one frame per second, up to 15 frames.
2. Run a detector, EfficientDet-Lite0 trained on the COCO dataset, to find birds. It also records cats and dogs for later pet alerts.
3. Crop each bird and classify it with Google's AIY Birds V1 model (MobileNet, 965 species).
4. Keep only species on your local list, a CSV exported from your county's eBird checklist. This is the biggest accuracy gain.
5. Combine the frames into a per-clip result and store the top 3. Below a 0.5 confidence threshold, the clip is marked "unidentified".
6. In the dashboard you can confirm or correct the species. Corrections are saved as `source=user`, which can serve as training data later.

The worker runs at the lowest CPU priority and handles one clip at a time. It pauses while a clip is recording or when the CPU is above 75 °C. On a Zero 2 W this should take a few seconds per clip; milestone 5 measures it.

Prior work to borrow from: WhosAtMyFeeder uses the same detector-plus-classifier pipeline.

### Dashboard

The dashboard is served over HTTP on the home network at `http://perch.local`, using mDNS. It's offline overnight while the Pi is powered off.

| Page | Contents |
|---|---|
| Clips | Thumbnail grid, filter by date or species, upload and ID status |
| Clip detail | Player, species results, correct species, download, delete |
| Activity | Visits per hour and day, species counts, first and last seen |
| Metrics | CPU temperature, load, memory, disk, Wi-Fi signal, undervoltage, upload and ID queue depth, enclosure temperature and humidity |
| Power | Battery voltage and estimated charge, solar watts, energy in and out today, power mode, next shutdown and wake times |
| Camera | Live view, focus, motion area and sensitivity. Built. |
| Settings | Video quality, clip timing, power schedule and modes, location and time zone, retention, Spaces credentials, Wi-Fi, password |

**Camera page:**

- **Who owns the camera:** perch-capture owns it, so the dashboard can't take pictures itself. While the Camera page is open, the dashboard keeps touching a request file in the data folder. Capture then writes `preview.jpg` about once a second, and stops 15 s after the page closes, to spare the SD card.
- **Live settings:** The capture service checks the `config` table every 2 s. Changes apply between clips, so a clip is never refocused halfway: a new motion detector and clip timing, and the new focus through `LensPosition`. Motion is ignored for 1.5 s while the lens moves. Video size, frame rate, bitrate and pre-roll still need a restart of perch-capture.
- **Focus:** A slider from 0 to 12 dioptres, saved as you drag. The page shows it as a distance (100 ÷ dioptres, in cm), with an Autofocus switch.
- **Motion area:** Drag a box on the live view. It's saved as fractions of the frame, so it works at any preview size.

Login:

- The default account is `perchAdmin` / `perchPassword`. Passwords are stored as hashes (argon2 or bcrypt).
- Sessions use a signed cookie (HttpOnly, SameSite=Lax).
- Login attempts are rate-limited.

### Wi-Fi setup mode

The onboard Wi-Fi chip can't reliably run its own network and join yours at the same time. So Perch uses a fallback hotspot instead:

1. **Normal operation:** NetworkManager joins a saved network.
2. **Starting setup mode:** If there's no connection for 90 s (at boot or any time after), or the setup button is held for 5 s, Perch starts a hotspot called `Perch-Setup-XXXX` (WPA2).
3. **On your phone:** Join the hotspot and a setup page opens automatically (a captive portal). Pick a network, enter its password, and optionally set the time zone and location. The page also sets the Pi's clock from the phone.
4. **After setup:** The hotspot shuts down, Perch joins the network, and the page shows the new address (`perch.local`).
5. **Timeout:** If setup mode sits idle for 15 minutes, the hotspot closes and Perch retries the home Wi-Fi.
6. **Capture keeps running throughout.** Clips just wait in the upload queue.

Prior work to borrow from: the comitup project.

**How it's built** (`src/perch/network/`, milestone 4):

- **No separate `perch-net` service.** The watchdog runs inside the dashboard process (`perch web --network nm`). The setup page needs both anyway, and it saves one Python process's memory on the 512 MB Zero 2 W.
- **No root.** A polkit rule lets the `perch` user manage NetworkManager. The dashboard's systemd unit grants `CAP_SYS_TIME` for setting the clock, plus port 80.
- **Hotspot.** A NetworkManager connection, `perch-setup`: access-point mode, WPA2, channel 6, address 10.42.0.1. Its shared mode provides DHCP and DNS for phones.
- **Captive portal.** A dnsmasq setting answers every DNS name with 10.42.0.1. Phones check for internet by fetching pages such as `captive.apple.com`, and the dashboard redirects those requests to the Wi-Fi page, so the page opens by itself.
- **Login required.** The setup page asks for the dashboard login, because the hotspot's password is a published default. A new Perch uses the default login, so first-time setup is unaffected.
- **Scanning.** Perch scans before starting the hotspot and shows that list, because the radio may not scan while it's a hotspot. There's an "Other network" field for hidden networks.
- **A bad password doesn't break a working setup.** A newly entered network gets its own profile, which replaces an older one for the same network only after it connects. If it can't connect, the new profile is deleted, and Perch goes back to setup mode or to the network it was on.
- **No saved networks.** If none is saved, setup mode starts right away rather than after 90 s.
- **Uploads while offline.** If Spaces can't be reached at all, the uploader checks every 30 s and doesn't count it against the clip. The backlog starts uploading soon after Wi-Fi returns instead of waiting out a long retry delay.
- **The Wi-Fi page** also works on the home network. It shows the state and offline time, lists saved networks with a Forget button, has start and leave buttons for setup mode, and shows recent Wi-Fi events.

Changes from the steps above:

- **Step 3:** The location is left for the power milestone. A phone's location can only be read over HTTPS, so it will be typed in.
- **Step 4:** The phone loses its connection as soon as Perch leaves the hotspot. So the page shows the new address and what to do *before* Perch switches. If the join fails, the hotspot comes back with the reason.

### Status light

Two lights and two buttons, so the feeder can be checked at a glance from the ground.

- **PWR (green):** wired straight to the Pi's 3.3 V pin, so it's on whenever the Pi has power.
- **ACT (amber):** driven by Perch on GPIO 22 (`status_led_gpio`):

  | ACT light | Meaning |
  |---|---|
  | On, steady | Recording a clip |
  | One short blink every 2 s | Watching the feeder, Wi-Fi connected |
  | Two short blinks every 2 s | Watching the feeder, but no Wi-Fi |
  | Fast blinking | Wi-Fi setup mode |
  | Off, with PWR on | The camera service isn't running |

- **POWER:** wired to the Witty Pi's switch line (GPIO 4). A tap turns the Pi on, or shuts it down cleanly.
- **SETUP:** GPIO 27 (`setup_button_gpio`). Hold it for 5 s to start Wi-Fi setup mode.

The capture service writes a small status file, and perch-web, which owns the Wi-Fi watchdog, drives the light from it (`perch.status_light`).

### Power manager

- **Daily schedule:** Each morning, `perch-power` calculates sunrise and sunset for the configured location and sets the Witty Pi's next shutdown and wake times.
- **Battery readings:** It reads the charge controller over Bluetooth, using Victron's "Instant Readout" broadcasts decoded by the `victron-ble` library. That gives battery voltage, charge and load current, solar watts, and energy harvested today. If Bluetooth fails, it falls back to the Witty Pi's input-voltage reading.
- **Charge estimate:** LiFePO4 voltage barely changes until the battery is nearly empty, so the charge level combines voltage with energy in and out.
- **Evening shutdown:** Capture stops, the upload queue gets up to 30 minutes to finish, and then the Pi shuts down. Species ID that doesn't finish waits until the next day.

Power modes, by battery charge:

| Mode | When | What changes |
|---|---|---|
| Normal | Battery healthy | Everything as configured |
| Eco | About 30% left | 720p video, species ID only while the battery is charging, uploads in batches |
| Saver | About 15% left | Capture and local storage only; uploads and ID wait for the battery to recover |
| Off | Below the Witty Pi's cutoff voltage | The Pi shuts down, and restarts when the voltage recovers |

### Local simulation

`perch sim` runs the whole system on a laptop, with no Pi, camera or Spaces account:

- **Simulated camera:** It draws a feeder and sends cartoon birds at random, or on demand with the dashboard's "Send a bird" button. It can also loop a real video instead. It records real H.264 MP4s with pre-roll, so motion detection, clip storage and the dashboard run unchanged.
- **Local S3 stand-in:** A moto server takes Spaces' place, so the real uploader code runs against it.
- **Everything else:** The real capture service, uploader and dashboard, in one process.

Every hardware or network dependency sits behind an interface with a simulated version. Later milestones follow the same pattern: a fake species identifier, a fake Wi-Fi manager, and a fake battery and Witty Pi.

The test suite includes an end-to-end test of the same wiring: a simulated bird becomes a clip on disk, is uploaded to the S3 stand-in, and is listed and playable in the dashboard.

### Default configuration

| Setting | Default |
|---|---|
| Video | 1920×1080 @ 30 fps, 5 Mbps |
| Pre-roll / post-roll | 3 s / 5 s |
| Minimum motion / maximum clip length | 0.5 s / 60 s |
| Motion region | Whole frame, until you draw one |
| Overnight | Powered off from 1 h after sunset until 30 min before sunrise |
| Power modes | Eco at about 30% battery, Saver at about 15% |
| Local retention | 14 days after upload; keep at least 15% disk free |
| ID confidence threshold | 0.5 |
| Dashboard login | `perchAdmin` / `perchPassword` |
| Setup hotspot | `Perch-Setup-XXXX`, password `perchsetup`; starts after 90 s offline, closes after 15 min unused |
| Setup button | GPIO 27 (physical pin 13) to ground; hold 5 s |

## Milestones

| # | Milestone | Done when |
|---|---|---|
| 0 | Bring-up on the 3B: flash the OS headless, SSH in, test the camera with `rpicam-vid`. Milestones 0–5 can all be done on the 3B. | A 10 s 1080p test clip plays on the Mac |
| 1 | Capture service: motion, pre-roll, naming rules, folder layout | Waving a hand at the camera produces correctly named clips, and a 24-hour test runs without a crash |
| 2 | Dashboard: login, clip list, playback, basic metrics | You can browse and play clips from a laptop at `perch.local` |
| 3 | Uploader: Spaces sync and retention | After an hour with Wi-Fi off, the backlog uploads on reconnect |
| 4 | Wi-Fi setup mode | A fresh install can be moved onto a new network using only a phone |
| 5 | Species ID | About 50 real feeder clips are identified, with accuracy and time per clip measured |
| 6 | Power: move the software to the Zero 2 WH and add the Witty Pi, the solar kit and the power manager | A week on the battery and panel (a porch is fine), with daily energy use measured against the budget |
| 7 | Enclosure and feeder build, then install outdoors. The build can start alongside milestones 1–6. | A week outdoors with no water inside, no overheating slowdowns and no crashes |
| 8 | Polish: activity charts, settings UI, config backup, updates | |

**Progress as of 2026-12-19:**
- **Built and tested on the Mac in the simulator:** milestones 1–3 (capture, dashboard, uploader), plus basic Activity and System pages, and the Camera page (live view, focus, motion area).
- **Pi camera backend:** written and tested against a fake Picamera2, but not yet run on hardware.
- **Milestone 4 (Wi-Fi setup mode):** built and tested in the simulator, which has pretend networks and routers you can switch off. The NetworkManager backend is tested against a fake `nmcli`.
- **Still to do for 1–4:** each "done when" check on the real hardware, starting with milestone 0 on the 3B. For milestone 4, first check whether the Pi's radio can scan while it's a hotspot, and that iPhones and Android phones open the setup page by themselves.

## Open decisions

1. Power off overnight (the default), or run around the clock. The 50 W panel covers either, so this is just a setting.
2. Wi-Fi signal strength at the install spot.
3. Local time (the current default) or UTC in clip names.
4. Spaces: region, bucket name, and whether old clips expire.
5. Whether to force a password change at first login.

Decided:

- 2026-12-19: The feeder board is a Pi Zero 2 WH (to buy). The Pi 3B is the development board until it arrives.
- 2026-12-19: Solar and battery power. The install spot is more than 3 m from an outlet.
- 2026-12-19: The climate is mild and sunny (US South), so the kit is a 50 W panel and a 12 Ah LiFePO4 battery. Summer heat, not cold, is the main risk.
- 2026-12-19: PWR and ACT lights and POWER and SETUP buttons, in a small box under the floor.
