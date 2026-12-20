"""The Raspberry Pi camera, through Picamera2.

The camera streams continuously into the hardware H.264 encoder. The encoded video goes into
a circular buffer (CircularOutput2), so when motion starts, the clip begins a few seconds
earlier. A small low-resolution stream feeds motion detection.

Picamera2 comes from Raspberry Pi OS (`sudo apt install python3-picamera2`). Create the
virtualenv with `--system-site-packages` so it's importable.

Not yet tested on hardware: milestone 0 checks this on the Pi 3B.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import numpy as np

from ..settings import Settings
from .camera import Camera

log = logging.getLogger(__name__)


def yuv420_to_rgb(buf: np.ndarray, width: int, height: int, step: int = 1) -> np.ndarray:
    """Convert a planar YUV420 (I420) buffer, as Picamera2 returns it, to RGB.

    `buf` has shape (height * 3 / 2, stride); rows may be padded, so stride >= width. `step`
    subsamples the result (step=3 turns 1920x1080 into 640x360), which keeps thumbnails cheap
    on a Pi Zero.
    """
    stride = buf.shape[1] if buf.ndim == 2 else width
    flat = np.ascontiguousarray(buf).reshape(-1)
    y_size = stride * height
    c_stride, c_rows = stride // 2, height // 2
    c_size = c_stride * c_rows
    y = flat[:y_size].reshape(height, stride)[:, :width][::step, ::step].astype(np.float32)
    u = flat[y_size : y_size + c_size].reshape(c_rows, c_stride)[:, : width // 2]
    v = flat[y_size + c_size : y_size + 2 * c_size].reshape(c_rows, c_stride)[:, : width // 2]
    # Upsample chroma to full size, then subsample to match `y`.
    u = u.repeat(2, axis=0).repeat(2, axis=1)[: height : step, : width : step].astype(np.float32) - 128
    v = v.repeat(2, axis=0).repeat(2, axis=1)[: height : step, : width : step].astype(np.float32) - 128
    rgb = np.stack(
        (y + 1.402 * v, y - 0.344136 * u - 0.714136 * v, y + 1.772 * u),
        axis=-1,
    )
    return np.clip(rgb, 0, 255).astype(np.uint8)


class PiCamera(Camera):
    backend = "picamera2"

    def __init__(self, settings: Settings):
        from picamera2 import Picamera2  # only available on the Pi

        self.settings = settings
        self.picam2 = Picamera2()
        # YUV420 for the main stream: the encoder takes it directly, and it needs less than
        # half the memory of RGB buffers, which matters with 512 MB.
        config = self.picam2.create_video_configuration(
            main={"size": (settings.video_width, settings.video_height), "format": "YUV420"},
            lores={"size": (settings.motion_width, settings.motion_height), "format": "YUV420"},
            controls={"FrameRate": settings.framerate},
        )
        self.picam2.configure(config)
        actual = self.picam2.camera_configuration()
        self.main_size: tuple[int, int] = tuple(actual["main"]["size"])  # type: ignore[assignment]
        self.lores_size: tuple[int, int] = tuple(actual["lores"]["size"])  # type: ignore[assignment]
        self._encoder: Any = None
        self._circular: Any = None
        self._started_at = 0.0
        self._next_due = 0.0

    def start(self) -> None:
        from picamera2.encoders import H264Encoder
        from picamera2.outputs import CircularOutput2

        fps = self.settings.framerate
        # repeat=True puts the stream headers before every keyframe, so a clip can start at
        # any keyframe in the buffer; iperiod=fps gives one keyframe per second.
        self._encoder = H264Encoder(bitrate=self.settings.bitrate, repeat=True, iperiod=fps)
        self._circular = CircularOutput2(buffer_duration_ms=int(self.settings.pre_roll_s * 1000))
        self.picam2.start_recording(self._encoder, self._circular)
        self._started_at = time.time()
        self._next_due = time.monotonic()
        self._apply_focus(self.settings.lens_position)
        log.info(
            "Pi camera: %dx%d at %d fps, %.1f Mbps; motion stream %dx%d",
            *self.main_size,
            fps,
            self.settings.bitrate / 1e6,
            *self.lores_size,
        )

    def _apply_focus(self, lens_position: float | None) -> None:
        if "AfMode" not in self.picam2.camera_controls:
            return  # fixed-focus camera
        from libcamera import controls

        if lens_position is None:
            self.picam2.set_controls({"AfMode": controls.AfModeEnum.Continuous})
        else:
            self.picam2.set_controls({"AfMode": controls.AfModeEnum.Manual, "LensPosition": lens_position})

    def set_focus(self, lens_position: float | None) -> None:
        self._apply_focus(lens_position)
        log.info("Focus: %s", "auto" if lens_position is None else f"{lens_position:g} dioptres")

    def read_motion_frame(self) -> np.ndarray:
        # The camera runs at full frame rate; motion detection only needs motion_fps.
        delay = self._next_due - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self._next_due = max(self._next_due + 1 / self.settings.motion_fps, time.monotonic() - 0.5)
        buf = self.picam2.capture_array("lores")
        w, h = self.lores_size
        return buf[:h, :w]  # the Y (brightness) plane

    def start_recording(self, path: Path) -> float:
        from picamera2.outputs import PyavOutput

        self._circular.open_output(PyavOutput(str(path)))
        now = time.time()
        return now - min(self.settings.pre_roll_s, now - self._started_at)

    def stop_recording(self) -> None:
        self._circular.close_output()

    def snapshot(self) -> np.ndarray:
        w, h = self.main_size
        step = max(1, w // 640)
        return yuv420_to_rgb(self.picam2.capture_array("main"), w, h, step=step)

    def close(self) -> None:
        try:
            self.picam2.stop_recording()
        finally:
            self.picam2.close()

    def describe(self) -> dict[str, Any]:
        return {
            "backend": self.backend,
            "width": self.main_size[0],
            "height": self.main_size[1],
            "framerate": self.settings.framerate,
            "bitrate": self.settings.bitrate,
            "lens_position": self.settings.lens_position,
        }
