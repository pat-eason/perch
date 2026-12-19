"""When to start and stop clips. Pure logic: give it the time and whether there's motion."""

from __future__ import annotations

from dataclasses import dataclass

from ..settings import Settings


@dataclass
class Decision:
    start: bool = False  # start a new clip
    stop: bool = False  # finish the current clip
    keep: bool = False  # with stop: whether the finished clip had enough motion to keep


class ClipRecorder:
    """Starts a clip on motion and stops it `post_roll_s` after the motion ends.

    Clips are split at `max_clip_s`; if motion is still going, the next clip starts at once.
    A clip whose motion lasted less than `min_motion_s` should be discarded.
    """

    def __init__(self, *, post_roll_s: float, min_motion_s: float, max_clip_s: float):
        self.post_roll_s = post_roll_s
        self.min_motion_s = min_motion_s
        self.max_clip_s = max_clip_s
        self.recording = False
        self._clip_start = 0.0
        self._first_motion = 0.0
        self._last_motion = 0.0

    @classmethod
    def from_settings(cls, settings: Settings) -> "ClipRecorder":
        return cls(
            post_roll_s=settings.post_roll_s,
            min_motion_s=settings.min_motion_s,
            max_clip_s=settings.max_clip_s,
        )

    def _begin(self, now: float) -> None:
        self.recording = True
        self._clip_start = now
        self._first_motion = now
        self._last_motion = now

    def _keep(self) -> bool:
        return self._last_motion - self._first_motion >= self.min_motion_s

    def update(self, now: float, motion: bool) -> Decision:
        if not self.recording:
            if motion:
                self._begin(now)
                return Decision(start=True)
            return Decision()

        if motion:
            self._last_motion = now
        if now - self._last_motion >= self.post_roll_s:
            keep = self._keep()
            self.recording = False
            return Decision(stop=True, keep=keep)
        if now - self._clip_start >= self.max_clip_s:
            keep = self._keep()
            self._begin(now)
            return Decision(stop=True, keep=keep, start=True)
        return Decision()

    def finish(self) -> Decision:
        """Stop now (e.g. on shutdown)."""
        if not self.recording:
            return Decision()
        self.recording = False
        return Decision(stop=True, keep=self._keep())
