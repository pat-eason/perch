---
description: Open the Perch dashboard, log in, and find your way around it on a phone or a computer.
card: /screenshots/readme-clips-light.webp
---

# Logging in and a tour

How to open the dashboard, log in, and find your way around it. Each page of the dashboard has its own section in this guide, under *Using the dashboard*.

## Opening the dashboard

On a phone or computer on the same Wi-Fi as Perch, open **http://perch.local**. (If you gave the Pi a different hostname, use that name with `.local`.) The dashboard works the same on a phone and on a computer.

If Perch isn't on your Wi-Fi yet, it starts its own hotspot. See [Setup mode from a phone](/guide/wifi#setup-mode-from-a-phone).

To try the dashboard without a Pi, see [Try it on your computer](/guide/try-it).

## Logging in

![The login page with three numbered parts](/screenshots/login.webp)

<div class="callouts">

1. **Username**. A new Perch has one login: `perchAdmin`, password `perchPassword`. Change the password on the [Account](/guide/account) page before putting Perch outdoors.
2. **Show password**. Shows what you typed, so you can check it on a phone keyboard.
3. **Log in**. You stay logged in on this browser until you log out.

</div>

Forgot the password? On the Pi, `sudo -u perch /opt/perch/.venv/bin/perch reset-password` goes back to the default login.

## A tour of the dashboard

![The Clips page on a computer, with five numbered areas](/screenshots/tour.webp)

<div class="callouts">

1. **Perch**. Takes you back to the clips from any page.
2. **Tabs**: [Clips](/guide/clips), [Activity](/guide/activity), [Camera](/guide/camera), [Wi-Fi](/guide/wifi) and [System](/guide/system). The page you're on is highlighted.
3. **Your menu**, under your initial. See [The menu](#the-menu).
4. **Notices**. Things that need you show up here, on every page. This one stays until you change the default password. Another appears while Perch is in [Wi-Fi setup mode](/guide/wifi#setup-mode-from-a-phone).
5. **The page**. Here, every clip, newest first. See [Clips](/guide/clips).

</div>

### On a phone

![The Clips page on a phone, with the tabs along the bottom](/screenshots/tour-phone.webp)

<div class="callouts">

1. **Tabs** move to the bottom of the screen, where your thumb is.
2. **Your menu** stays at the top right.

</div>

### The menu

![The open menu, with four numbered parts](/screenshots/menu.webp)

<div class="callouts">

1. **Who's logged in**, and the name of this Perch (its `device_id`).
2. **Theme**: **Light**, **Dark**, or **System** to follow your phone or computer. See [Light and dark](/guide/account#light-and-dark).
3. **Account and password**. See [Account](/guide/account).
4. **Log out** of this browser.

</div>

Click outside the menu or press <kbd>Esc</kbd> to close it.
