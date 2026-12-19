"""SQLite storage shared by all Perch services.

Each service opens its own connection. WAL mode lets the dashboard read while capture
and the uploader write. Schema changes are numbered migrations tracked in
`PRAGMA user_version`.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

DB_FILE = "perch.db"

# Each entry is one schema version: a list of statements. Append new versions; never edit old ones.
MIGRATIONS: list[list[str]] = [
    [
        """
        CREATE TABLE clips (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            started_at REAL NOT NULL,            -- Unix seconds, first frame (including pre-roll)
            ended_at REAL NOT NULL,              -- Unix seconds, last frame
            duration_s REAL NOT NULL,
            size_bytes INTEGER NOT NULL DEFAULT 0,
            motion_score REAL NOT NULL DEFAULT 0, -- peak fraction of the motion region that changed
            time_synced INTEGER,                 -- 1 / 0, or NULL when unknown
            upload_status TEXT NOT NULL DEFAULT 'pending',  -- pending | uploaded
            upload_attempts INTEGER NOT NULL DEFAULT 0,
            upload_error TEXT,
            next_upload_at REAL NOT NULL DEFAULT 0,
            uploaded_at REAL,
            remote_prefix TEXT,                  -- object key prefix in Spaces, set on upload
            id_status TEXT NOT NULL DEFAULT 'pending',      -- pending | done | skipped
            top_species TEXT,
            top_confidence REAL,
            local_deleted_at REAL,               -- set when retention removed the files on the device
            created_at REAL NOT NULL
        )
        """,
        "CREATE INDEX clips_started ON clips(started_at)",
        "CREATE INDEX clips_upload ON clips(upload_status, next_upload_at)",
        """
        CREATE TABLE detections (
            id INTEGER PRIMARY KEY,
            clip_id INTEGER NOT NULL REFERENCES clips(id) ON DELETE CASCADE,
            species_code TEXT,
            common_name TEXT NOT NULL,
            confidence REAL NOT NULL,
            frames_seen INTEGER NOT NULL DEFAULT 0,
            source TEXT NOT NULL DEFAULT 'model',  -- model | user
            created_at REAL NOT NULL
        )
        """,
        "CREATE INDEX detections_clip ON detections(clip_id)",
        """
        CREATE TABLE metrics (
            ts REAL PRIMARY KEY,
            cpu_temp_c REAL,
            load_1m REAL,
            mem_used_mb REAL,
            disk_free_mb REAL,
            wifi_rssi_dbm REAL,
            throttled_flags INTEGER,
            box_temp_c REAL,
            box_humidity REAL,
            battery_v REAL,
            charge_a REAL,
            load_a REAL,
            solar_w REAL,
            power_mode TEXT
        )
        """,
        """
        CREATE TABLE config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,                 -- JSON
            updated_at REAL NOT NULL
        )
        """,
        """
        CREATE TABLE users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            must_change_password INTEGER NOT NULL DEFAULT 0,
            updated_at REAL NOT NULL
        )
        """,
    ],
]


def db_path(data_dir: Path) -> Path:
    return Path(data_dir) / DB_FILE


def connect(path: Path, *, migrate: bool = True) -> sqlite3.Connection:
    """Open the database. Statements autocommit; use `transaction()` to group writes."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 15000")
    conn.execute("PRAGMA foreign_keys = ON")
    if migrate:
        conn.execute("PRAGMA journal_mode = WAL")
        _migrate(conn)
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def _migrate(conn: sqlite3.Connection) -> None:
    with transaction(conn):
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        for statements in MIGRATIONS[version:]:
            for statement in statements:
                conn.execute(statement)
        if version < len(MIGRATIONS):
            conn.execute(f"PRAGMA user_version = {len(MIGRATIONS)}")
