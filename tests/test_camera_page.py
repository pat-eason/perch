"""The dashboard's Camera page, and how the capture service follows it."""

import logging
import os
import threading
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from perch.camera_link import (
    PREVIEW_FILE,
    PREVIEW_REQUEST_FILE,
    preview_wanted,
    request_preview,
    settings_fingerprint,
)
from perch.capture.service import CaptureService
from perch.capture.sim_camera import SimCamera, defocus_radius
from perch.db import db_path
from perch.settings import Settings, load_settings, save_settings
from perch.web.app import create_app, focus_distance

JPEG = b"\xff\xd8\xff\xe0preview"


@pytest.fixture
def client(data_dir, storage, conn):
    app = create_app(data_dir, client_factory=lambda _settings: None)
    c = TestClient(app, base_url="http://perch.test")
    return c


def login(client):
    r = client.post(
        "/login", data={"username": "perchAdmin", "password": "perchPassword", "next": "/"}, follow_redirects=False
    )
    assert r.status_code == 303


# -- web ----------------------------------------------------------------------


def test_camera_pages_need_login(client):
    for path in ("/camera", "/camera/preview.jpg"):
        r = client.get(path, follow_redirects=False)
        assert r.status_code == 303, path
    assert client.post("/camera/focus", data={"mode": "auto"}, follow_redirects=False).status_code == 303
    assert client.post("/camera", data={"sensitivity": "1", "trigger_frames": "3"}, follow_redirects=False).status_code == 303


def test_camera_page_renders(client):
    login(client)
    r = client.get("/camera")
    assert r.status_code == 200
    assert 'href="/camera" aria-current="page"' in r.text
    assert "Live view" in r.text and "Waiting for the camera" in r.text
    assert 'id="focus-auto" checked' in r.text  # autofocus by default
    assert 'name="sensitivity"' in r.text and 'value="1.0"' in r.text  # 1% default


def test_preview_is_requested_and_served_when_fresh(client, data_dir):
    login(client)
    r = client.get("/camera/preview.jpg")
    assert r.status_code == 404 and r.headers["cache-control"] == "no-store"
    assert preview_wanted(data_dir, time.time())  # asking turned previews on

    (data_dir / PREVIEW_FILE).write_bytes(JPEG)
    r = client.get("/camera/preview.jpg")
    assert r.status_code == 200
    assert r.content == JPEG
    assert r.headers["content-type"] == "image/jpeg"
    assert r.headers["cache-control"] == "no-store"

    old = time.time() - 60
    os.utime(data_dir / PREVIEW_FILE, (old, old))
    assert client.get("/camera/preview.jpg").status_code == 404  # a stale picture isn't a live view


def test_focus_saves_and_autofocus_clears(client, conn):
    login(client)
    r = client.post("/camera/focus", data={"lens_position": "6.25"})
    assert r.status_code == 200
    assert r.json() == {"lens_position": 6.25, "label": "about 16 cm"}
    assert load_settings(conn).lens_position == 6.25
    assert 'id="focus-auto" checked' not in client.get("/camera").text

    r = client.post("/camera/focus", data={"mode": "auto"})
    assert r.status_code == 200 and r.json()["lens_position"] is None
    assert load_settings(conn).lens_position is None


@pytest.mark.parametrize("value", ["99", "-1", "abc", "", "nan"])
def test_focus_rejects_bad_values(client, conn, value):
    login(client)
    r = client.post("/camera/focus", data={"lens_position": value})
    assert r.status_code == 400 and "error" in r.json()
    assert load_settings(conn).lens_position is None


def test_focus_distance_words():
    assert focus_distance(None) == "autofocus"
    assert focus_distance(0) == "far away"
    assert focus_distance(4.8) == "about 21 cm"
    assert focus_distance(8.5) == "about 12 cm"
    assert focus_distance(0.5) == "about 2.0 m"


def test_motion_settings_save(client, conn):
    login(client)
    r = client.post("/camera", data={"region": "0.1,0.2,0.5,0.6", "sensitivity": "2.5", "trigger_frames": "4"})
    assert r.status_code == 200 and "Saved." in r.text
    s = load_settings(conn)
    assert s.motion_region == [0.1, 0.2, 0.5, 0.6]
    assert s.motion_area_threshold == pytest.approx(0.025)
    assert s.motion_trigger_frames == 4
    assert 'value="0.1,0.2,0.5,0.6"' in r.text

    # A region dragged a hair past the edge is trimmed to fit; blank means the whole picture.
    client.post("/camera", data={"region": "0.9,0.8,0.10004,0.2", "sensitivity": "1", "trigger_frames": "3"})
    x, y, w, h = load_settings(conn).motion_region
    assert x + w <= 1 and y + h <= 1
    client.post("/camera", data={"region": "", "sensitivity": "1", "trigger_frames": "3"})
    assert load_settings(conn).motion_region is None


