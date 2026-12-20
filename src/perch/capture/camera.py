"""The camera interface the capture service uses, with a real and a simulated implementation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import numpy as np

from ..settings import Settings


class Camera(ABC):
    backend = "unknown"

    @abstractmethod
    def start(self) -> None:
        """Start streaming. The camera keeps a pre-roll buffer from here on."""

    @abstractmethod
    def read_motion_frame(self) -> np.ndarray:
        """Block until the next frame is due; return it as small grayscale uint8 (height, width)."""

    @abstractmethod
    def start_recording(self, path: Path) -> float:
        """Start writing an MP4 at `path`, beginning with the pre-roll buffer.

        Returns the Unix time of the first frame written.
        """

    @abstractmethod
    def stop_recording(self) -> None:
        """Finish and close the MP4."""

    @abstractmethod
    def snapshot(self) -> np.ndarray:
        """The latest full frame as RGB uint8 (height, width, 3)."""

    @abstractmethod
    def close(self) -> None:
        """Stop streaming and release the camera."""

    def set_focus(self, lens_position: float | None) -> None:
        """Change focus while running: dioptres (1 / distance in metres), or None for autofocus.

        Cameras without focus control ignore it.
        """

    def describe(self) -> dict[str, Any]:
        """Camera details for a clip's meta.json."""
        return {"backend": self.backend}


def open_camera(kind: str, settings: Settings, **options: Any) -> Camera:
    if kind == "pi":
        from .pi_camera import PiCamera

        return PiCamera(settings)
    if kind == "sim":
        from .sim_camera import SimCamera

        return SimCamera(settings, **options)
    raise ValueError(f"Unknown camera: {kind!r} (expected 'pi' or 'sim')")
