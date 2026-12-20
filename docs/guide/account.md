---
description: Change your password, choose light or dark, and log out.
---

# Account and appearance

Your password, light or dark, and logging out. Open it from [your menu](/guide/tour#the-menu) under your initial.

![The Account page with three numbered parts](/screenshots/account.webp)

<div class="callouts">

1. **Change password**. Type the current one, then the new one twice. It needs at least 8 characters, and can't be the default. Change it before putting Perch outdoors: until you do, every page reminds you.
2. **Appearance**: **Light**, **Dark** or **System**. See [Light and dark](#light-and-dark).
3. **Log out** of this browser.

</div>

**Forgot your password?** On the Pi, this goes back to the default login, `perchAdmin` / `perchPassword`:

```bash
sudo -u perch /opt/perch/.venv/bin/perch reset-password
```

## Light and dark

<div class="side-by-side">

![The clip list in the light theme](/screenshots/readme-clips-light.webp)

![The clip list in the dark theme](/screenshots/readme-clips-dark.webp)

</div>

The dashboard follows your phone or computer: light by day, dark at night if that's how it's set. To choose one yourself, pick **Light** or **Dark** here or in [your menu](/guide/tour#the-menu); **System** goes back to following your device.

The choice is kept in this browser only, so your phone and your computer can differ. It applies before the page draws, so a dark page never flashes white.

If your device asks for less motion (**Reduce motion** on iPhone and Mac, **Remove animations** on Android and Windows), the dashboard drops its animations and the birds behind the login page.
