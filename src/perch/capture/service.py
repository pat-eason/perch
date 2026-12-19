"""The capture service: watch for motion, record clips, save them."""

from __future__ import annotations

import json
import logging
import shutil
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image

from .. import __version__, system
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
from ..settings import Settings
from .camera import Camera
from .motion import MotionDetector
from .recorder import ClipRecorder

log = logging.getLogger(__name__)

THUMB_WIDTH = 640
SNAPSHOT_DELAY_S = 1.5  # by then the bird has usually landed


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

    @property
    def recording(self) -> bool:
        return self._incoming is not None

    def run(self) -> None:
        self.storage.ensure()
        conn = connect(self.db_file)
        try:
            reconcile(conn, self.storage)
            self.camera.start()
            log.info("Capture running (%s camera)", self.camera.backend)
            while not self.stop.is_set():
                frame = self.camera.read_motion_frame()
                self.frames_seen += 1
                now = time.time()
                score, motion = self.detector.update(frame)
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
        finally:
            try:
                if self.recording:
                    decision = self.recorder.finish()
                    self._finish(conn, keep=decision.keep, ended=time.time())
            finally:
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
