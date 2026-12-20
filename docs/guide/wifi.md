---
description: The Wi-Fi page, setup mode from a phone when Perch is offline, and what the ACT status light means.
card: /screenshots/readme-wifi.webp
---

# Wi-Fi

Perch needs Wi-Fi to upload clips and to show you the dashboard. When it can't reach a network, it keeps recording and starts its own hotspot, so you can give it a new one from your phone.

## The Wi-Fi page

![The Wi-Fi page with seven numbered parts](/screenshots/wifi.webp)

<div class="callouts">

1. **Status**:
   - **Online**: the network Perch is on, its address and the dashboard's, and the signal. Under 35% is marked **Weak**: move the router or Perch, or add a Wi-Fi extender.
   - **Can't reach Wi-Fi**: how long Perch has been offline, and when setup mode starts if it doesn't get back on.
   - **Joining…**: Perch is trying a network. This takes up to a minute.
   - **Let's get Perch online**: setup mode. See [Setup mode from a phone](#setup-mode-from-a-phone).
2. **Start setup mode**: turns the hotspot on now, for example to move Perch to a new router. It asks first, because this page stops working when Perch leaves the network.
3. **Scan again** looks for networks again. The time of the last scan is above the list.

</div>

### Joining a network

4. **Networks Perch can see**, strongest first, with a padlock on those that need a password and bars for the signal. Perch can only use **2.4 GHz** networks: if your router has separate 2.4 GHz and 5 GHz names, pick the 2.4 GHz one. For a hidden network, choose **Other network** and type its name.
5. **Password**. Leave it empty for an open network. The eye shows what you typed.
6. **Time zone**. Filled in from your phone or computer, so clip times match your clock. Open it to change it.
7. **Join**. Perch leaves its current network to try the new one, so this page stops working. If it can't join, it starts setup mode again and shows the reason. If Perch's clock hasn't been set from the internet yet, it's set from your phone or computer's.

### Saved networks, the hotspot and recent changes

Further down the page:

![Three panels: saved networks, the setup hotspot, and recent changes](/screenshots/wifi-more.webp)

<div class="callouts">

1. **Saved networks**: networks Perch has joined. It tries these again when it's offline. **Forget** removes one: Perch won't join it again until you enter its password.
2. **Setup hotspot**: its name and password, which you need to join it from your phone. The name ends with four letters and numbers from this Pi's Wi-Fi hardware, so two Perches nearby have different names.
3. **Recent changes**: what Perch's Wi-Fi has done lately (joined, dropped out, started the hotspot), newest first. Problems are marked.

</div>

## Setup mode from a phone

Perch starts setup mode by itself when:
- it can't reach any saved network for 90 seconds, or has none yet (a new Perch),
- someone holds the **setup button** for 5 seconds,
- or someone presses **Start setup mode** on the Wi-Fi page.

The amber ACT light on the feeder blinks fast while it's in setup mode. Perch keeps recording; clips upload once it's back on Wi-Fi.

1. On your phone, open the Wi-Fi settings and join **Perch-Setup-** followed by four letters and numbers. The password is `perchsetup`.
2. The setup page opens by itself, as it does for hotel Wi-Fi. If it doesn't, open **http://10.42.0.1/wifi**.
3. Log in with your Perch username and password.

![The Wi-Fi page in setup mode on a phone, with three numbered parts](/screenshots/setup-phone.webp)

<div class="callouts">

1. **Let's get Perch online**: you're in setup mode.
2. **What to do**, in three steps.
3. **About this hotspot**: its name, why it started, and when it closes. If no one uses it for 15 minutes, it turns off and Perch tries its saved networks again. **Leave setup mode** does that now.

</div>

Then scroll down to the network list:

![Choosing a network and entering its password on a phone](/screenshots/setup-join-phone.webp)

<div class="callouts">

1. **Pick your home network.** The list was made just before the hotspot started: the Pi's radio may not be able to look for networks again while its hotspot is on.
2. **Enter its password.**
3. **Join.**

</div>

![The Joining page on a phone, with the next two steps](/screenshots/setup-switching-phone.webp)

Perch leaves the hotspot to join your network, so your phone drops off it. Switch your phone back to your home Wi-Fi and open **http://perch.local**.

If Perch can't join (a mistyped password is the usual reason), the hotspot comes back within about a minute. Join it again: the Wi-Fi page says what went wrong.

## The status light

The amber ACT light, behind the feeder's clear lid, shows what Perch is doing, so you can check on it from across the garden. (The green PWR light only says the Pi has power.)

| ACT light | Meaning |
| --- | --- |
| On, steady | Recording a clip |
| One short blink every 2 seconds | Watching the feeder, on Wi-Fi |
| Two short blinks every 2 seconds | Watching the feeder, but no Wi-Fi |
| Fast blinking | Wi-Fi setup mode: join the Perch-Setup hotspot |
| Off | The camera service isn't running, or the Pi is off |

## From the command line

On the Pi, NetworkManager does the work, so `nmcli` shows the same networks:

```bash
nmcli device wifi list
```

To change the hotspot's password, or how long Perch waits before starting setup mode:

```bash
sudo -u perch /opt/perch/.venv/bin/perch set hotspot_password 'a-new-password'
sudo -u perch /opt/perch/.venv/bin/perch set setup_after_s 120
```
