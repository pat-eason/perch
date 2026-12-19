"""The Wi-Fi watchdog and setup mode.

The Pi's Wi-Fi chip can't run a hotspot and stay on the home network at the same time,
so Perch switches between the two:

- **Connected:** joined a saved network. Nothing to do.
- **Offline:** no connection. NetworkManager keeps trying saved networks. After
  `setup_after_s` (or right away if nothing is saved), Perch starts setup mode.
- **Setup:** the `Perch-Setup-XXXX` hotspot is on and phones that join it are sent to the
  Wi-Fi page (a captive portal). After `setup_timeout_s` with no one using it, the hotspot
  closes and Perch goes back to trying saved networks.
- **Joining:** someone picked a network on the Wi-Fi page. Perch leaves the hotspot,
  tries the network, and comes back to setup mode with the reason if it can't join.

The setup button (held 5 s) and the Wi-Fi page can also start setup mode.

Capture and uploads don't depend on any of this: clips wait in the upload queue while
Perch is offline or in setup mode.

All changes happen on the service's own thread, one at a time. The dashboard asks for
them with the `request_*` methods and reads `status()`.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable

from .. import system
from ..settings import Settings
from .base import Link, SavedNetwork, WifiBackend, WifiError, WifiNetwork

log = logging.getLogger(__name__)

JOIN_TIMEOUT_S = 45.0
HANDOFF_S = 3.0  # time for the page that asked to reach the phone before the hotspot goes away
SAVED_REFRESH_S = 30.0
CLOCK_TOLERANCE_S = 120.0


@dataclass(frozen=True)
class NetworkEvent:
    ts: float
    text: str
    problem: bool = False


@dataclass(frozen=True)
class NetworkStatus:
    """A snapshot for the dashboard."""

    mode: str  # starting | connected | offline | setup | joining
    ssid: str | None
    ip: str | None
    signal: int | None
    hotspot_name: str
    offline_since: float | None
    setup_starts_at: float | None  # when an offline Perch will start setup mode
    setup_since: float | None
    setup_reason: str | None
    setup_closes_at: float | None
    joining_ssid: str | None
    last_error: str | None
    networks: list[WifiNetwork] = field(default_factory=list)
    scanned_at: float | None = None
    events: list[NetworkEvent] = field(default_factory=list)


class NetworkService:
    def __init__(
        self,
        backend: WifiBackend,
        *,
        load_settings: Callable[[], Settings],
        stop: threading.Event | None = None,
        set_clock: Callable[[float], None] = system.set_clock,
        clock_synced: Callable[[], bool | None] = system.clock_synced,
        now: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        tick_s: float = 2.0,
        handoff_s: float = HANDOFF_S,
    ):
        self.backend = backend
        self.load_settings = load_settings
        self.stop = stop or threading.Event()
        self.set_clock = set_clock
        self.clock_synced = clock_synced
        self.now = now
        self.sleep = sleep
        self.tick_s = tick_s
        self.handoff_s = handoff_s

        self.settings = load_settings()
        self.hotspot_name = f"Perch-Setup-{backend.hotspot_suffix()}"
        self.mode = "starting"
        self.link = Link("down")
        self.offline_since: float | None = None
        self.setup_since: float | None = None
        self.setup_reason: str | None = None
        self.last_activity = 0.0
        self.joining_ssid: str | None = None
        self.last_error: str | None = None
        self.networks: list[WifiNetwork] = []
        self.scanned_at: float | None = None
        self._connected_ssid: str | None = None
        self._saved: list[SavedNetwork] | None = None
        self._saved_at = 0.0
        self._started = now()
        self._commands: deque[tuple] = deque()
        self._wake = threading.Event()
        self._events: deque[NetworkEvent] = deque(maxlen=40)
        self._events_lock = threading.Lock()

    # -- for the dashboard (any thread) -----------------------------------------------

    def status(self) -> NetworkStatus:
        s = self.settings
        mode = "joining" if self.joining_ssid else self.mode
        with self._events_lock:
            events = list(reversed(self._events))
        return NetworkStatus(
            mode=mode,
            ssid=self.link.ssid if self.mode == "connected" else None,
            ip=self.link.ip if self.mode == "connected" else None,
            signal=self.link.signal if self.mode == "connected" else None,
            hotspot_name=self.hotspot_name,
            offline_since=self.offline_since if self.mode == "offline" else None,
            setup_starts_at=self.offline_since + s.setup_after_s if self.mode == "offline" and self.offline_since else None,
            setup_since=self.setup_since if self.mode == "setup" else None,
            setup_reason=self.setup_reason if self.mode == "setup" else None,
            setup_closes_at=self.last_activity + s.setup_timeout_s if self.mode == "setup" else None,
            joining_ssid=self.joining_ssid,
            last_error=self.last_error,
            networks=list(self.networks),
            scanned_at=self.scanned_at,
            events=events,
        )

    @property
    def in_setup(self) -> bool:
        return self.mode == "setup" and not self.joining_ssid

    def touch(self) -> None:
        """Someone is using setup mode; keep the hotspot open."""
        if self.mode == "setup":
            self.last_activity = self.now()

    def saved(self) -> list[SavedNetwork]:
        try:
            return self.backend.saved()
        except WifiError as exc:
            log.warning("Couldn't list saved networks: %s", exc)
            return []

    def rescan(self) -> list[WifiNetwork]:
        """Scan now if the radio allows it; otherwise keep the list from before setup mode."""
        try:
            self._store_scan(self.backend.scan(rescan=True))
        except WifiError as exc:
            log.info("Scan not possible right now (%s); keeping the earlier list", exc)
        return self.networks

    def request_setup(self, reason: str, *, handoff: bool = False) -> None:
        """Start setup mode. `handoff` waits a moment first, so a page can reach the browser."""
        self._command("setup", reason, handoff)

    def request_leave_setup(self) -> None:
        self._command("leave_setup")

    def request_join(self, ssid: str, password: str, *, hidden: bool = False) -> None:
        self.joining_ssid = ssid  # shown at once, before the service thread picks it up
        self.last_error = None
        self._command("join", ssid, password, hidden)

    def request_forget(self, ssid: str) -> None:
        self._command("forget", ssid)

    def set_clock_from_client(self, client_ts: float) -> bool:
        """Set the clock from a phone's, if the clock hasn't been set from the internet."""
        if self.clock_synced() is True:
            return False
        offset = client_ts - self.now()
        if abs(offset) < CLOCK_TOLERANCE_S:
            return False
        try:
            self.set_clock(client_ts)
        except OSError as exc:
            self._event(f"Couldn't set the clock from your phone: {exc}", problem=True)
            return False
        self._event(f"Set the clock from your phone ({offset:+.0f} s)")
        return True

    # -- the service thread --------------------------------------------------------------

    def run(self) -> None:
        log.info("Wi-Fi watchdog running (setup hotspot: %s)", self.hotspot_name)
        while not self.stop.is_set():
            self._wake.clear()
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - keep watching; the next tick may work
                log.exception("Wi-Fi watchdog error")
            self._wake.wait(self.tick_s)
        log.info("Wi-Fi watchdog stopped")

    def tick(self) -> None:
        self.settings = self.load_settings()
        while self._commands:
            self._handle(*self._commands.popleft())
        self._watch()

    def _command(self, *command) -> None:
        self._commands.append(command)
        self._wake.set()

    def _handle(self, kind: str, *args) -> None:
        if kind == "setup":
            reason, handoff = args
            if self.mode != "setup":
                if handoff:
                    self.sleep(self.handoff_s)
                self._enter_setup(reason)
        elif kind == "leave_setup":
            if self.mode == "setup":
                self._leave_setup("Left setup mode")
        elif kind == "join":
            self._join(*args)
        elif kind == "forget":
            try:
                self.backend.forget(args[0])
                self._event(f"Forgot {args[0]}")
            except WifiError as exc:
                self._event(f"Couldn't forget {args[0]}: {exc}", problem=True)
            self._saved = None

    def _watch(self) -> None:
        s = self.settings
        now = self.now()
        link = self.backend.link()
        self.link = link

        if self.mode == "setup":
            if link.mode != "hotspot":
                self._event("The setup hotspot stopped by itself; starting it again", problem=True)
                if not self._start_hotspot():
                    self.mode = "offline"
                    self.offline_since = now
            elif now - self.last_activity >= s.setup_timeout_s:
                self._leave_setup(f"No one used setup mode for {s.setup_timeout_s / 60:g} min; trying Wi-Fi again")
            return

        if link.mode == "client":
            if self.mode != "connected" or link.ssid != self._connected_ssid:
                self._event(f"Connected to {link.ssid}" + (f" ({link.ip})" if link.ip else ""))
                self._connected_ssid = link.ssid
            self.mode = "connected"
            self.offline_since = None
            return

        if link.mode == "hotspot":
            # Our hotspot is already on, e.g. the dashboard restarted during setup mode.
            self.mode = "setup"
            self.setup_since = self.last_activity = now
            self.setup_reason = "The setup hotspot was already on"
            self._event("Found the setup hotspot already on")
            return

        if self.mode == "connected":
            self._event(f"Lost the connection to {self._connected_ssid}", problem=True)
        if self.mode != "offline" or self.offline_since is None:
            self.offline_since = now
        self.mode = "offline"
        self._connected_ssid = None

        if self._saved is None or now - self._saved_at >= SAVED_REFRESH_S:
            self._saved = self.saved()
            self._saved_at = now
        if not self._saved:
            self._enter_setup("No Wi-Fi network is saved yet")
        elif now - self.offline_since >= s.setup_after_s:
            self._enter_setup(f"No Wi-Fi connection for {now - self.offline_since:.0f} s")

    # -- changes ----------------------------------------------------------------------

    def _enter_setup(self, reason: str) -> None:
        # Scan first: the radio can't reliably scan once it's running the hotspot.
        try:
            self._store_scan(self.backend.scan(rescan=True))
        except WifiError as exc:
            log.warning("Scan before setup mode failed: %s", exc)
        if not self._start_hotspot():
            self.mode = "offline"
            self.offline_since = self.now()  # try again after another setup_after_s
            return
        self.mode = "setup"
        self.setup_since = self.last_activity = self.now()
        self.setup_reason = reason
        self._event(f"Started setup mode ({reason}). Join {self.hotspot_name} to set up Wi-Fi.")

    def _start_hotspot(self) -> bool:
        try:
            self.backend.start_hotspot(self.hotspot_name, self.settings.hotspot_password)
        except WifiError as exc:
            self._event(f"Couldn't start the setup hotspot: {exc}", problem=True)
            return False
        return True

    def _stop_hotspot(self) -> None:
        try:
            self.backend.stop_hotspot()
        except WifiError as exc:
            log.warning("Couldn't stop the setup hotspot: %s", exc)

    def _leave_setup(self, why: str) -> None:
        self._stop_hotspot()
        self.mode = "offline"
        self.offline_since = self.now()
        self.setup_since = self.setup_reason = None
        self._event(why)
        self.backend.reconnect()

    def _join(self, ssid: str, password: str, hidden: bool) -> None:
        was_setup = self.mode == "setup"
        self.joining_ssid = ssid
        self._event(f"Trying to join {ssid}")
        try:
            self.sleep(self.handoff_s)
            if was_setup:
                self._stop_hotspot()
            self.backend.connect(ssid, password, hidden=hidden, timeout_s=JOIN_TIMEOUT_S)
        except WifiError as exc:
            self.last_error = f"Couldn't join {ssid}: {exc}"
            self._event(self.last_error, problem=True)
            if was_setup:
                self.mode = "offline"
                self._enter_setup(f"Joining {ssid} didn't work")
            else:
                self.mode = "offline"
                self.offline_since = self.now()
                self.backend.reconnect()
        else:
            self.last_error = None
            self.link = self.backend.link()
            self.mode = "connected"
            self._connected_ssid = self.link.ssid or ssid
            self.offline_since = self.setup_since = self.setup_reason = None
            self._event(f"Joined {ssid}" + (f" ({self.link.ip})" if self.link.ip else ""))
        finally:
            self.joining_ssid = None
            self._saved = None

    def _store_scan(self, networks: list[WifiNetwork]) -> None:
        self.networks = networks
        self.scanned_at = self.now()

    def _event(self, text: str, problem: bool = False) -> None:
        (log.warning if problem else log.info)("%s", text)
        with self._events_lock:
            self._events.append(NetworkEvent(self.now(), text, problem))
