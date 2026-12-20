"""The ACT status light: one LED that shows what Perch is doing at a glance.

| ACT light                      | Meaning                                             |
|--------------------------------|-----------------------------------------------------|
| on, steady                     | recording a clip                                    |
| one short blink every 2 s      | watching the feeder, Wi-Fi connected                |
| two short blinks every 2 s     | watching the feeder, but no Wi-Fi                   |
| fast blinking                  | Wi-Fi setup mode: join the Perch-Setup hotspot      |
| off                            | the camera service isn't running (or the Pi is off) |

The green PWR light is wired straight to 3.3 V, so it only says the Pi has power.

The capture service writes a small status file in the data directory. perch-web, which
runs the Wi-Fi watchdog and already has the gpio group, reads it and drives the light.
Wire the LED's + leg through a 330 ohm resistor to the GPIO pin in the `status_led_gpio`
setting (BCM numbering, default 22, physical pin 15) and its - leg to ground.
Not yet tried on hardware.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable, Protocol

log = logging.getLogger(__name__)

CAPTURE_STATUS_FILE = "capture-status.json"
STATUS_EVERY_S = 10.0  # the capture service rewrites the file this often, and on every change
STALE_S = 30.0  # older than this and the capture service is taken to be stopped

# (light on?, seconds); each pattern lasts about 2 s, so a change shows within 2 s.
PATTERNS: dict[str, list[tuple[bool, float]]] = {
    "recording": [(True, 2.0)],
    "online": [(True, 0.1), (False, 1.9)],
    "offline": [(True, 0.1), (False, 0.25), (True, 0.1), (False, 1.55)],
    "setup": [(True, 0.1), (False, 0.1)] * 10,
    "stopped": [(False, 2.0)],
}


def write_capture_status(path: Path, *, recording: bool, now: float) -> None:
    """Write the capture service's status, replacing the file in one step."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"recording": recording, "ts": now}))
    os.replace(tmp, path)


def read_capture_status(path: Path, now: float) -> str:
    """recording, watching or stopped (no file, an unreadable one, or a stale one)."""
    try:
        data = json.loads(path.read_text())
        ts = float(data["ts"])
    except (OSError, ValueError, KeyError, TypeError):
        return "stopped"
    if not -STALE_S < now - ts < STALE_S:
        return "stopped"
    return "recording" if data.get("recording") else "watching"


def light_state(capture: str, network_mode: str | None) -> str:
    """Which pattern to show. Setup mode wins: it's what someone at the feeder needs to see."""
    if network_mode in ("setup", "joining"):
        return "setup"
    if capture == "stopped":
        return "stopped"
    if capture == "recording":
        return "recording"
    if network_mode in (None, "starting", "connected"):
        return "online"
    return "offline"


class Led(Protocol):
    def on(self) -> None: ...
    def off(self) -> None: ...


class StatusLight:
    def __init__(
        self,
        led: Led,
        status_file: Path,
        network_mode: Callable[[], str | None] = lambda: None,
        *,
        stop: threading.Event | None = None,
        clock: Callable[[], float] = time.time,
    ):
        self.led = led
        self.status_file = status_file
        self.network_mode = network_mode
        self.stop = stop or threading.Event()
        self.clock = clock

    def state(self) -> str:
        try:
            mode = self.network_mode()
        except Exception:  # noqa: BLE001 - the light must keep going whatever happens
            mode = None
        return light_state(read_capture_status(self.status_file, self.clock()), mode)

    def run(self) -> None:
        try:
            while not self.stop.is_set():
                for lit, seconds in PATTERNS[self.state()]:
                    self.led.on() if lit else self.led.off()
                    if self.stop.wait(seconds):
                        break
        finally:
            self.led.off()


def start_status_light(
    pin: int | None,
    status_file: Path,
    network_mode: Callable[[], str | None],
    stop: threading.Event,
) -> Any:
    """Drive the ACT light from a background thread. Returns the light, or None if there's none."""
    if pin is None:
        return None
    try:
        from gpiozero import LED
    except ImportError:
        log.info("gpiozero isn't available, so the status light is off")
        return None
    try:
        led = LED(pin)
    except Exception as exc:  # noqa: BLE001 - no GPIO here, or the pin is taken
        log.warning("Couldn't use GPIO %s for the status light: %s", pin, exc)
        return None
    light = StatusLight(led, status_file, network_mode, stop=stop)
    threading.Thread(target=light.run, name="status-light", daemon=True).start()
    log.info("Status light on GPIO %s", pin)
    return light