@pytest.mark.parametrize(
    "form, message",
    [
        ({"region": "1,2,3", "sensitivity": "1", "trigger_frames": "3"}, "four numbers"),
        ({"region": "0.5,0.5,0,0.2", "sensitivity": "1", "trigger_frames": "3"}, "inside the frame"),
        ({"region": "", "sensitivity": "50", "trigger_frames": "3"}, "Sensitivity must be"),
        ({"region": "", "sensitivity": "x", "trigger_frames": "3"}, "Sensitivity must be"),
        ({"region": "", "sensitivity": "1", "trigger_frames": "2.5"}, "Frames in a row"),
        ({"region": "", "sensitivity": "1", "trigger_frames": "0"}, "Frames in a row"),
    ],
)
def test_motion_settings_reject_bad_values(client, conn, form, message):
    login(client)
    r = client.post("/camera", data=form)
    assert r.status_code == 400 and message in r.text
    s = load_settings(conn)
    assert s.motion_region is None and s.motion_area_threshold == 0.01 and s.motion_trigger_frames == 3


def test_focus_post_from_another_site_is_refused(client):
    login(client)
    r = client.post("/camera/focus", data={"mode": "auto"}, headers={"Origin": "http://evil.example"})
    assert r.status_code == 403


# -- capture ------------------------------------------------------------------


def make_service(data_dir, storage, **settings):
    camera = SimCamera(Settings(**settings), bird_interval_s=None, seed=1)
    service = CaptureService(
        settings=Settings(**settings), storage=storage, db_file=db_path(data_dir), camera=camera
    )
    return service, camera


def test_preview_wanted_follows_the_request_file(data_dir, storage):
    now = 1_000_000.0
    assert not preview_wanted(data_dir, now)
    request_preview(data_dir, now)
    assert preview_wanted(data_dir, now + 5)
    assert not preview_wanted(data_dir, now + 60)
    (data_dir / PREVIEW_REQUEST_FILE).write_text("garbage")
    assert not preview_wanted(data_dir, now)


def test_capture_writes_previews_only_when_asked(data_dir, storage):
    service, camera = make_service(data_dir, storage)
    camera.start()
    camera.read_motion_frame()
    now = time.time()
    preview = data_dir / PREVIEW_FILE

    service._write_preview(now)
    assert not preview.exists()

    request_preview(data_dir, now)
    service._write_preview(now + 1)
    assert preview.read_bytes()[:2] == b"\xff\xd8"  # a JPEG
    assert not (data_dir / (PREVIEW_FILE + ".tmp")).exists()


def test_capture_run_writes_and_clears_preview(data_dir, storage):
    service, _ = make_service(data_dir, storage)
    request_preview(data_dir)
    thread = threading.Thread(target=service.run)
    thread.start()
    preview = data_dir / PREVIEW_FILE
    try:
        deadline = time.time() + 5
        while not preview.exists() and time.time() < deadline:
            time.sleep(0.05)
        assert preview.exists()
    finally:
        service.stop.set()
        thread.join(timeout=5)
    assert not preview.exists()


def test_settings_change_applies_while_idle(data_dir, storage, conn):
    service, camera = make_service(data_dir, storage)
    service._settings_seen = settings_fingerprint(conn)
    old_detector = service.detector

    save_settings(conn, {"motion_region": [0.1, 0.2, 0.5, 0.5], "lens_position": 7.0, "motion_trigger_frames": 5})
    service._check_settings(conn, 100.0)

    assert service.settings.motion_region == [0.1, 0.2, 0.5, 0.5]
    assert service.detector is not old_detector
    assert service.detector.region == [0.1, 0.2, 0.5, 0.5]
    assert service.detector.trigger_frames == 5
    assert camera.lens_position == 7.0
    assert service._settle_until > time.time()  # motion is ignored while the lens moves


def test_settings_change_waits_for_the_clip_to_end(data_dir, storage, conn, tmp_path):
    service, camera = make_service(data_dir, storage)
    service._settings_seen = settings_fingerprint(conn)
    service._incoming = tmp_path  # pretend a clip is recording

    save_settings(conn, {"lens_position": 3.0})
    service._check_settings(conn, 100.0)
    assert service.settings.lens_position is None and camera.lens_position is None

    service._incoming = None  # the clip ended
    service._check_settings(conn, 100.5)  # sooner than the next database check: uses what it already read
    assert service.settings.lens_position == 3.0 and camera.lens_position == 3.0


def test_restart_only_settings_are_flagged(data_dir, storage, conn, caplog):
    service, _ = make_service(data_dir, storage)
    service._settings_seen = settings_fingerprint(conn)
    save_settings(conn, {"framerate": 15})
    with caplog.at_level(logging.WARNING):
        service._check_settings(conn, 100.0)
    assert "framerate changed: restart perch-capture" in caplog.text


def test_sim_camera_blurs_out_of_focus():
    assert defocus_radius(None) == 0
    assert defocus_radius(8.5) == 0
    assert defocus_radius(0) == 6

    def detail(lens_position):
        camera = SimCamera(Settings(lens_position=lens_position), bird_interval_s=None, seed=1)
        camera.start()
        frame = camera.read_motion_frame().astype(np.float32)
        return float(np.abs(np.diff(frame, axis=1)).mean())

    assert detail(0.0) < detail(8.5) * 0.7
    assert detail(None) == pytest.approx(detail(8.5))
