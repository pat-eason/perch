# Perch: shopping list

A copy of the [shopping list sheet](https://claude.ai/artifact/MHpW1HoeaqxWJ9UVVuGfiE), taken on 2026-12-20. The sheet has tick boxes for what you've bought and keeps the totals up to date. If the two differ, the sheet is the newer one.

Prices are rough estimates in USD. AliExpress takes 1–3 weeks and may add import charges at checkout. Check each listing.

| | Estimate |
|---|---|
| Electronics, not counting optional parts | $370 |
| Hardware store, not counting tools | $330 |
| **Both lists** | **$700** |
| Optional parts | $10 |
| Tools, if you don't have them | $97 |

Each total is Qty × "~$ each", added up.

Letters and numbers in the notes (A, 101 and so on) are the part labels in the [picture instructions](docs/assembly/perch-assembly.pdf) ([source](docs/assembly/index.html)).

## Electronics: $370

### Pi and camera: $76

| Item | Where | Qty | ~$ each | Notes |
|---|---|---|---|---|
| [Raspberry Pi Zero 2 WH](https://www.adafruit.com/search?q=raspberry+pi+zero+2+wh) | Adafruit | 1 | 18 | WH means the header is already soldered. Adafruit sells it at the $15–18 list price and the Witty Pi comes from there too, so it's one order. Amazon sellers charge about $25; AliExpress listings cost more and some are fakes. |
| [Camera Module 3 Wide](https://www.amazon.com/s?k=raspberry+pi+camera+module+3+wide) | Amazon | 1 | 35 | The Wide (102° view), not the standard and not NoIR. It sits about 12 cm from the perch, in the middle of the seed window, and focuses from 5 cm. The cable in its box fits full-size Pis, not the Zero. |
| [Pi Zero camera cable, 22 to 15 pin, 300 mm](https://www.aliexpress.us/w/wholesale-raspberry-pi-zero-camera-cable-300mm.html) | AliExpress | 1 | 3 | From the camera tube to the Pi box. It must be a CSI camera cable, not DSI. |
| [High-endurance microSD, 64 GB](https://www.amazon.com/s?k=sandisk+high+endurance+64gb+microsd) | Amazon | 1 | 15 | SanDisk High Endurance or Samsung PRO Endurance, made for constant video writes. Not from AliExpress: fake cards are common there. |
| [Heatsink for Pi Zero 2 W](https://www.aliexpress.us/w/wholesale-raspberry-pi-zero-2w-heatsink.html) | AliExpress | 1 | 2 | A small stick-on aluminium one for the processor. |
| [M2.5 nylon standoff kit, with M2 screws and nuts](https://www.aliexpress.us/w/wholesale-m2.5-nylon-standoff-kit.html) | AliExpress | 1 | 3 | Mounts the Pi stack in the Pi box. Four M2 nylon screws hold the camera on its acrylic strip; most kits include M2 too. |

### Sensor, lights, buttons: $15

| Item | Where | Qty | ~$ each | Notes |
|---|---|---|---|---|
| [BME280 temperature and humidity sensor](https://www.aliexpress.us/w/wholesale-bme280-module-i2c.html) | AliExpress | 1 | 4 | Watches heat and damp in the Pi box. Many cheap listings send a BMP280, which has no humidity: pick one whose reviews confirm BME280, or get the Amazon one (about $8). |
| [Waterproof momentary push button, 12 mm](https://www.aliexpress.us/w/wholesale-12mm-waterproof-momentary-push-button.html) | AliExpress | 3 | 2 | BATT, POWER and SETUP, facing down on the bottom of the service box. Momentary, not latching. |
| [5 mm LEDs, green and amber, and 330 Ω resistors](https://www.aliexpress.us/w/wholesale-5mm-led-assorted-kit.html) | AliExpress | 1 | 3 | PWR (green) and ACT (amber), glued behind the service box's clear lid, so no holders are needed. One resistor per light; any ¼ W from 220 to 470 Ω works. |
| [Female-to-female jumper wires](https://www.aliexpress.us/w/wholesale-dupont-jumper-wire-female-female.html) | AliExpress | 1 | 2 | For the sensor, lights and buttons at the Pi's header. |

### Power: $241

| Item | Where | Qty | ~$ each | Notes |
|---|---|---|---|---|
| [Witty Pi 4 HAT, full size](https://www.adafruit.com/product/5704) | Adafruit | 1 | 35 | Not on Amazon; Adafruit is UUGear's US distributor. Get the full-size HAT (product 5704): it takes 12 V straight from the battery. No coin cell included. |
| [CR2032 coin cell](https://www.amazon.com/s?k=cr2032+battery) | Amazon | 1 | 6 | Keeps the Witty Pi's clock running. Any shop sells these. |
| [12 V 12 Ah LiFePO4 battery, low-temperature protection](https://www.amazon.com/s?k=12v+12ah+lifepo4+low+temperature+protection) | Amazon | 1 | 40 | About 6 × 3.9 × 3.7 in, which the bay is laid out for. Check for a low-temperature charge cutoff. Not from AliExpress: capacity claims there are often inflated. |
| [20 W 12 V monocrystalline solar panel](https://www.amazon.com/s?k=20+watt+12+volt+monocrystalline+solar+panel) | Amazon | 2 | 30 | One on each roof slope. The roof takes up to about 15½ × 14¼ in; 15 × 13½ in is typical (Misopily, Solarland, VEVOR). Kits that include a small controller or clips are fine: you won't need those parts. |
| [Victron SmartSolar MPPT 75/10](https://www.amazon.com/Victron-SmartSolar-MPPT-75-10/dp/B075NTT8GH) | Amazon | 1 | 75 | Must be SmartSolar (built-in Bluetooth, which Perch reads), not BlueSolar. Buy from an authorized seller: copies exist on AliExpress. |
| [USB-C PD charger board for 4S LiFePO4 (14.6 V), IP2368 or IP2369](https://www.aliexpress.us/w/wholesale-ip2368-4s-lifepo4-usb-c-charger.html) | AliExpress | 1 | 8 | The listing must say 4S LiFePO4, 14.6 V: the 4S lithium-ion version charges to 16.8 V and would overcharge the battery. Pick one with 4 level lights and a button, up to about 45 W. Check its full voltage on the bench ([ASSEMBLY.md](ASSEMBLY.md#3-bench-test-the-solar-power), stage 3). |
| [Waterproof USB-C panel-mount socket with cap](https://www.aliexpress.us/w/wholesale-waterproof-usb-c-panel-mount-extension.html) | AliExpress | 1 | 5 | A panel-mount USB-C extension: a socket that screws into a hole, with a short cable to a plug for the charger board. It must be rated for PD at 20 V and 3 A or more. Measure its thread before drilling. |
| [Solar panel Z-brackets, set of 4](https://www.aliexpress.us/w/wholesale-solar-panel-z-bracket.html) | AliExpress | 2 | 6 | Four per panel, bolted through the roof boards. About $12 a set on Amazon. |

### Wiring: $22

| Item | Where | Qty | ~$ each | Notes |
|---|---|---|---|---|
| [Inline blade fuse holder, 14 AWG, with 15 A and 5 A fuses](https://www.aliexpress.us/w/wholesale-inline-blade-fuse-holder-14awg-waterproof.html) | AliExpress | 2 | 3 | 15 A on the battery's lead to the Victron (Victron asks for 15–20 A on the 75/10), 5 A on its lead to the USB-C charger. Both close to the battery. |
| [Crimp terminal kit with crimper](https://www.aliexpress.us/w/wholesale-crimp-terminal-kit-with-crimper.html) | AliExpress | 1 | 12 | Ring and spade terminals for the battery, fuse and Victron leads. Most 12 Ah batteries have 6.3 mm (F2) tabs; check yours. |
| [Lever connectors, 2- and 3-way](https://www.aliexpress.us/w/wholesale-lever-wire-connector.html) | AliExpress | 1 | 4 | Join the two panels in parallel, the power cable to the Witty Pi's input lead, and the service box's ground wires. |

### Boxes and sealing: $16

| Item | Where | Qty | ~$ each | Notes |
|---|---|---|---|---|
| [IP65 ABS box, about 100×68×50 mm](https://www.aliexpress.us/w/wholesale-ip65-junction-box-100x68x50.html) | AliExpress | 1 | 4 | The Pi box, on the back of the partition. Pick one with screw holes outside the seal. |
| [IP65 box with a clear lid, about 115×90×55 mm](https://www.aliexpress.us/w/wholesale-ip65-junction-box-clear-cover-115x90x55.html) | AliExpress | 1 | 6 | The service box on the back gable. The charger's level lights and the PWR and ACT lights show through the clear lid. |
| [PG7 cable glands](https://www.aliexpress.us/w/wholesale-pg7-cable-gland.html) | AliExpress | 1 | 2 | Eight used: four in the roof for the panels' leads, two in the Pi box, two from the service box. They grip cable 3–6.5 mm across. Packs of 10. |
| [M12×1.5 breather vent](https://www.aliexpress.us/w/wholesale-m12x1.5-breather-vent.html) | AliExpress | 1 | 2 | Lets the Pi box breathe without letting water in, so condensation doesn't build up. Needs a 12 mm hole. |
| [Silica gel packs](https://www.aliexpress.us/w/wholesale-silica-gel-packets.html) | AliExpress | 1 | 2 | One in the Pi box. Swap it each season. |

### Optional, later: $10

| Item | Where | Qty | ~$ each | Notes |
|---|---|---|---|---|
| [AM312 PIR motion sensor](https://www.aliexpress.us/w/wholesale-am312-pir-sensor.html) | AliExpress | 1 | 1 | A second motion trigger, for later. |
| [INMP441 I2S microphone](https://www.aliexpress.us/w/wholesale-inmp441-i2s-microphone.html) | AliExpress | 1 | 2 | Records birdsong with the clips, for later. |
| [USB Wi-Fi adapter with external antenna, and a micro-USB OTG adapter](https://www.aliexpress.us/w/wholesale-usb-wifi-adapter-antenna-raspberry-pi.html) | AliExpress | 1 | 7 | Only if the Wi-Fi signal at the feeder is weak. Pick one sold as working on Raspberry Pi or Linux. The OTG adapter plugs it into the Zero. |

## Hardware store: $330

Bring the cut list ("Cut the parts" in the [picture instructions](docs/assembly/perch-assembly.pdf)) and the store can make the straight cuts.

### Wood: $87

| Item | Qty | ~$ each | Notes |
|---|---|---|---|
| Cedar 1×10, 6 ft | 1 | 28 | Floor A, walls C, partition D and fill cover L. Untreated, straight, few knots. No 1×10? A 1×12 ripped down works. |
| Cedar 1×8, 4 ft | 1 | 16 | Front and back gables F and G, and the back door E. |
| Cedar or pine 1×2, 4 ft | 1 | 4 | Tray sides B. |
| ¼ in exterior or sanded plywood, 2 × 4 ft | 1 | 15 | The two roof boards H. Many stores sell 2 × 4 ft handy panels, and will cut them. |
| Hardwood dowels, ⅜ in round and ½ in square, 36 in each | 1 | 6 | The perch J and the tray's lip K. |
| 2 in PVC pipe, 2 ft | 1 | 6 | The camera tube M. Often sold in 2 ft lengths. |
| Aluminium angle, 1½ × 1½ × 1/16 in, 3 ft | 1 | 12 | The ridge cap N. |

### Screws and hanging: $67

| Item | Qty | ~$ each | Notes |
|---|---|---|---|
| #8 × 1¼ in stainless wood screws | 1 | 8 | Part 101: about 12. |
| #8 × 2 in stainless wood screws | 1 | 10 | Part 102: about 30. A box of 50. |
| #6 × 1 in stainless wood screws | 1 | 6 | Part 103: about 20, for the roof boards and ridge cap. |
| #6 × ⅝ in stainless pan-head screws | 1 | 4 | Part 104: about 16, for the Pi box, Victron, battery strap and service box. |
| #6 × ¾ in stainless pan-head screws, with washers | 1 | 4 | Part 113: four, for the acrylic window. |
| ¼-20 threaded rod (24 in), 3 nuts, a lock nut, 2 fender washers, a rubber washer and a forged eye nut | 1 | 15 | Part 105, the hanger: the rod is cut to 17 in. Stainless or zinc-plated. Get a forged eye nut, not a bent-wire one. |
| ¼-20 × 1 in bolts, fender washers and lock nuts, 8 of each | 1 | 8 | Bolt the Z-brackets (part 107) through the roof boards. |
| Chain, about 12 in, with 2 quick links | 1 | 8 | Part 106: from the eye nut to the pole's arm. Galvanized or stainless; the store can cut it. |
| Plumber's strap (metal hanger strap) | 1 | 4 | Part 108: holds the battery down. 12 in is enough. |

### Sealing and paint: $62

| Item | Qty | ~$ each | Notes |
|---|---|---|---|
| Titebond III wood glue | 1 | 8 | On every joint. Waterproof once cured. |
| Clear outdoor silicone | 1 | 7 | Seals the roof seams, the ridge cap, the Z-bracket feet and the camera tube. |
| Foam weatherstrip tape, ⅜ in | 1 | 6 | Part 111: around the back door, and the foam ring on the camera tube. |
| Fiberglass insect screen, small roll or repair patch | 1 | 6 | Part 112: over the four vent holes, from inside. |
| Clear acrylic sheet, 2–3 mm, 11 × 14 in | 1 | 10 | The seed window W (10¾ × 5⅞ in) and the camera strip. |
| Exterior primer and paint, quart or sample size | 1 | 25 | The outside only; the hopper stays bare. A light colour keeps the bay cooler. |

### Wiring: $9

| Item | Qty | ~$ each | Notes |
|---|---|---|---|
| 14 AWG stranded wire, red and black, 2 ft each | 1 | 3 | Battery and fuse leads. Sold by the foot. |
| Thermostat wire 18/2, 6 ft | 1 | 4 | Victron's load output to the Pi box, and the battery to the USB-C charger. Sold by the foot. |
| Thermostat wire 18/5, 2 ft | 1 | 2 | Pi box to the service box: two lights, two buttons and a ground. Sold by the foot. |

### Mounting: $105

| Item | Qty | ~$ each | Notes |
|---|---|---|---|
| Heavy-duty feeder pole with an arm, rated 35 lb or more | 1 | 80 | The feeder weighs about 25 lb with seed, and most shepherd's crooks hold 10–15 lb. The arm must reach 16 in or more so the roof can turn. One example: [Duncraft Heavy Duty Sectional Pole](https://duncraft.com/heavy-duty-sectional-pole) (35 lb). A 4×4 post with a bracket arm also works. |
| Squirrel baffle that fits the pole | 1 | 25 | On the pole, below the arm. |

### Tools: $97

| Item | Qty | ~$ each | Notes |
|---|---|---|---|
| 2⅜ in and 1¾ in hole saws, with arbor | 1 | 20 | The camera-tube hole in the partition and the fill hole in the front gable. |
| Step drill bit | 1 | 12 | Holes in the plastic boxes and the acrylic. |
| ¾ in and 1 in spade bits | 1 | 8 | The vents, and the service box's cable holes in the back gable. |
| Hacksaw | 1 | 12 | Cuts the PVC, the aluminium angle and the threaded rod. |
| Multimeter | 1 | 20 | Checks polarity before anything touches the Pi, and the charger's full voltage. |
| Soldering iron | 1 | 20 | Solders the lights' resistors and the BATT button's wires. |
| Caulk gun | 1 | 5 | For the silicone. |
