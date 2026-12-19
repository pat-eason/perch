"""Readings about the device itself. Each returns None where it isn't available (e.g. on a Mac)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

IS_LINUX = sys.platform.startswith("linux")

# Bits reported by `vcgencmd get_throttled` on a Raspberry Pi.
THROTTLE_FLAGS = {
    0: "Undervoltage now",
    1: "CPU frequency capped now",
    2: "Throttled now",
    3: "Soft temperature limit now",
    16: "Undervoltage has occurred",
    17: "Frequency capping has occurred",
    18: "Throttling has occurred",
    19: "Soft temperature limit has occurred",
}


def clock_synced() -> bool | None:
    """Whether the system clock has been set from the network. None if unknown."""
    if not IS_LINUX:
        return None
    if Path("/run/systemd/timesync/synchronized").exists():
        return True
    try:
        out = subprocess.run(
            ["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    value = out.stdout.strip()
    return {"yes": True, "no": False}.get(value)


def cpu_temp_c() -> float | None:
    try:
        return int(Path("/sys/class/thermal/thermal_zone0/temp").read_text().strip()) / 1000
    except (OSError, ValueError):
        return None


def load_1m() -> float | None:
    try:
        return os.getloadavg()[0]
    except OSError:
        return None


def memory_mb() -> tuple[float, float] | None:
    """(used MB, total MB)."""
    try:
        info = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, rest = line.partition(":")
            info[key] = int(rest.split()[0])  # kB
        total = info["MemTotal"]
        available = info.get("MemAvailable", info.get("MemFree", 0))
        return (total - available) / 1024, total / 1024
    except (OSError, ValueError, KeyError):
        return None


def uptime_s() -> float | None:
    try:
        return float(Path("/proc/uptime").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def throttled() -> int | None:
    """Raw `vcgencmd get_throttled` flags (Raspberry Pi only)."""
    if not shutil.which("vcgencmd"):
        return None
    try:
        out = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=2)
        return int(out.stdout.strip().split("=")[1], 16)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def describe_throttled(flags: int | None) -> list[str]:
    if not flags:
        return []
    return [label for bit, label in THROTTLE_FLAGS.items() if flags & (1 << bit)]


def wifi() -> dict[str, object] | None:
    """{'interface', 'signal_dbm', 'ssid'} for the first wireless interface."""
    try:
        lines = Path("/proc/net/wireless").read_text().splitlines()[2:]
    except OSError:
        return None
    for line in lines:
        iface, _, rest = line.partition(":")
        parts = rest.split()
        if len(parts) < 3:
            continue
        try:
            signal = float(parts[2].rstrip("."))
        except ValueError:
            signal = None
        ssid = None
        if shutil.which("iwgetid"):
            try:
                out = subprocess.run(["iwgetid", "-r", iface.strip()], capture_output=True, text=True, timeout=2)
                ssid = out.stdout.strip() or None
            except (OSError, subprocess.SubprocessError):
                pass
        return {"interface": iface.strip(), "signal_dbm": signal, "ssid": ssid}
    return None


def set_clock(ts: float) -> None:
    """Set the system clock. Needs root or CAP_SYS_TIME (the dashboard's systemd unit grants it).

    The time server corrects it later anyway, once the Pi is online.
    """
    time.clock_settime(time.CLOCK_REALTIME, ts)
