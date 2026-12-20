---
description: Where Perch keeps clips, the database and settings on the Pi and in Spaces, how clips are named, and how the SD card is looked after.
---

# Files and storage

## On the Pi

Everything Perch records or remembers is in one folder, `/var/lib/perch`. The three services share it: it's how they work together.

```
/var/lib/perch/
    perch.db               the database: clips, settings, the login and readings
    secret.key             signs dashboard logins
    clips/                 one folder per clip
        20261219_081502-081531/
            clip.mp4       the video, H.264, starting a few seconds before the movement
            thumb.jpg      the thumbnail
            meta.json      times, time zone, movement, the camera's settings
    incoming/              the clip being recorded right now
    preview.jpg            the live view, written only while the Camera page is open
    preview-request        how the dashboard asks for the live view
    capture-status.json    what the camera service is doing, for the status light
```

A clip that was still in `incoming/` when the power went off can't be played, so the camera service deletes it when it starts again. A clip folder that's in `clips/` but missing from the database is added back from its `meta.json`.

## Clip names

Each clip's folder is named for when it started and ended: `YYYYMMDD_HHMMSS-HHMMSS`, in Perch's time zone.

- **`20261219_081502-081531`** started at 8:15:02 and ended at 8:15:31 on 19 December 2026.
- **Crossing midnight:** a clip keeps its start date, so its end time is earlier than its start: `20261219_235950-000012`.
- **Name taken:** if a name is already used, for example when the clocks go back and an hour repeats, the new clip gets `_2` on the end.

## In Spaces

Clips go under the device's name, then the date:

```
<device id>/clips/YYYY/MM/DD/<clip name>/clip.mp4
                                         thumb.jpg
                                         meta.json
```

So two Perches can share a bucket, as long as they have different [device IDs](/reference/settings#identity-and-time). Perch never deletes from Spaces on its own; **Delete** on a clip's page removes it from both places. To expire old clips in Spaces, set a lifecycle rule on the bucket.

## Space on the SD card

The uploader keeps the card from filling up:

- Uploaded clips are cleared from the card after 14 days (`retention_days`). They stay in Spaces, and the dashboard plays them from there.
- If free space falls below 15% (`min_free_fraction`), the oldest uploaded clips go first.
- Clips that haven't been uploaded are only cleared below 5% free (`emergency_free_fraction`), oldest first, and each one is logged.

The [System](/guide/system) page shows the free space.
