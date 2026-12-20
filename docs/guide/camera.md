---
description: "The Camera page: the live view, setting the focus on the perch, and drawing the motion area."
card: /screenshots/readme-camera.webp
---

# Camera

Set the focus and choose where movement counts. Changes apply between clips, within a few seconds, with no restart.

![The Camera page with six numbered parts](/screenshots/camera.webp)

<div class="callouts">

1. **Live view**: what the camera sees, a new picture every second or so. It says **Live** while pictures are arriving. Perch only makes these pictures while someone has this page open, to spare the SD card. The box marked **Motion area** is the [motion area](#motion).
2. **Focus reading**: how far away the camera is focused, such as *about 12 cm*, or *autofocus*.
3. **Autofocus**. Off is better for a feeder: a fixed focus on the perch stays sharper than autofocus, which can pick the background.
4. **Focus slider**, from **Far** to **Close**. Drag it while watching the live view until the perch is sharp. It saves by itself and says **✓ Saved**. In the feeder from the [picture instructions](/build/instructions), the perch is about 12 cm (4½ in) from the lens, which is 8.5 on the slider.
5. **Motion area**: only movement inside it starts a clip. To draw it, drag across the live view. Leave out swaying branches, sky and the edge of the roof. **Use the whole picture** removes it.
6. **How much movement**, then **Save motion settings** further down:
   - **Movement needed to start a clip**, as a percentage of the motion area, from 0.2% to 10%. Lower catches smaller birds, but also more leaves and shadows.
   - **Frames in a row with movement**, from 1 to 10. Higher ignores quick flickers. The camera checks for movement 10 times a second, so 3 frames is 0.3 seconds.

</div>

## Motion

Only movement inside the motion area starts a clip; the rest of the picture is ignored. The area is saved with **Save motion settings**, not as you draw it. Focus, by contrast, saves as you move the slider.

## Getting it right

1. Fill the feeder and open this page on your phone, standing next to Perch.
2. Turn **Autofocus** off and drag the focus slider until the edge of the perch is sharp.
3. Draw the motion area around the perch and the seed tray.
4. Save, then watch the [Clips](/guide/clips) page for a day.
   - **Too many empty clips** (leaves, shadows, rain): raise **Movement needed** a little, or make the motion area smaller.
   - **Birds missed**: lower **Movement needed**, or **Frames in a row**.

The simulator blurs its picture the way the Pi camera would: it's sharp at 8.5, as on the real feeder.

## From the command line

The same settings can be changed on the Pi:

```bash
sudo -u perch /opt/perch/.venv/bin/perch set lens_position 8.5
sudo -u perch /opt/perch/.venv/bin/perch set motion_region '[0.1, 0.3, 0.8, 0.7]'
```

`motion_region` is `[x, y, width, height]` as fractions of the picture, from the top left. `lens_position null` turns autofocus back on.
