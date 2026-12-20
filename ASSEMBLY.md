# Perch: assembly guide

How to put the Perch hardware together, from a bench test on the table to the feeder hanging from its pole. The parts are in the [shopping list](https://claude.ai/artifact/MHpW1HoeaqxWJ9UVVuGfiE) (a copy is in [SHOPPING.md](SHOPPING.md)) and in [SCOPE.md](SCOPE.md#parts); the reasons behind the layout are in [SCOPE.md](SCOPE.md#physical-layout).

This guide covers the electronics: bench tests, wiring and settings. Cutting the wood and acrylic, building the house and fitting the electronics inside it are in the **[picture instructions](docs/assembly/perch-assembly.pdf)** (PDF; source: [docs/assembly/index.html](docs/assembly/index.html)).

**Status:** Nobody has built this yet. The pin numbers, settings and connection order come from the code and from the [Witty Pi 4 manual](https://www.uugear.com/doc/WittyPi4_UserManual.pdf) and the [Victron 75/10 manual](https://www.victronenergy.com/media/pg/Manual_SmartSolar_MPPT_75-10_up_to_100-20/en/installation.html). Measurements such as the camera distance are starting points. Fix this guide as you go.

Work in this order. Each stage is checked before the next one starts, so a problem shows up on the table and not inside a sealed box.

1. [Bench test the Pi and camera](#1-bench-test-the-pi-and-camera)
2. [Add the Witty Pi, sensor, lights and buttons](#2-add-the-witty-pi-sensor-lights-and-buttons)
3. [Bench test the solar power](#3-bench-test-the-solar-power)
4. [Build the feeder and fit the electronics](#4-build-the-feeder-and-fit-the-electronics)
5. [Hang it and set it up](#5-hang-it-and-set-it-up)
6. [First week](#6-first-week)

## Before you start

**Tools:** The picture instructions list the woodworking tools. For this guide you need:
- Multimeter. You need it to check polarity before anything touches the Pi.
- Wire stripper and crimper. A crimper comes with most crimp connector kits.
- Soldering iron, for the lights' resistors and the BATT button's wires.
- Small screwdrivers.
- A computer with an SD card reader, for flashing the card.

**Safety:**
- A LiFePO4 battery can deliver a lot of current into a short circuit. Keep the fuse in the positive lead from the first connection, and never let the battery's terminals or bare wire ends touch.
- Connect the Victron in the order in [stage 3](#3-bench-test-the-solar-power). Victron says the wrong order can damage it.
- Once the Witty Pi is fitted, never plug power into the Pi's own micro-USB port. The Witty Pi powers the Pi through the GPIO header.

## 1. Bench test the Pi and camera

This is milestone 0 in [SCOPE.md](SCOPE.md#milestones). If the Zero 2 WH hasn't arrived yet, do it on the Pi 3B, then repeat it on the Zero.

1. **Flash the card.** Use Raspberry Pi Imager with **Raspberry Pi OS Lite (64-bit)**. In its settings:
   - Set the hostname to `perch`.
   - Turn on SSH and set your user and password.
   - Enter your home Wi-Fi network, and set your time zone.
2. **Fit the heatsink** to the Zero 2 W's processor (the large square chip). Clean the chip first, then press the heatsink on firmly.
3. **Connect the camera cable** while the Pi is unplugged.
   - The camera's own cable fits only full-size Pis. Use the 22-to-15-pin cable from the list. For the bench, use the longest one in the set.
   - The narrow 22-pin end goes in the Zero. The wide 15-pin end goes in the camera.
   - **Plugging in each end:** Pull the connector's latch out gently. Slide the cable in straight, with the metal contacts facing the circuit board, and push the latch back in.
   - Ribbon connectors are fragile. Don't force the latch.
4. **Power up.** Use the Pi 3B's micro-USB power supply, which fits the Zero 2 W. SSH in with `ssh <you>@perch.local`.
5. **Check the camera:**

   ```bash
   rpicam-hello --list-cameras        # should list an imx708
   rpicam-vid -t 10000 -o test.h264   # a 10 s test clip
   ```

   If no camera is listed, the cable is usually reversed at one end or not pushed all the way in. Unplug the Pi before you reseat it.
6. **Copy the clip to your computer and play it:**

   ```bash
   scp <you>@perch.local:test.h264 .
   ```

   You can play it with VLC.
7. **Install Perch.** From the Perch folder on your computer, run `./deploy/push.sh <you>@perch.local` (see [On the Raspberry Pi](README.md#on-the-raspberry-pi-milestone-0-not-yet-tried) in the README). Then open `http://perch.local/` and log in.
8. **Check the dashboard.** Wave a hand in front of the camera. A clip should appear on the dashboard.

## 2. Add the Witty Pi, sensor, lights and buttons

**Shut the Pi down and unplug it first:**

```bash
sudo shutdown -h now
```

### Fit the Witty Pi

1. **Fit the coin cell.** Put a CR2032 in the Witty Pi's holder, + side up. Boards made since February 2023 don't come with one. The coin cell keeps the clock running when power is disconnected.
2. **Fit the standoffs.** Screw the four copper standoffs from the Witty Pi's box onto the Zero's corner holes.
3. **Stack the Witty Pi** onto the Zero's header and screw it down.
   - The Witty Pi's stacking header passes every pin through to its top, so the sensor, light and button wires plug in on top.
4. **Power it.** Plug 5 V into the **Witty Pi's** USB-C port, not the Pi's micro-USB, then tap the Witty Pi's button to start the Pi.
5. **Install the Witty Pi software.** From your computer, run the Perch installer again with the Witty Pi option, then reboot the Pi:

   ```bash
   ./deploy/push.sh <you>@perch.local --with-wittypi
   ```

   That runs UUGear's own installer (`https://www.uugear.com/repo/WittyPi4/install.sh`) once.

6. **Check the serial port.** The Witty Pi watches the serial port's TX pin to tell when the Pi has shut down. The Perch installer turns the port's hardware on and its login shell off. If the Pi still switches itself off a minute or so after booting, check **Interface Options → Serial Port** in `sudo raspi-config`: **No** to the login shell, **Yes** to the hardware. Leave Bluetooth on: Perch reads the Victron over Bluetooth.
7. **Set the Witty Pi** from its menu (`cd ~/wittypi && ./wittyPi.sh`):

   | Menu item | Set to | Why |
   |---|---|---|
   | Write system time to RTC | (run once) | Once the Pi's clock is right from the network |
   | View/change other settings → Default state when powered | **1 (ON)** | The Pi starts by itself when power comes back, with nobody there to tap the button |
   | Set low voltage threshold | **12.0 V** | Clean shutdown with about 10% of the battery left |
   | Set recovery voltage threshold | **13.0 V** | Starts again once the panel is charging the battery |
   | Set over temperature action | **Shutdown at 65 °C** | Protects the Pi in a hot box |

   These are starting values. Milestone 6 tunes them, and Perch's power manager will set the daily on/off schedule itself.

### Wire the sensor, lights and buttons

On the bench, build the service box (the clear-lidded IP65 box) now, so it only has to be done once. Step 13 of the picture instructions shows the holes and the layout:
- **Holes:** Drill its bottom for the USB-C socket and the BATT, POWER and SETUP buttons (12 mm, or the buttons' size), and its base for two cable glands.
- **Resistors:** Solder a 330 Ω resistor to the longer (+) leg of each LED.
- **Lights:** Hot-glue the PWR and ACT lights inside, facing the clear lid.
- **Cable:** Run the 2 ft five-conductor cable from the service box to the Pi. Join the LEDs' short (−) legs and one leg of the POWER and SETUP buttons to its ground wire.
- **Charger board:** Fix the USB-C charger board inside on foam tape, its level lights facing the lid. Plug the socket's lead into its USB-C port, and solder the BATT button's two wires across the board's own button. It's wired to the battery in [stage 3](#3-bench-test-the-solar-power).

Use female-to-female jumper wires at the Pi end. The pin numbers are the physical pins of the 40-pin header, counted from pin 1 at the end nearest the SD card. Odd pins are on the inside row, nearest the middle of the board; even pins are on the outer row, along the edge.

| From | To pin | Pin's job |
|---|---|---|
| BME280 VIN (or VCC) | 1 | 3.3 V |
| BME280 GND | 9 | Ground |
| BME280 SCL | 5 | GPIO 3, I2C clock |
| BME280 SDA | 3 | GPIO 2, I2C data |
| SETUP button | 13 | GPIO 27 (`setup_button_gpio`) |
| POWER button | 7 | GPIO 4, the Witty Pi's switch line |
| ACT light (amber), through its 330 Ω resistor | 15 | GPIO 22 (`status_led_gpio`) |
| PWR light (green), through its 330 Ω resistor | 17 | 3.3 V |
| Service box ground | 20 | Ground |

- **Pins the Witty Pi uses:** 3 and 5 (I2C, which the BME280 shares), 7 (GPIO 4, its switch line), 11 (GPIO 17), and 8 (TX, which it watches). Apart from the POWER button on pin 7, which the Witty Pi manual allows, don't connect anything else to them.
- **Buttons:** Each only needs to connect its pin to ground. The SETUP button uses the Pi's internal pull-up, and the Witty Pi handles the POWER button, so no resistors are needed.
- **POWER button:** A tap turns the Pi on, or shuts it down cleanly, just like the Witty Pi's own button.
- **BME280:** Power it from 3.3 V even if the board says it accepts 5 V.

**Check it:**
1. Run `sudo apt install -y i2c-tools`, then `i2cdetect -y 1`. The table should show `08` (the Witty Pi) and `76` or `77` (the BME280).
   - If neither shows, turn on I2C in `sudo raspi-config` under Interface Options, and reboot.
2. The green PWR light should be on. Once Perch is running, the amber ACT light should give one short blink every 2 seconds, and stay on while a clip records.
3. Hold the SETUP button for 5 seconds. The ACT light should blink fast, the dashboard's Wi-Fi page should show setup mode starting, and a `Perch-Setup-XXXX` network should appear on your phone.
4. Use **Leave setup mode** on the Wi-Fi page to go back to your home network.
5. Tap the POWER button. The Pi should shut down cleanly and both lights go out. Tap it again to start the Pi.

Perch doesn't read the BME280 yet. It's wired now so the box only has to be closed once.

## 3. Bench test the solar power

Do this indoors on the table, with the panels by a sunny window or just outside. It's the same wiring that goes in the feeder's bay later.

```
panels' + leads ─lever connector─► Victron PV +
panels' − leads ─lever connector─► Victron PV −
battery + ──15 A fuse──► Victron BAT +          Victron LOAD +/− ──18 AWG cable──► Witty Pi input (VIN)
battery − ─────────────► Victron BAT −
battery + ──5 A fuse───► USB-C charger B+  ◄── USB-C port
battery − ─────────────► USB-C charger B−
```

**Charge the battery first, over USB-C.**
1. Crimp connectors that fit the battery's terminals onto a 5 A fuse holder's lead and a short black wire. Leave the fuse out.
2. Connect them to the charger board's battery terminals with the 18/2 cable: + through the fuse holder to B+, − to B−. Check the polarity with the multimeter before the fuse goes in.
3. Put the 5 A fuse in, then plug a USB-C laptop charger into the port. It must supply 20 V; 45 W or more charges an empty battery in about 5 hours. The board's lights climb as it charges and all stay on when it's full.
4. **Check the full voltage.** When the lights show full, measure across the battery's terminals: it should be no more than **14.6 V**. If it's higher, the board isn't set for 4S LiFePO4: unplug it and don't use it.
5. Unplug the charger. Press BATT: the lights should show the level for a few seconds, then go out.
6. **Measure its standby draw.** Pull the 5 A fuse and put the multimeter, on its mA range, across the fuse holder's contacts. Under about 1 mA is fine. Much more would drain the battery over a cloudy week; if so, fit a small switch in that lead and switch it on only to charge.

Then wire the Victron:

1. **Prepare the wires.**
   - **Battery leads:** Crimp connectors that fit the battery's terminals onto the fuse holder's leads and a short piece of 14 AWG black wire. Most 12 Ah batteries have 6.3 mm (F2) spade tabs; check yours.
   - **Fuse:** Leave the fuse out of its holder for now.
   - **Panel leads:** Cut the MC4 plugs off both panels' leads and strip about 12 mm. They have to come off anyway: the leads go through cable glands in the roof, and the plugs won't fit. Join the two + leads and a short red wire in one lever connector, and the two − leads and a black wire in another. Wired like this, in parallel, a shaded panel doesn't drag the other one down.
2. **Connect the battery first.**
   - Wire the battery to the Victron's BAT terminals: + through the fuse holder, − with the black wire.
   - Then put the 15 A fuse in. Victron asks for 15–20 A on the 75/10.
   - Wait 10 seconds while the Victron detects a 12 V system.
3. **Set up the Victron** in the VictronConnect app (phone, over Bluetooth):
   - **Check** that it reads the battery at about 12.8–13.4 V.
   - **Battery preset:** pick the lithium (LiFePO4) preset. Victron's lithium defaults are 14.2 V absorption and 13.2 V float.
   - **Load output:** pick **User defined algorithm 1**: off below **11.5 V**, on above **12.8 V**. This is the backup cut-off. The Witty Pi's 12.0 V shutdown should always happen first.
   - **Change the Bluetooth PIN** from its default.
   - **Low temperature cut-off:** don't rely on the Victron's. It only works with a Victron Battery Sense or a battery monitor that measures temperature. The battery's own built-in protection is what stops charging below freezing.
4. **Connect the load next.**
   - Connect the 18 AWG cable to the Victron's LOAD terminals.
   - At the far end, join it to the Witty Pi's XH2.54 input cable with lever connectors.
   - **Before you plug that cable into the Witty Pi,** measure it with the multimeter: + should read about 13 V against −. The cable's red wire is normally +.
   - Then plug it into the Witty Pi's white XH2.54 input. Disconnect the USB-C supply from stage 2 first.
5. **Connect the panels last.** Cover the panels or turn them face down, wire the lever connectors' red and black wires to the Victron's PV terminals, then uncover them. In VictronConnect, the solar watts should rise.
6. **Run it for a day or two.**
   - The Pi should start by itself, and the Witty Pi's menu should show an input of about 13 V.
   - Perch's power manager (milestone 6) isn't built yet. Until it is, the Pi stays on unless the battery runs low.

**To disconnect, go in reverse:** unplug the panel first, then the load, then pull the fuse. To reconnect, start with the battery again.

Victron's mounting rules apply in the bay later:
- Mount the controller upright, with its terminals at the bottom.
- Put it beside the battery, never directly above it, and within 3 m of it.
- Victron asks for about 10 cm clear above and below. The bay is too small for that below, but at these panels' 3 A or less it barely warms up.

## 4. Build the feeder and fit the electronics

Follow the **[picture instructions](docs/assembly/perch-assembly.pdf)**, steps 1–16. They cover:
- **Cutting:** the wood, with a cut diagram for each board, the 45° peaks, the plywood roof and the acrylic window (score and snap).
- **Drilling:** every hole, with its position.
- **The house:** floor and walls, the partition, the tray, the gables, the roof, the hanging rod and ridge cap, then paint.
- **The camera:** on its acrylic strip in the PVC tube through the seed hopper, then the window.
- **The bay:** the Pi box on the back of the partition, the Victron on the side wall, and the battery strapped to the floor.
- **The service box:** on the back gable, with its cables into the bay.
- **The roof:** a panel on each slope on Z-brackets, with their leads through the roof.
- **Wiring:** in the stage 3 order, battery first, then the back door.

Notes that go with them:
- **Camera fixings:** The camera's holes are 2.2 mm, too small for the M2.5 kit. Use M2 nylon screws.
- **Pi box:** It holds the Pi, Witty Pi and BME280, not the camera. The Witty Pi's white LED can't be seen from the window, so it needs no tape.
- **Before closing the Pi box and the back door:** power up and check the picture through the window, and the lights and buttons.

## 5. Hang it and set it up

1. **Check the Wi-Fi first.**
   - Take the feeder out to the spot and run it for a while.
   - The dashboard's System page shows the Wi-Fi signal. Around −70 dBm or better is fine.
   - If it's much weaker, plan on the USB Wi-Fi adapter from the optional list.
2. **Pick the spot.**
   - **Cover:** about 10 ft (3 m) from shrubs.
   - **Sun:** where both roof slopes get sun for most of the day.
3. **Pole and baffle.**
   1. Set the pole firmly, following its instructions. Use one rated for 35 lb or more, with an arm that reaches at least 16 in: the feeder weighs about 25 lb with seed, and its roof needs room to turn without touching the pole.
   2. Fit the baffle on the pole, below the arm.
   3. Hang the feeder by a short chain from its eye nut, with the window at about eye level. It hangs close to level, tipping a little forward when the hopper is full. If you can, face the window north so the sun never shines into the camera.
   4. Swing the fill cover aside and pour seed in through the hole.
4. **Set the focus.** Open `http://perch.local` on your phone and go to the **Camera** page.
   1. Untick **Autofocus**. A fixed focus on the perch stays sharper than autofocus.
   2. Drag the **Focus** slider until the perch is sharp in the live view. The page shows the distance as you go; the design puts the perch about 12 cm (4½ in) from the lens.
   3. Check a clip. If the bird is soft, nudge the slider a little either way.
5. **Limit motion detection to the tray.** The feeder sways, so the background moves even when nothing lands. On the same page, drag across the live view to draw a box around the tray and perch, then press **Save motion settings**.

   Changes on the Camera page apply within a few seconds, with no restart. Without the dashboard, the same settings are commands. The lens position is 1 ÷ the distance in metres (12 cm → about `8.5`), and the region is `[x, y, width, height]` as fractions of the picture:

   ```bash
   sudo -u perch /opt/perch/.venv/bin/perch set lens_position 8.5
   sudo -u perch /opt/perch/.venv/bin/perch set motion_region '[0.1, 0.3, 0.8, 0.7]'
   ```

## 6. First week

This is milestone 7's check: a week outdoors with no water inside, no overheating slowdowns and no crashes. Look at these every day or two:

- **Dashboard System page:**
  - CPU temperature on the hottest afternoons.
  - Any undervoltage or throttling warnings.
  - Free disk space.
  - The upload queue.
- **VictronConnect:**
  - The battery should be full by mid-afternoon on sunny days.
  - "Yield today" should comfortably beat what Perch uses: about 30–45 Wh a day, per [SCOPE.md](SCOPE.md#power).
- **The ACT light:** one short blink every 2 s means all is well. See [Status light](SCOPE.md#status-light) for the rest.
- **The window in front of the lens:**
  - Fogging inside it means damp air in the camera tube: check the foam ring against the window and the tube's seal to the partition.
  - Clumped or damp seed in the hopper means water is getting in at the window or the fill cover.
- **The Pi box:** Replace the silica gel each season, or sooner if the dashboard's humidity reading climbs.
- **The battery:** Press BATT now and then. If the level stays low after sunny days, charge it over USB-C and check the panels' leads.
- **The bay:** Open the back door after the first heavy rain. Look for damp wood or water under the battery.
- **Clips:** Check that birds trigger clips and that wind doesn't.
  - **Too many empty clips:** on the Camera page, raise **Movement needed to start a clip** or draw a tighter motion area.
  - **Birds missed:** lower **Movement needed to start a clip**.
