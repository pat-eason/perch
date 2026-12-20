import threading
import time

import pytest

from perch.capture.service import CaptureService
from perch.capture.sim_camera import SimCamera
from perch.db import db_path
from perch.settings import Settings
from perch.status_light import (
    CAPTURE_STATUS_FILE,
    STALE_S,
    StatusLight,
    light_state,
    read_capture_status,
    write_capture_status,
)


@pytest.mark.parametrize(
    "capture, network, expected",
    [
        ("recording", "connected", "recording"),
        ("watching", "connected", "online"),
        ("watching", None, "online"),
        ("watching", "starting", "online"),
        ("watching", "offline", "offline"),
        ("recording", "offline", "recording"),
        ("stopped", "connected", "stopped"),
        ("stopped", "setup", "setup"),
        ("recording", "setup", "setup"),
        ("watching", "joining", "setup"),
    ],
)
def test_light_state(capture, network, expected):
    assert light_state(capture, network) == expected


def test_capture_status_round_trip(tmp_path):
    path = tmp_path / CAPTURE_STATUS_FILE
    assert read_capture_status(path, 1000.0) == "stopped"  # no file yet

    write_capture_status(path, recording=False, now=1000.0)
    assert read_capture_status(path, 1001.0) == "watching"
    write_capture_status(path, recording=True, now=1002.0)
    assert read_capture_status(path, 1003.0) == "recording"
    assert read_capture_status(path, 1002.0 + STALE_S + 1) == "stopped"  # the service died

    path.write_text("not json")
    assert read_capture_status(path, 1003.0) == "stopped"


class FakeLed:
    def __init__(self):
        self.lit = False
        self.changes = 0

    def on(self):
        self.lit = True
        self.changes += 1

    def off(self):
        self.lit = False
        self.changes += 1


def test_status_light_follows_capture_and_network(tmp_path):
    path = tmp_path / CAPTURE_STATUS_FILE
    mode = {"value": "connected"}
    light = StatusLight(FakeLed(), path, lambda: mode["value"])

    assert light.state() == "stopped"
    write_capture_status(path, recording=False, now=time.time())
    assert light.state() == "online"
    mode["value"] = "setup"
    assert light.state() == "setup"


def test_status_light_survives_a_broken_network_lookup(tmp_path):
    path = tmp_path / CAPTURE_STATUS_FILE
    write_capture_status(path, recording=True, now=time.time())

    def broken():
        raise RuntimeError("no network service")

    assert StatusLight(FakeLed(), path, broken).state() == "recording"


def test_status_light_blinks_and_ends_dark(tmp_path):
    path = tmp_path / CAPTURE_STATUS_FILE
    write_capture_status(path, recording=False, now=time.time())
    led = FakeLed()
    stop = threading.Event()
    light = StatusLight(led, path, lambda: "setup", stop=stop)  # fast blinking
    thread = threading.Thread(target=light.run)
    thread.start()
    time.sleep(0.5)
    stop.set()
    thread.join(timeout=2)
    assert not thread.is_alive()
    assert led.changes >= 4
    assert led.lit is False


def test_capture_service_reports_status_and_clears_it(data_dir, storage):
    settings = Settings()
    camera = SimCamera(settings, bird_interval_s=None, seed=1)
    stop = threading.Event()
    service = CaptureService(settings=settings, storage=storage, db_file=db_path(data_dir), camera=camera, stop=stop)
    thread = threading.Thread(target=service.run)
    thread.start()
    status = data_dir / CAPTURE_STATUS_FILE
    try:
        deadline = time.time() + 5
        while not status.exists() and time.time() < deadline:
            time.sleep(0.05)
        assert read_capture_status(status, time.time()) == "watching"
    finally:
        stop.set()
        thread.join(timeout=5)
    assert not status.exists()
