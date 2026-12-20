"""Perch settings.

Defaults live here in code. Anything changed later (from the dashboard, or with
`perch set`) is stored in the database's `config` table and overrides the default.
"""

from __future__ import annotations

import json
import logging
import os
import socket
import sqlite3
import time
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime, tzinfo
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .db import transaction

log = logging.getLogger(__name__)

DEFAULT_DATA_DIR = Path("/var/lib/perch")
SECRET_FIELDS = frozenset({"spaces_secret", "hotspot_password"})

# Every other setting applies without a restart: perch-capture checks for changes every few
# seconds and applies them between clips, the uploader reloads them on each pass, and perch-web
# and its Wi-Fi watchdog read them as they go. These are read only when a service starts.
CAPTURE_RESTART_FIELDS = (
    "video_width",
    "video_height",
    "framerate",
    "bitrate",
    "motion_width",
    "motion_height",
    "motion_fps",
    "pre_roll_s",
)
WEB_RESTART_FIELDS = ("setup_button_gpio", "status_led_gpio")


def default_data_dir() -> Path:
    return Path(os.environ.get("PERCH_DATA_DIR") or DEFAULT_DATA_DIR)


def _hostname() -> str:
    return socket.gethostname().split(".")[0] or "perch"


@dataclass
class Settings:
    # Identity and time
    device_id: str = field(default_factory=_hostname)
    timezone: str = ""  # IANA name such as "America/Chicago"; empty means the system's time zone

    # Camera, Raspberry Pi backend (all but the focus need a capture restart)
    video_width: int = 1920
    video_height: int = 1080
    framerate: int = 30
    bitrate: int = 5_000_000
    lens_position: float | None = None  # dioptres, 1 / distance in metres; None = continuous autofocus

    # Motion detection
    motion_width: int = 320
    motion_height: int = 180
    motion_fps: float = 10.0
    motion_pixel_threshold: int = 25  # how much (0-255) a pixel must change to count as moving
    motion_area_threshold: float = 0.01  # fraction of the region that must change
    motion_max_area: float = 0.6  # more than this changing at once is a lighting change, not a bird
    motion_trigger_frames: int = 3  # consecutive moving frames needed to start a clip
    motion_region: list[float] | None = None  # [x, y, width, height] as fractions of the frame

    # Clips
    pre_roll_s: float = 3.0
    post_roll_s: float = 5.0
    min_motion_s: float = 0.5  # clips with less motion than this are discarded
    max_clip_s: float = 60.0

    # Retention on the device
    retention_days: float = 14.0
    min_free_fraction: float = 0.15
    emergency_free_fraction: float = 0.05

    # DigitalOcean Spaces (S3-compatible)
    spaces_endpoint: str = ""  # e.g. https://nyc3.digitaloceanspaces.com
    spaces_region: str = ""  # e.g. nyc3
    spaces_bucket: str = ""
    spaces_key: str = ""
    spaces_secret: str = ""

    # Wi-Fi setup mode (see perch.network)
    setup_after_s: float = 90.0  # offline this long, and the setup hotspot starts
    setup_timeout_s: float = 900.0  # an idle setup hotspot closes after this, and Perch retries Wi-Fi
    hotspot_password: str = "perchsetup"  # WPA2 password for the Perch-Setup-XXXX hotspot
    setup_button_gpio: int | None = 27  # BCM pin of the setup button (hold 5 s); None if there's no button
    status_led_gpio: int | None = 22  # BCM pin of the ACT status light (see perch.status_light); None if there's none

    def tz(self) -> tzinfo | None:
        return ZoneInfo(self.timezone) if self.timezone else None

    def local_time(self, ts: float) -> datetime:
        """An aware datetime for a Unix timestamp, in the configured time zone."""
        tz = self.tz()
        return datetime.fromtimestamp(ts, tz) if tz else datetime.fromtimestamp(ts).astimezone()

    def local_midnight(self, year: int, month: int, day: int) -> float:
        """Unix timestamp of local midnight on a date."""
        tz = self.tz()
        if tz:
            return datetime(year, month, day, tzinfo=tz).timestamp()
        return datetime(year, month, day).timestamp()

    def spaces_configured(self) -> bool:
        return all((self.spaces_endpoint, self.spaces_bucket, self.spaces_key, self.spaces_secret))

    def public_dict(self) -> dict[str, Any]:
        """Settings with secrets masked, for display."""
        data = asdict(self)
        for name in SECRET_FIELDS:
            if data[name]:
                data[name] = "********"
        return data


_FIELD_TYPES: dict[str, str] = {f.name: str(f.type) for f in fields(Settings)}


def setting_names() -> list[str]:
    return list(_FIELD_TYPES)


def coerce(name: str, value: Any) -> Any:
    """Check a value for a setting, converting where it's safe. Raises ValueError."""
    if name not in _FIELD_TYPES:
        raise ValueError(f"Unknown setting: {name}")
    kind = _FIELD_TYPES[name]
    optional = kind.endswith("| None")
    base = kind.removesuffix("| None").strip()
    if value is None:
        if optional:
            return None
        raise ValueError(f"{name} can't be empty")
    if base == "str":
        if not isinstance(value, str):
            raise ValueError(f"{name} must be text")
        if name == "timezone" and value:
            try:
                ZoneInfo(value)
            except (ZoneInfoNotFoundError, ValueError) as exc:
                raise ValueError(f"Unknown time zone: {value}") from exc
        if name == "hotspot_password" and not (8 <= len(value) <= 63 and value.isascii()):
            raise ValueError("The hotspot password must be 8 to 63 plain characters (a WPA2 rule)")
        return value
    if base == "int":
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be a whole number")
        return value
    if base == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a number")
        return float(value)
    if base == "list[float]":
        if (
            not isinstance(value, list)
            or len(value) != 4
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)
        ):
            raise ValueError(f"{name} must be four numbers: [x, y, width, height]")
        x, y, w, h = (float(v) for v in value)
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 - x and 0 < h <= 1 - y):
            raise ValueError(f"{name} must fit inside the frame (fractions from 0 to 1)")
        return [x, y, w, h]
    raise ValueError(f"Unsupported setting type for {name}: {kind}")


def parse_cli_value(name: str, raw: str) -> Any:
    """Turn command-line text into a setting value: plain text for text settings, JSON otherwise."""
    if name not in _FIELD_TYPES:
        raise ValueError(f"Unknown setting: {name}")
    if _FIELD_TYPES[name].startswith("str"):
        return coerce(name, raw)
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Couldn't read {raw!r} as a value for {name}") from exc
    return coerce(name, value)


def load_settings(conn: sqlite3.Connection) -> Settings:
    settings = Settings()
    for row in conn.execute("SELECT key, value FROM config"):
        key = row["key"]
        if key not in _FIELD_TYPES:
            continue
        try:
            setattr(settings, key, coerce(key, json.loads(row["value"])))
        except ValueError as exc:
            log.warning("Ignoring stored setting %s: %s", key, exc)
    return settings


def save_settings(conn: sqlite3.Connection, changes: dict[str, Any]) -> None:
    clean = {key: coerce(key, value) for key, value in changes.items()}
    now = time.time()
    with transaction(conn):
        for key, value in clean.items():
            conn.execute(
                "INSERT INTO config (key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                (key, json.dumps(value), now),
            )
