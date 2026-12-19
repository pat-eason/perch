"""What the Wi-Fi watchdog needs from the device's Wi-Fi, whatever is underneath.

Two backends implement it: `NmWifi` drives NetworkManager on the Pi, and `SimWifi`
pretends, for `perch sim` and the tests.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class WifiError(Exception):
    """A Wi-Fi operation failed. The message is meant for people."""


@dataclass(frozen=True)
class WifiNetwork:
    """A network seen in a scan."""

    ssid: str
    signal: int  # 0-100, as NetworkManager reports it
    security: str = ""  # e.g. "WPA2"; empty for an open network

    @property
    def is_open(self) -> bool:
        return not self.security


@dataclass(frozen=True)
class SavedNetwork:
    """A network Perch has the password for and joins on its own."""

    name: str  # the profile's name, which can differ from the SSID (e.g. "preconfigured")
    ssid: str


@dataclass(frozen=True)
class Link:
    """What the Wi-Fi radio is doing right now."""

    mode: str  # "client" (joined a network), "hotspot" (setup hotspot on) or "down"
    ssid: str | None = None
    ip: str | None = None
    signal: int | None = None


class WifiBackend(Protocol):
    #: Where phones on the setup hotspot reach the dashboard, e.g. "10.42.0.1".
    portal_address: str

    def link(self) -> Link: ...

    def scan(self, rescan: bool = True) -> list[WifiNetwork]:
        """Networks in range, strongest first. May raise WifiError while the hotspot is on."""
        ...

    def saved(self) -> list[SavedNetwork]: ...

    def connect(self, ssid: str, password: str, *, hidden: bool, timeout_s: float) -> None:
        """Join a network and save it. Raises WifiError, leaving nothing new saved."""
        ...

    def forget(self, ssid: str) -> None: ...

    def reconnect(self) -> None:
        """Go back to joining saved networks on its own. Doesn't wait."""
        ...

    def start_hotspot(self, ssid: str, password: str) -> None: ...

    def stop_hotspot(self) -> None: ...

    def hotspot_suffix(self) -> str:
        """Four characters that tell this Perch's hotspot apart from another's."""
        ...

    def is_hotspot_client(self, ip: str) -> bool:
        """Whether a request from this address came over the setup hotspot."""
        ...

    def dashboard_url(self) -> str:
        """Where to find the dashboard once Perch is on the home network."""
        ...
