"""Clip naming, on-disk layout, and the `clips` table.

Each clip lives in its own folder, named after its timestamp:

    <data dir>/clips/20261219_081502-081531/
        clip.mp4     H.264 video
        thumb.jpg    thumbnail for the dashboard
        meta.json    times, motion score, camera settings

Clips are written into `<data dir>/incoming/<random id>/` first and moved into
`clips/` in one rename once they're complete, so other services never see a partial clip.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import sqlite3
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

log = logging.getLogger(__name__)

NAME_RE = re.compile(r"^\d{8}_\d{6}-\d{6}(?:_\d+)?$")
CLIP_FILE = "clip.mp4"
THUMB_FILE = "thumb.jpg"
META_FILE = "meta.json"
CLIP_FILES = (CLIP_FILE, THUMB_FILE, META_FILE)
CONTENT_TYPES = {CLIP_FILE: "video/mp4", THUMB_FILE: "image/jpeg", META_FILE: "application/json"}


def clip_name(start: datetime, end: datetime) -> str:
    """`YYYYMMDD_HHMMSS-HHMMSS`: the start date and time, then the end time.

    A clip that crosses midnight keeps its start date, so its end time is earlier than
    its start time, e.g. `20261219_235950-000012`.
    """
    return f"{start:%Y%m%d_%H%M%S}-{end:%H%M%S}"


def is_valid_name(name: str) -> bool:
    return bool(NAME_RE.match(name))


def choose_name(base: str, taken: Callable[[str], bool]) -> str:
    """`base`, or `base_2`, `base_3`... when taken (e.g. the repeated hour when daylight saving ends)."""
    if not taken(base):
        return base
    n = 2
    while taken(f"{base}_{n}"):
        n += 1
    return f"{base}_{n}"


class Storage:
    """The clip folders under a data directory."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.clips_dir = self.root / "clips"
        self.incoming_dir = self.root / "incoming"

    def ensure(self) -> None:
        self.clips_dir.mkdir(parents=True, exist_ok=True)
        self.incoming_dir.mkdir(parents=True, exist_ok=True)

    def new_incoming(self) -> Path:
        path = self.incoming_dir / uuid.uuid4().hex
        path.mkdir(parents=True)
        return path

    def clip_dir(self, name: str) -> Path:
        if not is_valid_name(name):
            raise ValueError(f"Not a clip name: {name!r}")
        return self.clips_dir / name

    def has_local(self, name: str) -> bool:
        return (self.clip_dir(name) / CLIP_FILE).exists()

    def finalize(self, incoming: Path, name: str) -> Path:
        dest = self.clip_dir(name)
        incoming.rename(dest)
        return dest

    def remove_local(self, name: str) -> None:
        shutil.rmtree(self.clip_dir(name), ignore_errors=True)

    def clear_incoming(self) -> int:
        """Delete unfinished clips left by a crash or power cut. Their MP4s can't be played."""
        count = 0
        if self.incoming_dir.exists():
            for path in self.incoming_dir.iterdir():
                if path.is_dir():
                    shutil.rmtree(path, ignore_errors=True)
                else:
                    path.unlink(missing_ok=True)
                count += 1
        return count

    def disk_usage(self) -> tuple[int, int]:
        """(free bytes, total bytes) on the filesystem holding the clips."""
        usage = shutil.disk_usage(self.root)
        return usage.free, usage.total


@dataclass
class NewClip:
    name: str
    started_at: float
    ended_at: float
    size_bytes: int
    motion_score: float
    time_synced: bool | None


def insert_clip(conn: sqlite3.Connection, clip: NewClip) -> int:
    cur = conn.execute(
        "INSERT INTO clips (name, started_at, ended_at, duration_s, size_bytes, motion_score,"
        " time_synced, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            clip.name,
            clip.started_at,
            clip.ended_at,
            max(clip.ended_at - clip.started_at, 0.0),
            clip.size_bytes,
            clip.motion_score,
            None if clip.time_synced is None else int(clip.time_synced),
            time.time(),
        ),
    )
    return int(cur.lastrowid)


def name_taken(conn: sqlite3.Connection, storage: Storage, name: str) -> bool:
    if storage.clip_dir(name).exists():
        return True
    return conn.execute("SELECT 1 FROM clips WHERE name = ?", (name,)).fetchone() is not None


def get_clip(conn: sqlite3.Connection, name: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM clips WHERE name = ?", (name,)).fetchone()


def _range_clause(start: float | None, end: float | None) -> tuple[str, list[float]]:
    clauses, params = [], []
    if start is not None:
        clauses.append("started_at >= ?")
        params.append(start)
    if end is not None:
        clauses.append("started_at < ?")
        params.append(end)
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params


def list_clips(
    conn: sqlite3.Connection,
    *,
    start: float | None = None,
    end: float | None = None,
    limit: int = 48,
    offset: int = 0,
) -> list[sqlite3.Row]:
    where, params = _range_clause(start, end)
    return conn.execute(
        f"SELECT * FROM clips{where} ORDER BY started_at DESC LIMIT ? OFFSET ?",
        (*params, limit, offset),
    ).fetchall()


def count_clips(conn: sqlite3.Connection, *, start: float | None = None, end: float | None = None) -> int:
    where, params = _range_clause(start, end)
    return conn.execute(f"SELECT COUNT(*) FROM clips{where}", params).fetchone()[0]


def delete_clip(conn: sqlite3.Connection, storage: Storage, name: str) -> bool:
    """Delete a clip's files on the device and its row. Returns False if there was no such clip."""
    storage.remove_local(name)
    cur = conn.execute("DELETE FROM clips WHERE name = ?", (name,))
    return cur.rowcount > 0


def reconcile(conn: sqlite3.Connection, storage: Storage) -> tuple[int, int]:
    """Tidy up after a crash or power cut.

    Clip folders that made it into `clips/` but not into the database are added back from
    their meta.json. Unfinished clips in `incoming/` are deleted.
    Returns (clips added back, unfinished clips deleted).
    """
    storage.ensure()
    removed = storage.clear_incoming()
    imported = 0
    for path in sorted(storage.clips_dir.iterdir()):
        if not path.is_dir() or not is_valid_name(path.name):
            continue
        if get_clip(conn, path.name) is not None:
            continue
        try:
            meta = json.loads((path / META_FILE).read_text())
            video = path / CLIP_FILE
            insert_clip(
                conn,
                NewClip(
                    name=path.name,
                    started_at=float(meta["started_ts"]),
                    ended_at=float(meta["ended_ts"]),
                    size_bytes=video.stat().st_size,
                    motion_score=float(meta.get("motion_score", 0.0)),
                    time_synced=meta.get("time_synced"),
                ),
            )
            imported += 1
        except (OSError, ValueError, KeyError) as exc:
            log.warning("Couldn't add back clip folder %s: %s", path.name, exc)
    if imported or removed:
        log.info("Recovered %d clip(s); removed %d unfinished clip(s)", imported, removed)
    return imported, removed
