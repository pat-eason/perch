---
description: Run the whole of Perch on your computer with perch sim, a drawn camera and pretend birds, before buying any hardware.
card: /screenshots/readme-clips-dark.webp
---

# Try it on your computer

You don't need a Raspberry Pi to see Perch working. `perch sim` runs the whole system in one program on a Mac or a Linux computer:

- a pretend camera that draws a feeder, with cartoon birds that come and go,
- the real capture service and motion detection, making real clips,
- the real uploader, sending clips to a small stand-in for Spaces on your computer,
- the Wi-Fi watchdog and setup mode, with pretend networks,
- and the dashboard, exactly as the Pi serves it.

## Run it

You need Python 3.11 or newer, and [git](https://git-scm.com/).

```bash
git clone https://github.com/pat-eason/perch.git
cd perch
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/perch sim
```

Open **http://127.0.0.1:8080** and log in with `perchAdmin` and the password `perchPassword`. A bird arrives about every 45 seconds. Its clip shows up when the bird leaves.

![The simulator's clip list, with three numbered parts](/screenshots/sim.webp)

<div class="callouts">

1. **Send a bird** sends one now, instead of waiting. Its clip shows up about 10 seconds later. Only the simulator has this button.
2. **Simulated camera and storage**: a note that this is the simulator, with the address of the stand-in for Spaces.
3. **A clip.** Click it to watch it. Everything else works as on the Pi: see [Clips](/guide/clips).

</div>

Press <kbd>Ctrl</kbd> <kbd>C</kbd> in the terminal to stop it. Clips, the database and settings are kept in `var/sim` inside the folder, so they're still there next time.

## Things to try

- **Focus.** On the [Camera](/guide/camera) page, turn **Autofocus** off and drag the focus slider. The simulator blurs its picture the way the Pi camera would: it's sharp at 8.5, about 12 cm, where the feeder puts the perch.
- **The motion area.** Drag across the live view to draw one, and save it. Birds outside it no longer make clips.
- **Light and dark.** Open the menu under your initial (top right) and pick **Light** or **Dark**.
- **Losing Wi-Fi.** See below.

## Pretend Wi-Fi

The [Wi-Fi](/guide/wifi) page has a **Simulated Wi-Fi** panel at the bottom. Uploads only get through while the pretend Wi-Fi is connected, as on the Pi.

![The Simulated Wi-Fi panel with three numbered parts](/screenshots/sim-wifi.webp)

<div class="callouts">

1. **A pretend network** in range of Perch, with its password and whether its router is on. Perch starts out on **Backyard**.
2. **Switch off** turns that router off. After 90 seconds Perch starts setup mode. Clips recorded meanwhile wait, then upload once Perch is back on.
3. **Hold the setup button** does what holding the button on the feeder for 5 seconds does: setup mode starts at once.

</div>

You can't join a pretend hotspot, so your browser plays the part of the phone that joined it. To see a brand-new Perch, which starts in setup mode because it has no Wi-Fi saved, run:

```bash
.venv/bin/perch sim --fresh --wifi-setup
```

Then pick **Backyard** on the Wi-Fi page, with the password `birdseed`. Try a wrong password first to see what happens.

To check the captive portal (the page a phone opens by itself when it joins the hotspot), ask the way an iPhone does. It should be sent to the Wi-Fi page:

```bash
curl -i -H "Host: captive.apple.com" http://127.0.0.1:8080/hotspot-detect.html
```

## Options

| Option | What it does |
| --- | --- |
| `--bird-interval 20` | Average seconds between birds. `0` means only when you send one. |
| `--video feeder.mp4` | Loop a real video as the camera's picture instead of the drawn scene. |
| `--fresh` | Start with an empty data folder. |
| `--wifi-setup` | Start like a brand-new Perch with no saved Wi-Fi, in setup mode. |
| `--port 8080`, `--s3-port 9000` | Ports for the dashboard and the stand-in for Spaces. |
| `--host 0.0.0.0` | Let other devices on your network open the dashboard, such as your phone, at your computer's address. |

The stand-in for Spaces keeps uploads in memory, so it starts empty each time and clips already on disk upload again. See what's in it at http://127.0.0.1:9000/moto-api/.

The other `perch` commands work on the simulator's data too: add `--data-dir var/sim`, as in `.venv/bin/perch --data-dir var/sim settings`. See [Command line](/reference/commands).

## Tests

```bash
.venv/bin/python -m pytest
```

Two of the tests go from end to end. In one, a pretend bird becomes a video file, is uploaded and plays in the dashboard. In the other, the router goes down during a visit, Perch starts setup mode, a phone's captive-portal check lands on the Wi-Fi page, Perch rejoins and the waiting clip uploads.
