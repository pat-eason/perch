# Perch user guide

How to use the Perch dashboard: watching clips, reading the activity charts, setting up the camera, getting Perch onto Wi-Fi and checking on the device. To build the feeder, see the [picture instructions](../assembly/perch-assembly.pdf) and [ASSEMBLY.md](../../ASSEMBLY.md). To install the software, see the [README](../../README.md#on-the-raspberry-pi-milestone-0-not-yet-tried).

- [Logging in](#logging-in)
- [A tour of the dashboard](#a-tour-of-the-dashboard)
- [Clips](clips.md): the list, and one clip
- [Activity](activity.md): visits per day and time of day
- [Camera](camera.md): live view, focus and the motion area
- [Wi-Fi](wifi.md): joining a network, and setup mode from a phone
- [System](system.md): storage, uploads, the device and its settings
- [Account and appearance](account.md): your password, light and dark

## Opening the dashboard

On a phone or computer on the same Wi-Fi as Perch, open **http://perch.local**. (If you gave the Pi a different hostname, use that name with `.local`.) The dashboard works the same on a phone and on a computer.

If Perch isn't on your Wi-Fi yet, it starts its own hotspot. See [Setup mode from a phone](wifi.md#setup-mode-from-a-phone).

To try the dashboard without a Pi, run `perch sim` and open http://127.0.0.1:8080. The [README](../../README.md#run-it-on-your-computer) explains how.

## Logging in

![The login page with three numbered parts](screenshots/login.webp)

1. **Username**. A new Perch has one login: `perchAdmin`, password `perchPassword`. Change the password on the [Account](account.md) page before putting Perch outdoors.
2. **Show password**. Shows what you typed, so you can check it on a phone keyboard.
3. **Log in**. You stay logged in on this browser until you log out.

Forgot the password? On the Pi, `sudo -u perch /opt/perch/.venv/bin/perch reset-password` goes back to the default login.

## A tour of the dashboard

![The Clips page on a computer, with five numbered areas](screenshots/tour.webp)

1. **Perch**. Takes you back to the clips from any page.
2. **Tabs**: [Clips](clips.md), [Activity](activity.md), [Camera](camera.md), [Wi-Fi](wifi.md) and [System](system.md). The page you're on is highlighted.
3. **Your menu**, under your initial. See [The menu](#the-menu).
4. **Notices**. Things that need you show up here, on every page. This one stays until you change the default password. Another appears while Perch is in [Wi-Fi setup mode](wifi.md#setup-mode-from-a-phone).
5. **The page**. Here, every clip, newest first. See [Clips](clips.md).

### On a phone

<img src="screenshots/tour-phone.webp" width="320" alt="The Clips page on a phone, with the tabs along the bottom">

1. **Tabs** move to the bottom of the screen, where your thumb is.
2. **Your menu** stays at the top right.

### The menu

<img src="screenshots/menu.webp" width="420" alt="The open menu, with four numbered parts">

1. **Who's logged in**, and the name of this Perch (its `device_id`).
2. **Theme**: **Light**, **Dark**, or **System** to follow your phone or computer. See [Light and dark](account.md#light-and-dark).
3. **Account and password**. See [Account](account.md).
4. **Log out** of this browser.

Click outside the menu or press <kbd>Esc</kbd> to close it.

## The screenshots

The pictures in this guide are made by [capture.py](capture.py) from the simulator, never edited by hand. It starts `perch sim` with a data folder of its own, sends birds, opens each page in a headless Chrome and draws the numbered callouts. Readings only a Pi has (uptime, memory, temperature, power, the SD card) are filled in with typical values from a Pi Zero 2 W, and the simulator's own buttons are hidden. After changing the dashboard, run it and commit the new pictures with the change:

```bash
.venv/bin/python docs/guide/capture.py
```

It takes about five minutes, most of it waiting for birds. `capture.py clip camera` makes only the shots whose names start with those words. `capture.py --check` makes sure every picture is used by a page and every picture a page uses exists.
