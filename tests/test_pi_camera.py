"""The Pi camera backend, driven through a fake Picamera2 (the real one only runs on a Pi)."""

import time

import numpy as np
import pytest

import fake_picamera2
from perch.capture.pi_camera import yuv420_to_rgb
from perch.settings import Settings


@pytest.fixture
def pi_camera(monkeypatch):
    fake_picamera2.install()
    fake_picamera2.calls.clear()
    from perch.capture.pi_camera import PiCamera

    def make(**overrides):
        return PiCamera(Settings(**overrides))

    yield make
    for name in ("picamera2", "picamera2.encoders", "picamera2.outputs", "libcamera"):
        monkeypatch.delitem(__import__("sys").modules, name, raising=False)


def test_configures_streams_and_records(pi_camera, tmp_path):
    cam = pi_camera(motion_fps=100)
    config = fake_picamera2.calls[1][1]
    assert config["main"] == {"size": (1920, 1080), "format": "YUV420"}
    assert config["lores"] == {"size": (320, 180), "format": "YUV420"}
    assert config["controls"] == {"FrameRate": 30}

    cam.start()
    _, encoder, circular = next(c for c in fake_picamera2.calls if c[0] == "start_recording")
    assert encoder.repeat and encoder.iperiod == 30 and encoder.bitrate == 5_000_000
    assert circular.buffer_duration_ms == 3000
    assert ("set_controls", {"AfMode": "Continuous"}) in fake_picamera2.calls

    frame = cam.read_motion_frame()
    assert frame.shape == (180, 320)

    before = time.time()
    first = cam.start_recording(tmp_path / "clip.mp4")
    assert first <= before + 0.01
    cam.stop_recording()
    assert (tmp_path / "clip.mp4").exists()

    thumb = cam.snapshot()
    assert thumb.shape == (360, 640, 3)
    cam.close()
    assert fake_picamera2.calls[-1] == ("close",)


def test_manual_focus(pi_camera):
    cam = pi_camera(lens_position=5.0)
    cam.start()
    assert ("set_controls", {"AfMode": "Manual", "LensPosition": 5.0}) in fake_picamera2.calls


def _i420(width, height, y, u, v, stride=None):
    stride = stride or width
    buf = np.zeros((height * 3 // 2, stride), np.uint8)
    buf[:height, :width] = y
    flat = buf.reshape(-1)
    c = (stride // 2) * (height // 2)
    flat[stride * height : stride * height + c] = u
    flat[stride * height + c : stride * height + 2 * c] = v
    return buf


@pytest.mark.parametrize("stride", [None, 384])
def test_yuv_to_rgb_colours(stride):
    red = yuv420_to_rgb(_i420(320, 180, 76, 85, 255, stride), 320, 180)
    assert red.shape == (180, 320, 3)
    assert np.allclose(red[90, 160], (255, 0, 0), atol=6)
    grey = yuv420_to_rgb(_i420(320, 180, 128, 128, 128, stride), 320, 180, step=2)
    assert grey.shape == (90, 160, 3)
    assert np.allclose(grey, 128, atol=1)


def test_focus_changes_while_running(pi_camera):
    cam = pi_camera()
    cam.start()
    cam.set_focus(6.5)
    assert fake_picamera2.calls[-1] == ("set_controls", {"AfMode": "Manual", "LensPosition": 6.5})
    cam.set_focus(None)
    assert fake_picamera2.calls[-1] == ("set_controls", {"AfMode": "Continuous"})
    cam.close()
