"""The capture service: watch for motion, record clips, save them."""

from __future__ import annotations

import json
import logging
import os
import shutil
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image

from .. import __version__, system
from ..camera_link import (
    PREVIEW_EVERY_S,
    PREVIEW_FILE,
    SETTINGS_CHECK_S,
    preview_wanted,
    settings_fingerprint,
)
from ..clips import (
    CLIP_FILE,
    META_FILE,
    THUMB_FILE,
    NewClip,
    Storage,
    choose_name,
    clip_name,
    insert_clip,
    name_taken,
    reconcile,
)
from ..db import connect
from ..settings import Settings, load_settings
from ..status_light import CAPTURE_STATUS_FILE, STATUS_EVERY_S, write_capture_status
from .camera import Camera
from .motion import MotionDetector
from .recorder import ClipRecorder

log = logging.getLogger(__name__)

THUMB_WIDTH = 640
SNAPSHOT_DELAY_S = 1.5  # by then the bird has usually landed
FOCUS_SETTLE_S = 1.5  # ignore motion this long after the focus changes


def save_thumbnail(rgb: np.ndarray, path: Path, width: int = THUMB_WIDTH) -> None:
    image = Image.fromarray(np.ascontiguousarray(rgb[..., :3]))
    if image.width > width:
        image = image.resize((width, round(image.height * width / image.width)), Image.Resampling.BILINEAR)
    image.save(path, "JPEG", quality=82)


