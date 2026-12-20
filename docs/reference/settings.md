---
description: Every Perch setting, its default, what it does, and which ones need a service restarted.
---

# Settings

Every setting has a default built into Perch. Changing one stores your value in Perch's database, where it wins over the default. The [System](/guide/system) page lists them all, and `perch settings` prints them.

Change focus and the motion area on the [Camera](/guide/camera) page, and the time zone when you join Wi-Fi. Change the rest with [`perch set`](/reference/commands#values-for-perch-set).

Changes apply within a few seconds, with no restart. The camera waits for the clip it's recording to finish first, so a clip isn't refocused halfway. The settings marked **Restart** are the exception: they're read only when a service starts, so restart the service named, such as `sudo systemctl restart perch-capture`. `perch set` says so when you change one.

## Identity and time

| Setting | Default | What it does |
| --- | --- | --- |
| `device_id` | the Pi's hostname | This Perch's name, in the dashboard and in Spaces. |
| `timezone` | the Pi's own | A name such as `America/Chicago`. Clip names, times and charts use it. |

## Camera

| Setting | Default | What it does |
| --- | --- | --- |
| `video_width`, `video_height` | `1920`, `1080` | The clips' size, in pixels. **Restart perch-capture.** |
| `framerate` | `30` | Frames a second. **Restart perch-capture.** |
| `bitrate` | `5000000` | Bits a second of video: higher is sharper and bigger. **Restart perch-capture.** |
| `lens_position` | `null` (autofocus) | Fixed focus, as 1 ÷ the distance in metres: `8.5` is about 12 cm. |

## Motion detection

| Setting | Default | What it does |
| --- | --- | --- |
| `motion_region` | `null` (the whole picture) | The motion area: `[x, y, width, height]` as fractions of the picture, from the top left. |
| `motion_area_threshold` | `0.01` | How much of the motion area must change to count, as a fraction: `0.01` is 1%. *Movement needed* on the Camera page. |
| `motion_trigger_frames` | `3` | Frames in a row with movement before a clip starts. *Frames in a row* on the Camera page. |
| `motion_pixel_threshold` | `25` | How much a pixel must change, from 0 to 255, to count as moving. |
| `motion_max_area` | `0.6` | More than this much changing at once is the light changing, not a bird. |
| `motion_width`, `motion_height` | `320`, `180` | The size of the small grey picture Perch checks for movement. **Restart perch-capture.** |
| `motion_fps` | `10` | How many times a second it checks. **Restart perch-capture.** |

## Clips

| Setting | Default | What it does |
| --- | --- | --- |
| `pre_roll_s` | `3` | Seconds of video kept from before the movement started. **Restart perch-capture.** |
| `post_roll_s` | `5` | Seconds a clip carries on after the movement stops. |
| `min_motion_s` | `0.5` | Clips with less movement than this are thrown away. |
| `max_clip_s` | `60` | The longest clip. If the bird is still there, the next clip starts at once. |

## Storage on the device

| Setting | Default | What it does |
| --- | --- | --- |
| `retention_days` | `14` | Uploaded clips are cleared from the SD card after this many days. They stay in Spaces. |
| `min_free_fraction` | `0.15` | Below this much free space, the oldest uploaded clips are cleared early. |
| `emergency_free_fraction` | `0.05` | Below this, even clips that haven't been uploaded are cleared, oldest first. |

See [Space on the SD card](/guide/system#space-on-the-sd-card).

## Spaces

| Setting | Default | What it does |
| --- | --- | --- |
| `spaces_endpoint` | none | Such as `https://nyc3.digitaloceanspaces.com`. |
| `spaces_region` | none | Such as `nyc3`. |
| `spaces_bucket` | none | The bucket's name. Use a private bucket. |
| `spaces_key` | none | An access key, best limited to that bucket. |
| `spaces_secret` | none | The key's secret. Never shown. |

Uploads start once the endpoint, bucket, key and secret are all set. See [Install on the Pi](/guide/install#4-connect-spaces).

## Wi-Fi setup and hardware

| Setting | Default | What it does |
| --- | --- | --- |
| `setup_after_s` | `90` | Seconds without Wi-Fi before setup mode starts. |
| `setup_timeout_s` | `900` | An unused setup hotspot closes after this many seconds, and Perch tries its saved networks again. |
| `hotspot_password` | `perchsetup` | The setup hotspot's password: 8 to 63 plain characters. Never shown. |
| `setup_button_gpio` | `27` | The GPIO pin of the setup button (physical pin 13), held for 5 seconds. `null` if there's no button. **Restart perch-web.** |
| `status_led_gpio` | `22` | The GPIO pin of the amber ACT light (physical pin 15). `null` if there's no light. **Restart perch-web.** |
