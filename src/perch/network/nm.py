"""Wi-Fi on the Pi, through NetworkManager's command-line tool, `nmcli`.

Raspberry Pi OS (Bookworm and later) uses NetworkManager. The dashboard runs as the
`perch` user, so a polkit rule (deploy/polkit/50-perch.rules) lets that user manage
networks without root.

The setup hotspot is an ordinary NetworkManager connection, "perch-setup", in access-point
mode with `ipv4.method shared`: NetworkManager then runs DHCP and DNS for phones that join.
A dnsmasq setting (deploy/NetworkManager/dnsmasq-shared.d/perch-captive.conf) answers every
DNS name with the hotspot's address, so phones' "is there internet?" checks reach the
dashboard, which sends them to the Wi-Fi page. That's what makes the page open by itself.

Not yet run on hardware.
"""

from __future__ import annotations

import ipaddress
import logging
import os
import re
import socket
import subprocess
import zlib
from pathlib import Path
from typing import Callable

from .base import Link, SavedNetwork, WifiError, WifiNetwork

log = logging.getLogger(__name__)

HOTSPOT_CONNECTION = "perch-setup"
HOTSPOT_ADDRESS = "10.42.0.1"
HOTSPOT_SUBNET = ipaddress.ip_network("10.42.0.0/24")

Runner = Callable[[list[str], float], str]


def run_command(args: list[str], timeout: float) -> str:
    """Run a command and return its output. Raises WifiError with nmcli's own message."""
    try:
        out = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ, "LC_ALL": "C"},
        )
    except subprocess.TimeoutExpired as exc:
        raise WifiError(f"{args[0]} didn't answer within {timeout:.0f} s") from exc
    except OSError as exc:
        raise WifiError(f"Couldn't run {args[0]}: {exc}") from exc
    if out.returncode != 0:
        message = (out.stderr or out.stdout).strip().removeprefix("Error: ")
        raise WifiError(message or f"{args[0]} failed with code {out.returncode}")
    return out.stdout


def split_terse(line: str) -> list[str]:
    """Split one line of `nmcli -t` output. Values escape ':' and '\\' with a backslash."""
    fields, current, escaped = [], [], False
    for ch in line:
        if escaped:
            current.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == ":":
            fields.append("".join(current))
            current = []
        else:
            current.append(ch)
    fields.append("".join(current))
    return fields


def friendly_error(message: str) -> str:
    """Turn nmcli's errors into something to show on the setup page."""
    lower = message.lower()
    if "secrets were required" in lower or "802.1x supplicant" in lower or "psk" in lower:
        return "The password was wrong."
    if "no network with ssid" in lower:
        return "Couldn't find that network. Perch only sees 2.4 GHz networks, and it may be out of range."
    if "timeout" in lower or "didn't answer" in lower:
        return "It took too long to connect. The signal may be too weak where Perch is."
    return message


