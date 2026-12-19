"""Software motion detection on the camera's small grayscale stream.

Each frame is compared with a slowly updated background. Motion means enough pixels in
the region changed, for a few frames in a row. A sudden change across most of the frame
is treated as a lighting change (a cloud, the camera adjusting exposure), not a bird.
"""

from __future__ import annotations

import numpy as np

from ..settings import Settings


def _downsample(frame: np.ndarray) -> np.ndarray:
    """Average 2x2 blocks. Halves the size and smooths out sensor noise."""
    f = np.asarray(frame, dtype=np.float32)
    h, w = f.shape[0] // 2 * 2, f.shape[1] // 2 * 2
    f = f[:h, :w]
    return (f[0::2, 0::2] + f[1::2, 0::2] + f[0::2, 1::2] + f[1::2, 1::2]) * 0.25


class MotionDetector:
    def __init__(
        self,
        *,
        pixel_threshold: float = 25,
        area_threshold: float = 0.01,
        max_area: float = 0.6,
        trigger_frames: int = 3,
        region: list[float] | None = None,
        learn_rate: float = 0.05,
        learn_rate_moving: float = 0.005,
    ):
        self.pixel_threshold = pixel_threshold
        self.area_threshold = area_threshold
        self.max_area = max_area
        self.trigger_frames = max(1, trigger_frames)
        self.region = region
        self.learn_rate = learn_rate
        self.learn_rate_moving = learn_rate_moving
        self._background: np.ndarray | None = None
        self._slices: tuple[slice, slice] = (slice(None), slice(None))
        self._streak = 0

    @classmethod
    def from_settings(cls, settings: Settings) -> "MotionDetector":
        return cls(
            pixel_threshold=settings.motion_pixel_threshold,
            area_threshold=settings.motion_area_threshold,
            max_area=settings.motion_max_area,
            trigger_frames=settings.motion_trigger_frames,
            region=settings.motion_region,
        )

    def reset(self) -> None:
        self._background = None
        self._streak = 0

    def _region_slices(self, shape: tuple[int, int]) -> tuple[slice, slice]:
        if not self.region:
            return slice(None), slice(None)
        h, w = shape
        x, y, rw, rh = self.region
        y0, x0 = int(y * h), int(x * w)
        y1 = max(int((y + rh) * h), y0 + 1)
        x1 = max(int((x + rw) * w), x0 + 1)
        return slice(y0, y1), slice(x0, x1)

    def update(self, frame: np.ndarray) -> tuple[float, bool]:
        """Feed one grayscale frame. Returns (score, motion).

        `score` is the fraction of the region that changed; `motion` is True once it has
        been above the threshold for `trigger_frames` frames in a row.
        """
        small = _downsample(frame)
        if self._background is None or self._background.shape != small.shape:
            self._background = small.copy()
            self._slices = self._region_slices(small.shape)
            self._streak = 0
            return 0.0, False

        ys, xs = self._slices
        diff = np.abs(small[ys, xs] - self._background[ys, xs])
        score = float((diff > self.pixel_threshold).mean())

        if score > self.max_area:
            # Lighting change: catch the background up quickly and don't count it.
            self._background += 0.5 * (small - self._background)
            self._streak = 0
            return score, False

        moving = score >= self.area_threshold
        self._streak = self._streak + 1 if moving else 0
        rate = self.learn_rate_moving if moving else self.learn_rate
        self._background += rate * (small - self._background)
        return score, self._streak >= self.trigger_frames
