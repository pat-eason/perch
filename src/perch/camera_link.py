"""How the dashboard and the capture service talk about the camera.

The camera belongs to perch-capture, so perch-web can't take pictures itself. Instead:

- **Live view:** while someone has the dashboard's Camera page open, perch-web keeps
  touching a request file, and the capture service writes `preview.jpg` about once a
  second. Nobody looking, no previews: that spares the SD card.
- **Settings:** the dashboard saves focus and motion settings to the database as usual.
  The capture service checks a fingerprint of the `config` table every couple of seconds
  and applies the changes between clips, so no restart is needed.
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

PREVIEW_FILE = "preview.jpg"
PREVIEW_REQUEST_FILE = "preview-request"
PREVIEW_WANTED_S = 15.0  # keep writing previews this long after the page last asked
PREVIEW_EVERY_S = 1.0  # how often the capture service writes one
PREVIEW_FRESH_S = 10.0  # the dashboard only serves a preview this new
SETTINGS_CHECK_S = 2.0  # how often the capture service looks for changed settings


def request_preview(data_dir: Path, now: float | None = None) -> None:
    """Ask the capture service for live previews for the next PREVIEW_WANTED_S seconds."""
    (Path(data_dir) / PREVIEW_REQUEST_FILE).write_text(f"{time.time() if now is None else now:.3f}\n")


def preview_wanted(data_dir: Path, now: float) -> bool:
    try:
        asked = float((Path(data_dir) / PREVIEW_REQUEST_FILE).read_text())
    except (OSError, ValueError):
        return False
    return -PREVIEW_WANTED_S < now - asked < PREVIEW_WANTED_S


def settings_fingerprint(conn: sqlite3.Connection) -> tuple[int, float, float]:
    """Changes whenever a setting is saved: save_settings stamps updated_at.

    The sum as well as the latest time, so a save still shows up if the clock stepped back.
    """
    row = conn.execute("SELECT COUNT(*), TOTAL(updated_at), COALESCE(MAX(updated_at), 0) FROM config").fetchone()
    return int(row[0]), float(row[1]), float(row[2])