class CaptureService:
    def __init__(
        self,
        *,
        settings: Settings,
        storage: Storage,
        db_file: Path,
        camera: Camera,
        stop: threading.Event | None = None,
    ):
        self.settings = settings
        self.storage = storage
        self.db_file = db_file
        self.camera = camera
        self.stop = stop or threading.Event()
        self.detector = MotionDetector.from_settings(settings)
        self.recorder = ClipRecorder.from_settings(settings)
        self.clips_saved = 0
        self.clips_discarded = 0
        self.frames_seen = 0
        self._incoming: Path | None = None
        self._clip_started = 0.0
        self._peak_score = 0.0
        self._snapshot: np.ndarray | None = None
        self._snapshot_due: float | None = None
        self.status_file = storage.root / CAPTURE_STATUS_FILE
        self._status_sent: tuple[bool, float] | None = None
        self.preview_file = storage.root / PREVIEW_FILE
        self._preview_checked = 0.0
        self._preview_on = False
        self._preview_written = 0.0
        self._settings_checked = 0.0
        self._settings_seen: tuple[int, float, float] | None = None
        self._pending_settings: Settings | None = None
        self._settle_until = 0.0

    # Settings changed from the dashboard (focus, motion area, sensitivity) apply without a
    # restart. They wait for the current clip to finish, so a clip isn't refocused halfway.
    RESTART_FIELDS = (
        "video_width",
        "video_height",
        "framerate",
        "bitrate",
        "motion_width",
        "motion_height",
        "motion_fps",
        "pre_roll_s",
    )

    def _check_settings(self, conn, now: float) -> None:
        if now - self._settings_checked >= SETTINGS_CHECK_S:
            self._settings_checked = now
            seen = settings_fingerprint(conn)
            if self._settings_seen is None:
                self._settings_seen = seen  # what we started with
            elif seen != self._settings_seen:
                self._settings_seen = seen
                self._pending_settings = load_settings(conn)
        if self._pending_settings is not None and not self.recording:
            self.apply_settings(self._pending_settings)
            self._pending_settings = None

    def apply_settings(self, new: Settings) -> None:
        old, self.settings = self.settings, new
        self.detector = MotionDetector.from_settings(new)
        self.recorder = ClipRecorder.from_settings(new)
        if new.lens_position != old.lens_position:
            self.camera.set_focus(new.lens_position)
            # The lens takes a moment to move, and the picture changes while it does.
            self._settle_until = time.time() + FOCUS_SETTLE_S
        changed = [name for name in self.RESTART_FIELDS if getattr(new, name) != getattr(old, name)]
        if changed:
            log.warning("%s changed: restart perch-capture to apply", ", ".join(changed))
        log.info("Applied new settings")

    def _write_preview(self, now: float) -> None:
        """While the dashboard's Camera page is open, keep a recent picture for it."""
        if now - self._preview_checked >= PREVIEW_EVERY_S:
            self._preview_checked = now
            self._preview_on = preview_wanted(self.storage.root, now)
        if not self._preview_on or now - self._preview_written < PREVIEW_EVERY_S:
            return
        self._preview_written = now
        tmp = self.preview_file.with_name(self.preview_file.name + ".tmp")
        try:
            save_thumbnail(self.camera.snapshot(), tmp)
            os.replace(tmp, self.preview_file)
        except OSError as exc:
            log.warning("Couldn't write the preview: %s", exc)

    def _report_status(self, now: float) -> None:
        """Tell perch-web's status light what we're doing: on a change, and every few seconds."""
        sent = self._status_sent
        if sent is not None and sent[0] == self.recording and now - sent[1] < STATUS_EVERY_S:
            return
        try:
            write_capture_status(self.status_file, recording=self.recording, now=now)
        except OSError as exc:
            log.warning("Couldn't write the status file: %s", exc)
        self._status_sent = (self.recording, now)

    @property
    def recording(self) -> bool:
        return self._incoming is not None

    def run(self) -> None:
        self.storage.ensure()
        conn = connect(self.db_file)
        try:
            reconcile(conn, self.storage)
            self._settings_seen = settings_fingerprint(conn)
            self.camera.start()
            log.info("Capture running (%s camera)", self.camera.backend)
            while not self.stop.is_set():
                frame = self.camera.read_motion_frame()
                self.frames_seen += 1
                now = time.time()
                score, motion = self.detector.update(frame)
                if now < self._settle_until:
                    self.detector.reset()  # keep learning the new picture; it isn't motion
                    score, motion = 0.0, False
                decision = self.recorder.update(now, motion)
                if decision.stop:
                    self._finish(conn, keep=decision.keep, ended=now)
                if decision.start:
                    self._begin(now)
                if self.recording:
                    self._peak_score = max(self._peak_score, score)
                    if self._snapshot_due is not None and now >= self._snapshot_due:
                        self._snapshot = self.camera.snapshot()
                        self._snapshot_due = None
                self._report_status(now)
                self._check_settings(conn, now)
                self._write_preview(now)
        finally:
            try:
                if self.recording:
                    decision = self.recorder.finish()
                    self._finish(conn, keep=decision.keep, ended=time.time())
            finally:
                self.status_file.unlink(missing_ok=True)  # the light goes off at once
                self.preview_file.unlink(missing_ok=True)  # an old picture isn't a live view
                self.camera.close()
                conn.close()
                log.info("Capture stopped: %d clip(s) saved", self.clips_saved)

    def _begin(self, now: float) -> None:
        self._incoming = self.storage.new_incoming()
        self._clip_started = self.camera.start_recording(self._incoming / CLIP_FILE)
        self._peak_score = 0.0
        self._snapshot = self.camera.snapshot()  # fallback if the clip ends quickly
        self._snapshot_due = now + SNAPSHOT_DELAY_S
        log.debug("Motion: recording")

    def _finish(self, conn, *, keep: bool, ended: float) -> None:
        incoming, self._incoming = self._incoming, None
        if incoming is None:
            return
        self.camera.stop_recording()
        duration = ended - self._clip_started
        if not keep:
            shutil.rmtree(incoming, ignore_errors=True)
            self.clips_discarded += 1
            log.info("Discarded a %.1fs clip with too little motion", duration)
            return

        if self._snapshot is not None:
            save_thumbnail(self._snapshot, incoming / THUMB_FILE)
        start_dt = self.settings.local_time(self._clip_started)
        end_dt = self.settings.local_time(ended)
        name = choose_name(clip_name(start_dt, end_dt), lambda n: name_taken(conn, self.storage, n))
        synced = system.clock_synced()
        meta = {
            "name": name,
            "device_id": self.settings.device_id,
            "started_at": start_dt.isoformat(timespec="seconds"),
            "ended_at": end_dt.isoformat(timespec="seconds"),
            "started_ts": self._clip_started,
            "ended_ts": ended,
            "duration_s": round(duration, 2),
            "timezone": self.settings.timezone or str(start_dt.tzinfo),
            "time_synced": synced,
            "motion_score": round(self._peak_score, 4),
            "camera": self.camera.describe(),
            "perch_version": __version__,
        }
        (incoming / META_FILE).write_text(json.dumps(meta, indent=2) + "\n")
        size = (incoming / CLIP_FILE).stat().st_size
        self.storage.finalize(incoming, name)
        insert_clip(
            conn,
            NewClip(
                name=name,
                started_at=self._clip_started,
                ended_at=ended,
                size_bytes=size,
                motion_score=self._peak_score,
                time_synced=synced,
            ),
        )
        self.clips_saved += 1
        log.info("Saved clip %s (%.1fs, %.1f MB)", name, duration, size / 1e6)
