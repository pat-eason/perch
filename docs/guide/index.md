---
description: What Perch is, how its pieces fit together, the words these docs use, and where to start.
---

# What Perch is

Perch is a bird-feeder camera you build yourself. A Raspberry Pi and a camera sit inside a cedar feeder house, looking out through the seed window at the perch. Whenever a bird lands, Perch records a short clip, keeps it on the feeder's SD card and uploads a copy to cloud storage you own. A dashboard on your home Wi-Fi shows every visit.

![The Perch dashboard: today's bird visits as a grid of clips](/screenshots/readme-clips-light.webp)

*The dashboard on a laptop. It works the same on a phone.*

It's in the spirit of smart feeders such as the Birdbuddy, with some differences: there's no app or account, everything stays on your network or in your own storage bucket, and you can read and change all of the code.

::: warning A work in progress
The software is built and tested in a simulator on a computer. The Raspberry Pi parts are written but haven't run on a real Pi yet, and nobody has built the feeder. [What works today](/reference/status) has the details.
:::

## How it works

1. **A bird lands.** Ten times a second, Perch looks at a small grey copy of the camera's picture. When enough of the *motion area* you drew around the perch changes, for a few frames in a row, a visit has started.
2. **Perch records.** The camera's last three seconds are always kept in memory, so a clip starts a little before the bird arrived. It ends five seconds after the movement stops, and goes to the SD card with a thumbnail.
3. **It's backed up.** Finished clips upload to a DigitalOcean Spaces bucket. If the Wi-Fi is down, Perch keeps recording and uploads later. After 14 days clips are cleared from the SD card; they still play from Spaces.
4. **You watch.** Open **http://perch.local** on a phone or laptop on the same Wi-Fi.

On the Pi, three small programs share the work. They never talk to each other directly: each one reads and writes the same folder, `/var/lib/perch`, which holds a SQLite database and a folder for each clip. If one of them stops, the others carry on.

| Service | What it does |
| --- | --- |
| `perch-capture` | Owns the camera. Watches for movement, records clips and writes the live view while someone is watching. |
| `perch-uploader` | Uploads finished clips to Spaces, retrying when it can't, and clears old clips from the SD card. |
| `perch-web` | The dashboard. It also watches the Wi-Fi, starts setup mode when Perch is offline, and blinks the status light. |

[Files and storage](/reference/storage) shows what's in that folder.

## Words you'll see

| Word | What it means |
| --- | --- |
| **Clip** | A short video of one visit, with its thumbnail and details. Each clip counts as one visit. |
| **Motion area** | The part of the picture where movement counts, usually the perch and the seed tray. Set it on the [Camera](/guide/camera) page. |
| **Pre-roll** | The seconds of video from before the movement started, so a clip doesn't miss the landing. |
| **Spaces** | DigitalOcean's storage, which works like Amazon S3. Perch uploads clips to a bucket there. |
| **Setup mode** | When Perch can't reach Wi-Fi, it starts a hotspot of its own, so you can give it a network from your phone. See [Wi-Fi](/guide/wifi). |
| **ACT light** | The amber light on the feeder that blinks to say what Perch is doing. |
| **Device ID** | This Perch's name, used in the dashboard and in Spaces. It's the Pi's hostname unless you change it. |
| **The simulator** | `perch sim`: the whole system on your computer, with a drawn camera and pretend birds. |

## Where to start

- **No hardware yet?** [Try it on your computer](/guide/try-it). It takes a few minutes, and the dashboard is the real one.
- **Building a feeder?** Start with the [overview](/build/), then the [shopping list](/build/shopping) and the [picture instructions](/build/instructions).
- **Have a Pi ready?** [Install Perch on it](/guide/install).
- **Using the dashboard?** Take the [tour](/guide/tour). Each page has its own section under *Using the dashboard*.

::: tip Reading the pictures
The green-and-blue numbers on a picture match the numbered list under it. The rest of the page is dimmed so you can see where to look. Click any picture to see it bigger.
:::
