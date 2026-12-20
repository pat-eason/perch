---
description: "The System page: storage, uploads, the Pi's health and every setting, and how Perch looks after the SD card."
---

# System

How Perch itself is doing: storage, uploads, the Pi, and every setting.

![The System page with three numbered parts](/screenshots/system.webp)

<div class="callouts">

1. **At a glance**: clips on Perch, clips waiting to upload, free space on the SD card, and the Pi's temperature. Waiting clips normally go within seconds; a pile-up means Perch is offline or can't reach Spaces.
2. **Storage and uploads**:
   - **Clips on device** and **In Spaces only**: how many clips are kept on the SD card, and how many have been cleared from it after uploading.
   - **Disk**: free space on the SD card.
   - **Uploaded** and **Waiting**. **Retrying** means uploads failed and Perch is trying again, waiting longer each time; the last error is shown below it.
   - **Spaces**: the bucket and address Perch uploads to, or **Not set up**.
   - **Species ID queue**: clips waiting to be identified, once species ID is added.
   - **Newest clip**, **Oldest clip** and the **Data folder** where everything is kept.
3. **Device**:
   - **Uptime**: how long since the Pi last started.
   - **Load** and **Memory**: how hard the Pi is working.
   - **Power**: **OK**, or what the Pi reported since it started: **Undervoltage**, a capped or throttled CPU, or the soft temperature limit. Undervoltage usually means a weak battery or a thin cable; the temperature limit, a feeder in full sun.
   - **Wi-Fi**: the network and its signal. Around -50 dBm is strong; below -75 dBm is weak.
   - **Clock**: whether the Pi's clock has been set from the internet. Clip times depend on it.
   - **Time zone**: set when you join Wi-Fi from the [Wi-Fi](/guide/wifi#joining-a-network) page.

</div>

## Settings

Below these is every setting, in groups: identity and time, camera, motion detection, clips, storage, Spaces, and Wi-Fi setup and hardware. Secrets such as the Spaces secret key are hidden.

Focus and motion are easier on the [Camera](/guide/camera) page. Everything else is changed on the Pi:

```bash
sudo -u perch /opt/perch/.venv/bin/perch set post_roll_s 4
sudo -u perch /opt/perch/.venv/bin/perch settings     # list them all
```

Changes apply within a few seconds, between clips, with no restart. A few are read only when a service starts, and `perch set` says so when you change one: the video size, frame rate, bitrate, pre-roll, and the motion check's size and speed need `sudo systemctl restart perch-capture`; the setup button and ACT light pins need `sudo systemctl restart perch-web`. [Settings](/reference/settings) marks each one.

## Space on the SD card

Perch looks after the SD card by itself:
- Uploaded clips are cleared from the device after 14 days (`retention_days`). They stay in Spaces, and the dashboard still plays them from there.
- If free space falls below 15% (`min_free_fraction`), the oldest uploaded clips are cleared first.
- Clips that haven't been uploaded are only cleared if free space falls below 5% (`emergency_free_fraction`), oldest first, and each one is logged.
