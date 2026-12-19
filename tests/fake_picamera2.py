"""A stand-in for the Picamera2 API, so the Pi camera backend can be exercised off the Pi.

It records the calls made and returns synthetic frames. It doesn't encode video:
`PyavOutput` just writes a placeholder file.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import numpy as np

calls: list[tuple] = []


class Picamera2:
    def __init__(self):
        self.camera_controls = {"AfMode": (0, 2, 0), "LensPosition": (0.0, 15.0, 1.0)}
        self._config = None
        calls.append(("init",))

    def create_video_configuration(self, main=None, lores=None, controls=None, **kwargs):
        return {"main": dict(main or {}), "lores": dict(lores or {}), "controls": dict(controls or {})}

    def configure(self, config):
        self._config = config
        calls.append(("configure", config))

    def camera_configuration(self):
        return self._config

    def start_recording(self, encoder, output):
        calls.append(("start_recording", encoder, output))

    def set_controls(self, controls):
        calls.append(("set_controls", controls))

    def capture_array(self, name="main"):
        w, h = self._config[name]["size"]
        buf = np.full((h * 3 // 2, w), 128, np.uint8)
        buf[:h] = 90  # mid-grey picture
        return buf

    def stop_recording(self):
        calls.append(("stop_recording",))

    def close(self):
        calls.append(("close",))


class H264Encoder:
    def __init__(self, bitrate=None, repeat=False, iperiod=None, **kwargs):
        self.bitrate, self.repeat, self.iperiod = bitrate, repeat, iperiod


class CircularOutput2:
    def __init__(self, buffer_duration_ms=5000, **kwargs):
        self.buffer_duration_ms = buffer_duration_ms
        self.output = None

    def open_output(self, output):
        self.output = output
        calls.append(("open_output", output.path))

    def close_output(self):
        Path(self.output.path).write_bytes(b"\x00\x00\x00\x18ftypisom")
        calls.append(("close_output", self.output.path))
        self.output = None


class PyavOutput:
    def __init__(self, path, **kwargs):
        self.path = path


class _AfModeEnum:
    Manual = "Manual"
    Auto = "Auto"
    Continuous = "Continuous"


def install() -> None:
    """Register fake `picamera2` and `libcamera` modules in sys.modules."""
    pkg = types.ModuleType("picamera2")
    pkg.Picamera2 = Picamera2
    encoders = types.ModuleType("picamera2.encoders")
    encoders.H264Encoder = H264Encoder
    outputs = types.ModuleType("picamera2.outputs")
    outputs.CircularOutput2 = CircularOutput2
    outputs.PyavOutput = PyavOutput
    libcamera = types.ModuleType("libcamera")
    libcamera.controls = types.SimpleNamespace(AfModeEnum=_AfModeEnum)
    sys.modules.update(
        {
            "picamera2": pkg,
            "picamera2.encoders": encoders,
            "picamera2.outputs": outputs,
            "libcamera": libcamera,
        }
    )
