"""Pretend Wi-Fi for `perch sim` and the tests.

A few made-up networks are "in range". Each has a router you can switch off and on from
the dashboard, to see what Perch does when the home network goes away. Like
NetworkManager, it rejoins saved networks on its own a few seconds after losing one.
While the simulated hotspot is on, it can't scan, which is the cautious assumption about
the Pi's Wi-Fi chip.
"""

from __future__ import annotations

import threading
import time
import zlib
from dataclasses import dataclass
from typing import Callable

from .base import Link, SavedNetwork, WifiError, WifiNetwork


@dataclass
class SimNetwork:
    ssid: str
    password: str | None  # None for an open network
    signal: int
    up: bool = True

    def visible(self) -> WifiNetwork:
        return WifiNetwork(self.ssid, self.signal, "WPA2" if self.password else "")


def default_networks() -> list[SimNetwork]:
    return [
        SimNetwork("Backyard", "birdseed", 72),
        SimNetwork("Neighbors", "not-yours-9", 48),
        SimNetwork("Garden Shed", None, 31),
        SimNetwork("NETGEAR-2.4", "weak-signal", 18),
    ]


class SimWifi:
    def __init__(
        self,
        *,
        portal_address: str,
        networks: list[SimNetwork] | None = None,
        saved: dict[str, str] | None = None,
        connect_s: float = 2.0,
        autoconnect_s: float = 3.0,
        device_id: str = "perch",
        now: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.portal_address = portal_address
        self.networks = {n.ssid: n for n in (networks if networks is not None else default_networks())}
        self._saved = dict(saved or {})  # ssid -> password
        self.connect_s = connect_s
        self.autoconnect_s = autoconnect_s
        self.device_id = device_id
        self.now = now
        self.sleep = sleep
        self._lock = threading.RLock()
        self.mode = "down"
        self.current: str | None = None
        self.hotspot_ssid: str | None = None
        self._down_since = now()
        self._autoconnect = True
        # Start on a saved network if one is in range, as a Pi would after booting.
        for ssid in self._saved:
            if ssid in self.networks and self.networks[ssid].up:
                self.mode, self.current = "client", ssid
                break

    # -- what the simulator's controls change ------------------------------------------

    def set_router(self, ssid: str, up: bool) -> None:
        with self._lock:
            if ssid not in self.networks:
                raise KeyError(ssid)
            self.networks[ssid].up = up
            self._update()

    @property
    def online(self) -> bool:
        with self._lock:
            self._update()
            return self.mode == "client"

    def _update(self) -> None:
        """Notice routers going away, and rejoin saved networks like NetworkManager does."""
        if self.mode == "client" and not self.networks[self.current].up:
            self.mode, self.current = "down", None
            self._down_since = self.now()
        if self.mode == "down" and self._autoconnect and self.now() - self._down_since >= self.autoconnect_s:
            candidates = [
                n for ssid, n in self.networks.items() if ssid in self._saved and n.up and self._saved[ssid] == (n.password or "")
            ]
            if candidates:
                best = max(candidates, key=lambda n: n.signal)
                self.mode, self.current = "client", best.ssid

    def _ip(self) -> str:
        return f"192.168.1.{40 + zlib.crc32(self.device_id.encode()) % 150}"

    # -- WifiBackend ----------------------------------------------------------------------

    def link(self) -> Link:
        with self._lock:
            self._update()
            if self.mode == "client":
                return Link("client", ssid=self.current, ip=self._ip(), signal=self.networks[self.current].signal)
            if self.mode == "hotspot":
                return Link("hotspot", ip=self.portal_address.split(":")[0])
            return Link("down")

    def scan(self, rescan: bool = True) -> list[WifiNetwork]:
        with self._lock:
            if self.mode == "hotspot" and rescan:
                raise WifiError("can't scan while the setup hotspot is on")
            found = [n.visible() for n in self.networks.values() if n.up]
        return sorted(found, key=lambda n: -n.signal)

    def saved(self) -> list[SavedNetwork]:
        with self._lock:
            return [SavedNetwork(name=ssid, ssid=ssid) for ssid in self._saved]

    def connect(self, ssid: str, password: str, *, hidden: bool, timeout_s: float) -> None:
        with self._lock:
            self.mode, self.current, self._autoconnect = "down", None, False
            self._down_since = self.now()
        self.sleep(self.connect_s)
        with self._lock:
            self._autoconnect = True
            network = self.networks.get(ssid)
            if network is None or not network.up:
                raise WifiError("Couldn't find that network. Perch only sees 2.4 GHz networks, and it may be out of range.")
            if network.password and password != network.password:
                raise WifiError("The password was wrong.")
            self._saved[ssid] = password if network.password else ""
            self.mode, self.current = "client", ssid

    def forget(self, ssid: str) -> None:
        with self._lock:
            if ssid not in self._saved:
                raise WifiError("That network isn't saved.")
            del self._saved[ssid]
            if self.current == ssid:
                self.mode, self.current = "down", None
                self._down_since = self.now()

    def reconnect(self) -> None:
        with self._lock:
            self._autoconnect = True

    def start_hotspot(self, ssid: str, password: str) -> None:
        with self._lock:
            self.mode, self.current, self.hotspot_ssid = "hotspot", None, ssid

    def stop_hotspot(self) -> None:
        with self._lock:
            if self.mode == "hotspot":
                self.mode, self.hotspot_ssid = "down", None
                self._down_since = self.now()

    def hotspot_suffix(self) -> str:
        return f"{zlib.crc32(self.device_id.encode()) & 0xFFFF:04X}"

    def is_hotspot_client(self, ip: str) -> bool:
        return True  # in the simulator, your browser plays the phone on the hotspot

    def dashboard_url(self) -> str:
        return f"http://{self.portal_address}"
