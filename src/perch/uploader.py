"""The uploader service: send finished clips to Spaces, and keep the device's disk from filling.

A failed upload retries with growing delays. Being offline is different: when Spaces
can't be reached at all (no Wi-Fi, or Perch is in setup mode), nothing counts against
the clips, and the uploader checks again every 30 seconds, so the backlog starts
clearing soon after the network comes back.

Retention, on the device only:
- An uploaded clip is deleted from the device once it's older than `retention_days`.
- If free space falls below `min_free_fraction`, the oldest uploaded clips go first.
- Clips that haven't been uploaded are deleted only below `emergency_free_fraction`,
  oldest first, and each deletion is logged.
"""

from __future__ import annotations

import logging
import shutil
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Callable

from botocore.exceptions import ConnectionError as BotoConnectionError
from botocore.exceptions import HTTPClientError

from . import spaces
from .clips import Storage
from .db import connect
from .settings import Settings, load_settings

log = logging.getLogger(__name__)

RETENTION_EVERY_S = 600
MAX_BACKOFF_S = 3600
OFFLINE_RETRY_S = 30


def _disk_usage(root: Path) -> tuple[int, int]:
    usage = shutil.disk_usage(root)
    return usage.free, usage.total


def is_offline_error(exc: BaseException) -> bool:
    """Whether an upload failed because Spaces couldn't be reached at all."""
    return isinstance(exc, (BotoConnectionError, HTTPClientError, ConnectionError, TimeoutError))


def backoff_s(attempts: int) -> float:
    """30 s, 1 min, 2 min, 4 min... up to an hour."""
    return float(min(30 * 2 ** max(attempts - 1, 0), MAX_BACKOFF_S))


class Uploader:
    def __init__(
        self,
        *,
        storage: Storage,
        db_file: Path,
        stop: threading.Event | None = None,
        poll_s: float = 5.0,
        client_factory: Callable[[Settings], Any] = spaces.make_client,
        disk_usage: Callable[[Path], tuple[int, int]] | None = None,
        offline_retry_s: float = OFFLINE_RETRY_S,
    ):
        self.storage = storage
        self.db_file = db_file
        self.stop = stop or threading.Event()
        self.poll_s = poll_s
        self.client_factory = client_factory
        self.disk_usage = disk_usage or _disk_usage
        self.offline_retry_s = offline_retry_s
        self._client: Any = None
        self._client_key: tuple | None = None
        self._warned_unconfigured = False
        self.offline_until = 0.0
        self.uploaded = 0

    def run(self) -> None:
        conn = connect(self.db_file)
        log.info("Uploader running")
        last_retention = 0.0
        try:
            while not self.stop.is_set():
                settings = load_settings(conn)  # picks up changes made in the dashboard
                self.upload_due(conn, settings)
                if time.time() - last_retention >= RETENTION_EVERY_S:
                    self.apply_retention(conn, settings)
                    last_retention = time.time()
                self.stop.wait(self.poll_s)
        finally:
            conn.close()
            log.info("Uploader stopped: %d clip(s) uploaded", self.uploaded)

    def _get_client(self, settings: Settings) -> Any:
        key = (settings.spaces_endpoint, settings.spaces_region, settings.spaces_key, settings.spaces_secret)
        if self._client is None or key != self._client_key:
            self._client = self.client_factory(settings)
            self._client_key = key
        return self._client

    def upload_due(self, conn: sqlite3.Connection, settings: Settings, now: float | None = None) -> int:
        """Upload clips that are waiting and due. Returns how many succeeded."""
        if not settings.spaces_configured():
            if not self._warned_unconfigured:
                log.warning("Spaces isn't set up; clips will wait on the device until it is")
                self._warned_unconfigured = True
            return 0
        self._warned_unconfigured = False
        now = now or time.time()
        if now < self.offline_until:
            return 0
        rows = conn.execute(
            "SELECT name, upload_attempts FROM clips WHERE upload_status = 'pending' AND next_upload_at <= ?"
            " AND local_deleted_at IS NULL ORDER BY started_at LIMIT 20",
            (now,),
        ).fetchall()
        done = 0
        for row in rows:
            if self.stop.is_set():
                break
            name = row["name"]
            try:
                prefix = spaces.upload_clip(self._get_client(settings), settings, self.storage, name)
            except Exception as exc:  # noqa: BLE001 - any failure means retry later
                if is_offline_error(exc):
                    if not self.offline_until:
                        log.warning("Can't reach Spaces (%s); clips will wait, checking every %gs", exc, self.offline_retry_s)
                    self.offline_until = now + self.offline_retry_s
                    conn.execute(
                        "UPDATE clips SET upload_error = ? WHERE name = ?", (f"Offline: {exc}"[:500], name)
                    )
                    break
                attempts = row["upload_attempts"] + 1
                delay = backoff_s(attempts)
                conn.execute(
                    "UPDATE clips SET upload_attempts = ?, upload_error = ?, next_upload_at = ? WHERE name = ?",
                    (attempts, str(exc)[:500], time.time() + delay, name),
                )
                log.warning("Upload of %s failed (attempt %d), retrying in %.0fs: %s", name, attempts, delay, exc)
                continue
            if self.offline_until:
                log.info("Spaces is reachable again")
                self.offline_until = 0.0
            conn.execute(
                "UPDATE clips SET upload_status = 'uploaded', uploaded_at = ?, remote_prefix = ?, upload_error = NULL"
                " WHERE name = ?",
                (time.time(), prefix, name),
            )
            done += 1
            self.uploaded += 1
            log.info("Uploaded %s", name)
        return done

    def apply_retention(self, conn: sqlite3.Connection, settings: Settings, now: float | None = None) -> int:
        """Delete clips from the device per the retention rules. Returns how many were removed."""
        now = now or time.time()
        removed = 0
        cutoff = now - settings.retention_days * 86400
        for row in conn.execute(
            "SELECT name FROM clips WHERE upload_status = 'uploaded' AND local_deleted_at IS NULL AND started_at < ?",
            (cutoff,),
        ).fetchall():
            self._remove_local(conn, row["name"], now)
            removed += 1

        def free_fraction() -> float:
            free, total = self.disk_usage(self.storage.root)
            return free / total if total else 1.0

        if free_fraction() < settings.min_free_fraction:
            for row in conn.execute(
                "SELECT name FROM clips WHERE upload_status = 'uploaded' AND local_deleted_at IS NULL"
                " ORDER BY started_at"
            ).fetchall():
                if free_fraction() >= settings.min_free_fraction:
                    break
                self._remove_local(conn, row["name"], now)
                removed += 1

        if free_fraction() < settings.emergency_free_fraction:
            for row in conn.execute(
                "SELECT name FROM clips WHERE upload_status != 'uploaded' AND local_deleted_at IS NULL"
                " ORDER BY started_at"
            ).fetchall():
                if free_fraction() >= settings.emergency_free_fraction:
                    break
                log.warning("Disk nearly full: deleting %s before it was uploaded", row["name"])
                self.storage.remove_local(row["name"])
                conn.execute("DELETE FROM clips WHERE name = ?", (row["name"],))
                removed += 1

        if removed:
            log.info("Retention removed %d clip(s) from the device", removed)
        return removed

    def _remove_local(self, conn: sqlite3.Connection, name: str, now: float) -> None:
        self.storage.remove_local(name)
        conn.execute("UPDATE clips SET local_deleted_at = ? WHERE name = ?", (now, name))