class NmWifi:
    portal_address = HOTSPOT_ADDRESS

    def __init__(self, interface: str = "wlan0", run: Runner = run_command):
        self.interface = interface
        self._run = run

    def _nmcli(self, *args: str, timeout: float = 30) -> str:
        return self._run(["nmcli", *args], timeout)

    # -- state ----------------------------------------------------------------------

    def link(self) -> Link:
        try:
            out = self._nmcli(
                "-t", "-f", "GENERAL.STATE,GENERAL.CONNECTION,IP4.ADDRESS", "device", "show", self.interface
            )
        except WifiError as exc:
            log.warning("Couldn't read the Wi-Fi state: %s", exc)
            return Link("down")
        info: dict[str, str] = {}
        for line in out.splitlines():
            key, _, value = line.partition(":")
            info.setdefault(key.split("[")[0], value.replace("\\:", ":"))
        if not info.get("GENERAL.STATE", "").startswith("100"):
            return Link("down")
        connection = info.get("GENERAL.CONNECTION", "")
        ip = info.get("IP4.ADDRESS", "").split("/")[0] or None
        if connection == HOTSPOT_CONNECTION:
            return Link("hotspot", ip=ip)
        ssid, signal = connection, None
        for network, in_use in self._scan_lines(rescan=False):
            if in_use:
                ssid, signal = network.ssid, network.signal
                break
        return Link("client", ssid=ssid, ip=ip, signal=signal)

    def scan(self, rescan: bool = True) -> list[WifiNetwork]:
        best: dict[str, WifiNetwork] = {}
        for network, _ in self._scan_lines(rescan=rescan):
            if network.ssid and (network.ssid not in best or network.signal > best[network.ssid].signal):
                best[network.ssid] = network
        return sorted(best.values(), key=lambda n: -n.signal)

    def _scan_lines(self, rescan: bool) -> list[tuple[WifiNetwork, bool]]:
        out = self._nmcli(
            "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY",
            "device", "wifi", "list", "ifname", self.interface, "--rescan", "yes" if rescan else "no",
        )  # fmt: skip
        found = []
        for line in out.splitlines():
            fields = split_terse(line)
            if len(fields) < 4:
                continue
            in_use, ssid, signal, security = fields[:4]
            try:
                strength = int(signal)
            except ValueError:
                strength = 0
            security = "" if security.strip() in ("", "--") else security.strip()
            found.append((WifiNetwork(ssid, strength, security), in_use.strip() == "*"))
        return found

    def saved(self) -> list[SavedNetwork]:
        out = self._nmcli("-t", "-f", "UUID,TYPE,NAME", "connection", "show")
        networks = []
        for line in out.splitlines():
            fields = split_terse(line)
            if len(fields) < 3 or fields[1] != "802-11-wireless" or fields[2] == HOTSPOT_CONNECTION:
                continue
            uuid, name = fields[0], fields[2]
            detail = self._nmcli("-g", "802-11-wireless.ssid,802-11-wireless.mode", "connection", "show", "uuid", uuid)
            values = detail.splitlines() + ["", ""]
            if values[1].strip() == "ap":
                continue
            networks.append(SavedNetwork(name=name, ssid=values[0].strip() or name))
        return networks

    def _profiles_for(self, ssid: str) -> set[str]:
        """UUIDs of saved profiles for an SSID."""
        out = self._nmcli("-t", "-f", "UUID,TYPE,NAME", "connection", "show")
        uuids = set()
        for line in out.splitlines():
            fields = split_terse(line)
            if len(fields) >= 3 and fields[1] == "802-11-wireless" and fields[2] != HOTSPOT_CONNECTION:
                if self._nmcli("-g", "802-11-wireless.ssid", "connection", "show", "uuid", fields[0]).strip() == ssid:
                    uuids.add(fields[0])
        return uuids

    # -- changes ----------------------------------------------------------------------

    def connect(self, ssid: str, password: str, *, hidden: bool, timeout_s: float) -> None:
        # A new profile, so a wrong password can't spoil a saved one that works. Older
        # profiles for the same network are removed only once the new one has connected.
        before = self._profiles_for(ssid)
        security = ""
        try:
            security = next((n.security for n, _ in self._scan_lines(rescan=True) if n.ssid == ssid), "")
        except WifiError as exc:
            log.info("Scan before joining failed: %s", exc)
        args = ["connection", "add", "type", "wifi", "ifname", self.interface, "con-name", ssid, "ssid", ssid]
        if hidden:
            args += ["802-11-wireless.hidden", "yes"]
        if password:
            wpa3_only = "WPA3" in security and not any(v in security for v in ("WPA1", "WPA2"))
            # The password goes on nmcli's command line, as raspi-config does. Other local
            # users could see it in the process list for a moment; the Pi has none.
            args += ["wifi-sec.key-mgmt", "sae" if wpa3_only else "wpa-psk", "wifi-sec.psk", password]
        elif security:
            raise WifiError("That network needs a password.")
        try:
            added = self._nmcli(*args)
        except WifiError as exc:
            raise WifiError(friendly_error(str(exc))) from exc
        match = re.search(r"\(([0-9a-fA-F-]{36})\)", added)
        if not match:
            raise WifiError(f"Unexpected answer from NetworkManager: {added.strip()}")
        uuid = match.group(1)
        try:
            self._nmcli("--wait", str(int(timeout_s)), "connection", "up", "uuid", uuid, timeout=timeout_s + 15)
        except WifiError as exc:
            self._delete(uuid)
            raise WifiError(friendly_error(str(exc))) from exc
        for old in before:
            self._delete(old)

    def _delete(self, uuid: str) -> None:
        try:
            self._nmcli("connection", "delete", "uuid", uuid)
        except WifiError as exc:
            log.warning("Couldn't delete connection %s: %s", uuid, exc)

    def forget(self, ssid: str) -> None:
        uuids = self._profiles_for(ssid)
        if not uuids:
            raise WifiError("That network isn't saved.")
        for uuid in uuids:
            self._nmcli("connection", "delete", "uuid", uuid)

    def reconnect(self) -> None:
        try:
            self._nmcli("device", "set", self.interface, "autoconnect", "yes")
        except WifiError as exc:
            log.warning("Couldn't turn Wi-Fi autoconnect back on: %s", exc)

    def start_hotspot(self, ssid: str, password: str) -> None:
        try:
            self._nmcli("connection", "delete", "id", HOTSPOT_CONNECTION)
        except WifiError:
            pass  # it wasn't there
        self._nmcli(
            "connection", "add", "type", "wifi", "ifname", self.interface,
            "con-name", HOTSPOT_CONNECTION, "autoconnect", "no", "ssid", ssid,
            "802-11-wireless.mode", "ap", "802-11-wireless.band", "bg", "802-11-wireless.channel", "6",
            "ipv4.method", "shared", "ipv4.addresses", f"{HOTSPOT_ADDRESS}/24", "ipv6.method", "disabled",
            "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.proto", "rsn",
            "wifi-sec.pairwise", "ccmp", "wifi-sec.group", "ccmp",
            # The Pi's Wi-Fi firmware doesn't do protected management frames as an access
            # point; leaving it on stops some phones from joining.
            "wifi-sec.pmf", "disable",
            "wifi-sec.psk", password,
        )  # fmt: skip
        self._nmcli("--wait", "20", "connection", "up", "id", HOTSPOT_CONNECTION, timeout=35)

    def stop_hotspot(self) -> None:
        try:
            self._nmcli("connection", "down", "id", HOTSPOT_CONNECTION)
        except WifiError as exc:
            if "not an active connection" not in str(exc).lower():
                raise

    # -- identity ---------------------------------------------------------------------

    def hotspot_suffix(self) -> str:
        try:
            mac = Path(f"/sys/class/net/{self.interface}/address").read_text().strip()
            return mac.replace(":", "")[-4:].upper()
        except OSError:
            return f"{zlib.crc32(socket.gethostname().encode()) & 0xFFFF:04X}"

    def is_hotspot_client(self, ip: str) -> bool:
        try:
            address = ipaddress.ip_address(ip)
        except ValueError:
            return False
        return address in HOTSPOT_SUBNET and str(address) != HOTSPOT_ADDRESS

    def dashboard_url(self) -> str:
        return f"http://{socket.gethostname().split('.')[0]}.local"
