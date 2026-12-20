"""A simulated camera for running Perch without a Raspberry Pi.

It draws a feeder scene and sends in cartoon birds, at random or on demand. It records real
H.264 MP4 clips with PyAV, including pre-roll, so everything downstream runs exactly as it
would on the device: motion detection, clip storage, uploads and the dashboard.

Pass `video=` to loop a real recording as the background instead of the drawn scene.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

import av
import numpy as np

from ..settings import Settings
from .camera import Camera

log = logging.getLogger(__name__)

WIDTH, HEIGHT = 640, 360
PERCH_Y = int(HEIGHT * 0.62)
FLY_S = 0.8  # seconds to fly in or out
SIM_FOCUS_DIOPTRES = 8.5  # the simulated perch is about 12 cm from the lens, as in the feeder, so this is sharp
MAX_BLUR = 6

# (name, body colour, head colour). Only for looks: the simulator doesn't fake species ID.
BIRDS = [
    ("cardinal", (200, 30, 30), (170, 20, 20)),
    ("blue jay", (60, 110, 200), (225, 228, 235)),
    ("goldfinch", (240, 200, 30), (35, 35, 35)),
    ("chickadee", (150, 150, 150), (25, 25, 25)),
    ("titmouse", (140, 145, 160), (120, 125, 140)),
    ("house finch", (165, 95, 80), (200, 40, 50)),
]


def pick_codec() -> str:
    for name in ("libx264", "h264_videotoolbox", "h264"):
        if name in av.codecs_available:
            try:
                av.codec.Codec(name, "w")
                return name
            except Exception:  # noqa: BLE001 - not usable as an encoder here
                continue
    return "mpeg4"  # not playable in browsers, but keeps the pipeline running


@dataclass
class _Bird:
    name: str
    body: tuple[int, int, int]
    head: tuple[int, int, int]
    size: float  # body half-height in pixels
    arrive: float  # Unix time it starts flying in
    dwell: float  # seconds on the perch
    perch_x: float
    from_left: bool
    hop_seed: int

    @property
    def leaves(self) -> float:
        return self.arrive + FLY_S + self.dwell + FLY_S

    def position(self, t: float) -> tuple[float, float] | None:
        if t < self.arrive or t > self.leaves:
            return None
        perch = (self.perch_x, PERCH_Y - self.size)
        start = (-60.0 if self.from_left else WIDTH + 60.0, HEIGHT * 0.15)
        end = (WIDTH + 60.0 if self.from_left else -60.0, HEIGHT * 0.1)
        landed = self.arrive + FLY_S
        departs = landed + self.dwell
        if t < landed:
            f = (t - self.arrive) / FLY_S
            return start[0] + (perch[0] - start[0]) * f, start[1] + (perch[1] - start[1]) * f
        if t > departs:
            f = (t - departs) / FLY_S
            return perch[0] + (end[0] - perch[0]) * f, perch[1] + (end[1] - perch[1]) * f
        # On the perch: shuffles and pecks, so there's motion the whole time, as with a real bird.
        step = int((t - landed) / 0.4)
        rng = random.Random(self.hop_seed * 1000 + step)
        return perch[0] + rng.uniform(-20, 20), perch[1] + (self.size * 0.35 if rng.random() < 0.35 else 0)


def _fill_ellipse(img: np.ndarray, cx: float, cy: float, rx: float, ry: float, color) -> None:
    h, w = img.shape[:2]
    x0, x1 = max(int(cx - rx), 0), min(int(cx + rx) + 1, w)
    y0, y1 = max(int(cy - ry), 0), min(int(cy + ry) + 1, h)
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.ogrid[y0:y1, x0:x1]
    mask = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1.0
    img[y0:y1, x0:x1][mask] = color


def _box_blur(img: np.ndarray, radius: int) -> np.ndarray:
    """A quick separable box blur, so the focus setting visibly does something in the simulator."""
    if radius <= 0:
        return img
    k = 2 * radius + 1
    out = img.astype(np.float32)
    for axis in (0, 1):
        a = np.moveaxis(out, axis, 0)
        padded = np.concatenate([np.repeat(a[:1], radius + 1, axis=0), a, np.repeat(a[-1:], radius, axis=0)])
        sums = np.cumsum(padded, axis=0)
        out = np.moveaxis((sums[k:] - sums[:-k]) / k, 0, axis)
    return np.clip(out, 0, 255).astype(np.uint8)


def defocus_radius(lens_position: float | None) -> int:
    """How blurred the simulated picture is at a focus setting: 0 at the perch or with autofocus."""
    if lens_position is None:
        return 0
    return min(MAX_BLUR, round(abs(lens_position - SIM_FOCUS_DIOPTRES) * 1.5))


def _background() -> np.ndarray:
    y = np.linspace(0.0, 1.0, HEIGHT, dtype=np.float32)[:, None, None]
    sky = np.array([120, 180, 230], np.float32) + (np.array([205, 228, 242], np.float32) - [120, 180, 230]) * y
    img = np.broadcast_to(sky, (HEIGHT, WIDTH, 3)).copy()
    img[int(HEIGHT * 0.45) :] = (95, 140, 80)  # distant shrubs
    img[int(HEIGHT * 0.78) :] = (110, 160, 90)  # lawn
    img[PERCH_Y : PERCH_Y + 9, int(WIDTH * 0.08) : int(WIDTH * 0.92)] = (120, 85, 50)  # perch dowel
    img[int(HEIGHT * 0.66) : int(HEIGHT * 0.76), int(WIDTH * 0.05) : int(WIDTH * 0.95)] = (150, 110, 70)  # tray
    img[int(HEIGHT * 0.66) : int(HEIGHT * 0.69), int(WIDTH * 0.08) : int(WIDTH * 0.92)] = (175, 150, 95)  # seed
    return img.astype(np.uint8)


class SimCamera(Camera):
    backend = "sim"

    def __init__(
        self,
        settings: Settings,
        *,
        fps: float = 15.0,
        bird_interval_s: float | None = 30.0,
        video: Path | None = None,
        seed: int | None = None,
    ):
        self.fps = fps
        self.pre_roll_s = settings.pre_roll_s
        self.lens_position = settings.lens_position
        self.bird_interval_s = bird_interval_s if bird_interval_s and bird_interval_s > 0 else None
        self.video = Path(video) if video else None
        self.codec = pick_codec()
        self._rng = random.Random(seed)
        self._noise = np.random.default_rng(seed).normal(0, 3, (6, HEIGHT, WIDTH, 1)).astype(np.int16)
        self._bg = _background()
        self._birds: list[_Bird] = []
        self._lock = threading.Lock()
        self._next_arrival: float | None = None
        self._frame_no = 0
        self._next_due: float | None = None
        self._preroll: deque[tuple[float, np.ndarray]] = deque(maxlen=max(1, int(self.pre_roll_s * fps)))
        self._latest = self._bg.copy()
        self._container: Any = None
        self._stream: Any = None
        self._pts = 0
        self._source: Any = None
        self._source_frames: Any = None
        self.birds_sent = 0

    # -- scene ---------------------------------------------------------------

    def trigger_bird(self, name: str | None = None) -> str:
        """Send a bird to the feeder now. Safe to call from another thread."""
        choices = [b for b in BIRDS if b[0] == name] or BIRDS
        bird_name, body, head = self._rng.choice(choices)
        bird = _Bird(
            name=bird_name,
            body=body,
            head=head,
            size=self._rng.uniform(30, 42),  # a bird ~20 cm from the lens fills a good part of the frame
            arrive=time.time(),
            dwell=self._rng.uniform(3, 10),
            perch_x=self._rng.uniform(WIDTH * 0.25, WIDTH * 0.75),
            from_left=self._rng.random() < 0.5,
            hop_seed=self._rng.randrange(1 << 30),
        )
        with self._lock:
            self._birds.append(bird)
            self.birds_sent += 1
        log.info("Simulated %s arriving", bird_name)
        return bird_name

    def _schedule_arrivals(self, now: float) -> None:
        if self.bird_interval_s is None:
            return
        if self._next_arrival is None:
            self._next_arrival = now + self._rng.expovariate(1 / self.bird_interval_s)
        if now >= self._next_arrival:
            self.trigger_bird()
            self._next_arrival = now + self._rng.expovariate(1 / self.bird_interval_s)

    def _base_frame(self) -> np.ndarray:
        if self.video is None:
            # Gentle brightness drift (passing clouds) plus sensor noise.
            light = 1.0 + 0.03 * np.sin(time.time() / 40.0)
            noisy = self._bg.astype(np.int16) * light + self._noise[self._frame_no % len(self._noise)]
            return np.clip(noisy, 0, 255).astype(np.uint8)
        for _ in range(2):
            if self._source_frames is None:
                self._source = av.open(str(self.video))
                self._source_frames = self._source.decode(video=0)
            try:
                frame = next(self._source_frames)
                return frame.reformat(width=WIDTH, height=HEIGHT, format="rgb24").to_ndarray()
            except StopIteration:  # loop the video
                self._source.close()
                self._source = self._source_frames = None
        raise RuntimeError(f"Couldn't read frames from {self.video}")

    def _render(self, now: float) -> np.ndarray:
        img = self._base_frame()
        with self._lock:
            self._birds = [b for b in self._birds if b.leaves >= now]
            birds = list(self._birds)
        for bird in birds:
            pos = bird.position(now)
            if pos is None:
                continue
            x, y = pos
            s = bird.size
            facing = 1 if bird.from_left else -1
            _fill_ellipse(img, x - facing * s * 1.3, y + s * 0.2, s * 0.9, s * 0.35, bird.body)  # tail
            _fill_ellipse(img, x, y, s * 1.35, s, bird.body)
            _fill_ellipse(img, x + facing * s * 1.1, y - s * 0.65, s * 0.62, s * 0.62, bird.head)
            _fill_ellipse(img, x + facing * s * 1.75, y - s * 0.6, s * 0.28, s * 0.14, (235, 150, 40))  # beak
        return _box_blur(img, defocus_radius(self.lens_position))

    # -- Camera interface ----------------------------------------------------

    def start(self) -> None:
        self._next_due = time.monotonic()
        log.info(
            "Simulated camera: %dx%d at %g fps, %s, birds %s",
            WIDTH,
            HEIGHT,
            self.fps,
            self.codec,
            f"about every {self.bird_interval_s:g}s" if self.bird_interval_s else "on demand only",
        )

    def read_motion_frame(self) -> np.ndarray:
        now_mono = time.monotonic()
        if self._next_due is None:
            self._next_due = now_mono
        delay = self._next_due - now_mono
        if delay > 0:
            time.sleep(delay)
        elif delay < -0.5:
            self._next_due = now_mono  # fell behind; don't try to catch up
        self._next_due += 1 / self.fps

        now = time.time()
        self._schedule_arrivals(now)
        rgb = self._render(now)
        self._frame_no += 1
        self._latest = rgb
        if self._container is not None:
            self._write(rgb)
        else:
            self._preroll.append((now, rgb))
        small = rgb[::2, ::2].astype(np.float32)
        gray = small[..., 0] * 0.299 + small[..., 1] * 0.587 + small[..., 2] * 0.114
        return gray.astype(np.uint8)

    def _write(self, rgb: np.ndarray) -> None:
        frame = av.VideoFrame.from_ndarray(rgb, format="rgb24")
        frame.pts = self._pts
        frame.time_base = Fraction(1) / Fraction(self.fps)
        self._pts += 1
        for packet in self._stream.encode(frame):
            self._container.mux(packet)

    def start_recording(self, path: Path) -> float:
        container = av.open(str(path), mode="w", container_options={"movflags": "+faststart"})
        stream = container.add_stream(self.codec, rate=Fraction(self.fps).limit_denominator(1000))
        ctx = stream.codec_context
        ctx.width, ctx.height = WIDTH, HEIGHT
        ctx.pix_fmt = "yuv420p"
        stream.time_base = Fraction(1) / Fraction(self.fps)
        if self.codec == "libx264":
            ctx.options = {"preset": "veryfast", "crf": "26"}
        else:
            ctx.bit_rate = 1_500_000
        self._container, self._stream, self._pts = container, stream, 0
        first = self._preroll[0][0] if self._preroll else time.time()
        for _, rgb in self._preroll:
            self._write(rgb)
        self._preroll.clear()
        return first

    def stop_recording(self) -> None:
        if self._container is None:
            return
        try:
            for packet in self._stream.encode():
                self._container.mux(packet)
        finally:
            self._container.close()
            self._container = self._stream = None

    def snapshot(self) -> np.ndarray:
        return self._latest.copy()

    def set_focus(self, lens_position: float | None) -> None:
        self.lens_position = lens_position
        log.info("Simulated focus: %s", "auto" if lens_position is None else f"{lens_position:g} dioptres")

    def close(self) -> None:
        self.stop_recording()
        if self._source is not None:
            self._source.close()
            self._source = self._source_frames = None

    def describe(self) -> dict[str, Any]:
        return {
            "backend": self.backend,
            "width": WIDTH,
            "height": HEIGHT,
            "framerate": self.fps,
            "codec": self.codec,
            "source": self.video.name if self.video else "drawn scene",
        }
