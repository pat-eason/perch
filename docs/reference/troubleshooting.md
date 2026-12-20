---
description: Fixes for common Perch problems, from a dashboard that won't open to clips that don't upload, with the commands to look closer.
---

# Troubleshooting

Start with the amber **ACT light** on the feeder. It says which part to look at:

| ACT light | Meaning |
| --- | --- |
| On, steady | Recording a clip |
| One short blink every 2 seconds | All is well |
| Two short blinks every 2 seconds | Watching, but no Wi-Fi |
| Fast blinking | Wi-Fi setup mode |
| Off | The camera service isn't running, or the Pi is off |

To look closer, log in to the Pi with `ssh <you>@perch.local` and read a service's log, such as `journalctl -u perch-capture -n 50`. See [Command line](/reference/commands#the-services).

## The dashboard won't open

- **Check you're on the same Wi-Fi** as Perch. The dashboard isn't on the internet.
- **Two blinks or fast blinking?** Perch is off the Wi-Fi. Within 90 seconds it starts setup mode: see [Setup mode from a phone](/guide/wifi#setup-mode-from-a-phone).
- **Use the Pi's address instead of perch.local.** Some phones and computers don't look up `.local` names. The address is on the [Wi-Fi](/guide/wifi) page, under **Address**, and in your router's list of devices.
- **Still nothing?** On the Pi, `systemctl status perch-web` shows whether the dashboard is running, and `journalctl -u perch-web -n 50` why not.

## I forgot the password

On the Pi, this goes back to `perchAdmin` / `perchPassword`:

```bash
sudo -u perch /opt/perch/.venv/bin/perch reset-password
```

## No clips

1. **Is the ACT light off?** The camera service isn't running: `systemctl status perch-capture` and `journalctl -u perch-capture -n 50` say why. A camera the Pi can't see is the usual reason: check the ribbon cable at both ends, with the Pi unplugged.
2. **Open the [Camera](/guide/camera) page.** It should say **Live**. If the picture is there, Perch can see.
3. **Check the motion area.** Only movement inside it counts. Is the perch inside it?
4. **Lower *Movement needed to start a clip*** a little: small birds change only a small part of the picture.

## Too many empty clips

Wind, rain and shadows can look like birds, more so on a feeder that sways.

- Draw a **tighter motion area**, around the tray and perch only, leaving out sky, branches and the roof's edge.
- Raise ***Movement needed to start a clip*** a little, or ***Frames in a row with movement***.
- A sudden change across most of the picture, such as a cloud passing, is already ignored.

## Blurry clips

- On the [Camera](/guide/camera) page, turn **Autofocus** off and set the focus with the slider while watching the live view. A fixed focus stays sharper than autofocus, which can pick the background.
- **Fog or drops on the window** in front of the lens mean damp air in the camera tube. Check the foam ring against the window and the tube's seal.

## Clips aren't uploading

The [System](/guide/system) page shows what's waiting.

- **Spaces: Not set up.** Uploads need the endpoint, bucket, key and secret: see [Connect Spaces](/guide/install#4-connect-spaces).
- **Retrying**, with an error underneath. Perch tries again, waiting longer each time. An access-denied error usually means a wrong key or secret, or a key that isn't allowed to use that bucket; a not-found error, a wrong bucket name or endpoint.
- **Waiting, with no error.** Perch is probably offline: two blinks on the ACT light. Clips upload once it's back.

Recording carries on either way, and clips that haven't been uploaded are kept until the SD card is nearly full.

## Clip times are wrong

- **A few hours off:** set the time zone, with `perch set timezone America/Chicago` (your own zone) or when joining Wi-Fi from the [Wi-Fi](/guide/wifi) page.
- **Wildly wrong:** the Pi's clock hasn't been set yet. It sets itself from the internet once Perch is online; the **Clock** line on the [System](/guide/system) page says whether it has. Each clip's details say whether the clock was synced when it was recorded.

## Setup mode

- **No Perch-Setup hotspot?** It starts 90 seconds after Perch loses Wi-Fi, or when the setup button is held for 5 seconds. The ACT light blinks fast while it's on.
- **The setup page doesn't open by itself** after joining the hotspot: open **http://10.42.0.1/wifi**.
- **Perch won't join my network.** It can only use 2.4 GHz networks: if your router has separate 2.4 GHz and 5 GHz names, pick the 2.4 GHz one. A mistyped password is the usual reason. The hotspot comes back within about a minute, and the Wi-Fi page says what went wrong.
- **A weak signal**: under 35% on the Wi-Fi page, or below -75 dBm on the System page. Move the router or the feeder, add a Wi-Fi extender, or use the USB Wi-Fi adapter from the [shopping list](/build/shopping).

## Power warnings

The **Power** line on the [System](/guide/system) page shows what the Pi has reported since it started.

- **Undervoltage** usually means a weak battery or a thin cable.
- **The soft temperature limit**, or a throttled CPU, usually means a feeder in full sun. Paint the outside a light colour, or move the feeder.
