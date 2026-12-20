---
title: Build your own
description: What building a Perch feeder involves, what it costs, and the order to do it in, from the shopping list to the first week outdoors.
card: /screenshots/instructions-cover.webp
---

# Build your own

A Perch is a little cedar house on a feeder pole. A solar panel on each roof slope charges a battery in a dry bay behind the seed, and the camera looks out through the seed window at the perch. It's a job for one person, over about a weekend, and weighs about 25 lb (11 kg) once it's full of seed.

[![The cover of the picture instructions: a drawing of the feeder house with a solar panel on each roof slope](/screenshots/instructions-cover.webp)](/build/instructions)

::: warning Nobody has built one yet
The design, parts and steps are worked out on paper and in code, but no Perch has been built. Measurements such as the camera distance are starting points. If something doesn't fit, please [say so on GitHub](https://github.com/pat-eason/perch).
:::

## What it costs

| What | About |
| --- | --- |
| Electronics: the Pi, camera, solar panels, battery, charger and wiring | $370 |
| Hardware store: wood, acrylic, screws, sealant, paint and the pole | $330 |
| **Both** | **$700** |
| Tools, if you don't have them | $97 |

Plus a DigitalOcean Spaces bucket for the backups, which DigitalOcean charges for by the month. Perch works without one, keeping clips on the SD card only. The [shopping list](/build/shopping) has every part, with where to buy it and what to watch out for.

## The order of work

Each stage is checked before the next one starts, so a problem shows up on the table and not inside a sealed box.

1. **Buy the parts.** The electronics take longest: some come from AliExpress, which takes 1 to 3 weeks. See the [shopping list](/build/shopping).
2. **Bench test the Pi and camera**, and [install Perch](/guide/install) on it. The dashboard should show a clip when you wave at the camera.
3. **Add the Witty Pi, sensor, lights and buttons**, and check each one.
4. **Bench test the solar power**: panels, charge controller, battery and the USB-C charger, on the table.
5. **Build the house** and fit the electronics inside it. This is the woodwork, in the [picture instructions](/build/instructions).
6. **Hang it and set it up**: check the Wi-Fi at the spot, hang it, fill it, and set the focus and motion area.
7. **Watch it for a week**: heat, damp, power and whether birds make clips.

Stages 2 to 7 follow the sections of [Wiring and bench tests](/build/assembly), which sends you to the picture instructions for the woodwork in stage 5.

## What you'll need to know

- **Woodwork:** straight cuts, drilling, gluing and screwing. The store can make the straight cuts from the cut list.
- **Electronics:** crimping, a little soldering (two resistors and a button's wires), and using a multimeter to check polarity before anything touches the Pi.
- **The Pi:** flashing an SD card and logging in over SSH. Perch's installer does the rest.
