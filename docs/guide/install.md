---
description: Put Perch on a Raspberry Pi with one command, log in, change the password, connect Spaces and set up the camera.
---

# Install on the Pi

::: warning Not tried on a real Pi yet
These steps come from the installer and the code, which are tested against stand-ins for the Pi's camera, Wi-Fi and lights. Nobody has run them on a Pi yet. If something here is wrong, please [fix it on GitHub](https://github.com/pat-eason/perch).
:::

You need a Raspberry Pi with its camera connected (a Pi Zero 2 W in the feeder, or any 64-bit Pi on the bench), a computer on the same Wi-Fi, and a copy of Perch on that computer:

```bash
git clone https://github.com/pat-eason/perch.git
```

## 1. Flash the SD card

Use [Raspberry Pi Imager](https://www.raspberrypi.com/software/) with **Raspberry Pi OS Lite (64-bit)**. In its settings:

- Set the hostname to `perch`. The dashboard will be at **http://perch.local**.
- Turn on SSH, and set your user name and password.
- Enter your home Wi-Fi network, and set your time zone.

Put the card in the Pi and power it up. After a minute or two you can log in from your computer with `ssh <you>@perch.local`.

Check the camera first. `rpicam-hello --list-cameras` should list an `imx708`. If it doesn't, the ribbon cable is usually reversed at one end or not pushed all the way in. [Bench test the Pi and camera](/build/assembly#1-bench-test-the-pi-and-camera) has the details.

## 2. Install Perch

From the Perch folder on your computer:

```bash
./deploy/push.sh <you>@perch.local
```

That copies Perch to the Pi over SSH and runs its installer there. The installer:

- installs the system packages Perch needs (the camera library, GPIO and I2C tools) and turns on I2C and the serial port,
- creates a `perch` user and the data folder, `/var/lib/perch`,
- copies Perch to `/opt/perch` and installs it there,
- installs the three services, `perch-capture`, `perch-uploader` and `perch-web`, and the permission that lets Perch manage Wi-Fi,
- starts the services and checks that the dashboard answers.

It ends with the dashboard's address. Add `--with-wittypi` to also run UUGear's installer for the Witty Pi 4, the board that powers the Pi in the feeder.

**To update** after a change, run the same command again: the installer can be run any number of times. On the Pi itself, `sudo ./deploy/install.sh` from a copy of Perch does the same.

## 3. Log in and change the password

Open **http://perch.local** and log in with `perchAdmin` and the password `perchPassword`. Every page reminds you to change it until you do: open the [Account](/guide/account) page and pick a new one. See [Logging in and a tour](/guide/tour).

## 4. Connect Spaces

Perch keeps working without cloud storage, but clips then only live on the SD card. To back them up, make a private bucket in [DigitalOcean Spaces](https://www.digitalocean.com/products/spaces) and an access key limited to that bucket, then on the Pi:

```bash
sudo -u perch /opt/perch/.venv/bin/perch set spaces_endpoint https://nyc3.digitaloceanspaces.com
sudo -u perch /opt/perch/.venv/bin/perch set spaces_region nyc3
sudo -u perch /opt/perch/.venv/bin/perch set spaces_bucket your-bucket
sudo -u perch /opt/perch/.venv/bin/perch set spaces_key YOUR_ACCESS_KEY
sudo -u perch /opt/perch/.venv/bin/perch set spaces_secret YOUR_SECRET
```

Use your bucket's own region in place of `nyc3`. The uploader picks the change up within a few seconds; clips already recorded upload then. The [System](/guide/system) page shows the bucket and the upload queue.

## 5. Set up the camera

On the [Camera](/guide/camera) page, turn **Autofocus** off, drag the focus slider until the perch is sharp, and draw a motion area around the perch and the seed tray. Then wave a hand in front of the camera: a clip should appear on the [Clips](/guide/clips) page.

## Later: moving Perch to a new network

If Perch can't reach any Wi-Fi it knows for 90 seconds, it starts its own hotspot so you can give it a network from your phone. See [Setup mode from a phone](/guide/wifi#setup-mode-from-a-phone).

## Where things are on the Pi

| What | Where |
| --- | --- |
| Perch itself | `/opt/perch` |
| Clips, the database and settings | `/var/lib/perch` |
| The `perch` command | `sudo -u perch /opt/perch/.venv/bin/perch` |
| Service logs | `journalctl -u perch-capture`, `-u perch-uploader`, `-u perch-web` |

See [Command line](/reference/commands) and [Troubleshooting](/reference/troubleshooting).
