---
description: "The clip list and a single clip: watching, downloading and deleting clips, and what the upload badges mean."
card: /screenshots/readme-clip.webp
---

# Clips

Perch records a clip whenever something moves in the [motion area](/guide/camera#motion) for long enough. Each clip starts a few seconds before the movement and ends a few seconds after it stops. Clips are kept on the device and uploaded to DigitalOcean Spaces.

## The clip list

The **Clips** tab, and the page Perch opens on. Clips are grouped by day, newest first.

![The clip list with five numbered parts](/screenshots/clips.webp)

<div class="callouts">

1. **Pick a day**. The arrows step back and forward a day, and the date field jumps to any day. With a day picked, **All days** goes back to the full list.
2. **New clips — show them**. Appears when a bird has visited since you opened the page. Click it to see the new clip. The page doesn't jump about by itself while you're reading.
3. **The day**: Today, Yesterday, then the day's name and date.
4. **The thumbnail**: a picture from just after the bird landed, with the clip's length in the corner. Click anywhere on the card to watch it.
5. **What and when**. The title is the bird's species once species ID is added; until then it reads **Not identified yet**. Below are the time and the upload state:
   - **Uploaded**: the clip is safe in Spaces.
   - **Upload pending**: it's waiting its turn, or Perch is offline.
   - **Upload retrying**: the last try failed. Hover over it to see why. Perch keeps trying, waiting longer each time.
   - **In Spaces only**: the copy on the device has been removed to save space (after 14 days by default). The clip still plays, from Spaces.

</div>

Long lists are split into pages, with **Newer** and **Older** at the bottom.

To see the clips from one busy day, you can also click its bar on the [Activity](/guide/activity) page.

## A clip

![One clip with six numbered parts](/screenshots/clip.webp)

<div class="callouts">

1. **Where you are**: back to all clips, or to this clip's day.
2. **Newer** and **Older** step through clips one at a time without going back to the list.
3. **The video**. Play, pause, scrub, full screen and picture-in-picture use your browser's own controls.
4. **Details**: when the clip started and ended, how long it is, how much of the picture moved at the busiest moment, whether the clock was synced, and where the clip is. **Upload** says when it reached Spaces.
5. **Download** saves the video (an MP4) to your phone or computer.
6. **Delete** removes the clip from the device and from Spaces. It asks first, and it can't be undone.

</div>

On a phone, the details come below the video.

## Where clips are kept

Each clip is a folder named for when it started and ended, such as `20261220_071532-071547`, holding the video, its thumbnail and a `meta.json` file. They're in `/var/lib/perch/clips` on the Pi, and under `<device id>/clips/YYYY/MM/DD/` in Spaces. [Files and storage](/reference/storage) has the details.

How long clips stay on the device, and how much free space Perch keeps, are on the [System](/guide/system) page.
