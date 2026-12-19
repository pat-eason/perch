"""The setup button: hold it for 5 seconds to start Wi-Fi setup mode.

Wire a momentary push button between the GPIO pin in the `setup_button_gpio` setting
(BCM numbering, default 27, physical pin 13) and ground. The pin's internal pull-up
is used, so no resistor is needed. Not yet tried on hardware.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

log = logging.getLogger(__name__)

HOLD_S = 5.0


def watch_setup_button(pin: int | None, on_hold: Callable[[], None]) -> Any:
    """Start watching the button. Returns an object to keep alive, or None if there's no button."""
    if pin is None:
        return None
    try:
        from gpiozero import Button
    except ImportError:
        log.info("gpiozero isn't available, so the setup button is off")
        return None
    try:
        button = Button(pin, pull_up=True, hold_time=HOLD_S)
    except Exception as exc:  # noqa: BLE001 - no GPIO here, or the pin is taken
        log.warning("Couldn't use GPIO %s for the setup button: %s", pin, exc)
        return None
    button.when_held = lambda: on_hold()
    log.info("Setup button on GPIO %s: hold %g s for setup mode", pin, HOLD_S)
    return button
