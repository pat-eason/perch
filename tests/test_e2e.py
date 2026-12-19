"""End to end on this computer: simulated camera → motion → clip on disk → upload to a
local S3 server → shown and playable in the dashboard. The same wiring `perch sim` uses."""

import json
import threading
import time
import uuid

import av
from fastapi.testclient import TestClient

from perch.capture.service import CaptureService
from perch.capture.sim_camera import SimCamera
from perch.clips import CLIP_FILE, META_FILE, NAME_RE, Storage
from perch.db import connect, db_path
from perch.settings import load_settings, save_settings
from perch.sim import SimControls, point_at_stand_in
from perch.spaces import make_client
from perch.uploader import Uploader
from perch.web.app import create_app


def wait_for(predicate, timeout=40.0, every=0.25):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(every)
    raise AssertionError("timed out waiting")


def test_bird_visit_end_to_end(tmp_path, s3_endpoint):
    data_dir = tmp_path / "perch"
    storage = Storage(data_dir)
    storage.ensure()
    db_file = db_path(data_dir)
    conn = connect(db_file)
    bucket = f"e2e-{uuid.uuid4().hex[:10]}"
    point_at_stand_in(conn, s3_endpoint, bucket)
    save_settings(conn, {"device_id": "e2e-feeder", "pre_roll_s": 1.0, "post_roll_s": 1.5})
    settings = load_settings(conn)

    stop = threading.Event()
    camera = SimCamera(settings, bird_interval_s=None, seed=3)
    capture = CaptureService(settings=settings, storage=storage, db_file=db_file, camera=camera, stop=stop)
    uploader = Uploader(storage=storage, db_file=db_file, stop=stop, poll_s=0.5)
    threads = [threading.Thread(target=capture.run), threading.Thread(target=uploader.run)]
    for t in threads:
        t.start()
    try:
        web = TestClient(create_app(data_dir, sim=SimControls(camera=camera, endpoint=s3_endpoint, bucket=bucket)))
        assert web.post("/login", data={"username": "perchAdmin", "password": "perchPassword"}).status_code == 200

        time.sleep(1.5)  # let motion detection learn the empty scene
        assert web.post("/sim/bird", follow_redirects=False).status_code == 303

        row = wait_for(
            lambda: conn.execute("SELECT * FROM clips WHERE upload_status = 'uploaded'").fetchone()
        )
    finally:
        stop.set()
        for t in threads:
            t.join(timeout=20)

    name = row["name"]
    assert NAME_RE.match(name)
    assert row["duration_s"] > 3

    # The clip on disk is a playable H.264 video that starts before the bird arrived.
    folder = storage.clip_dir(name)
    with av.open(str(folder / CLIP_FILE)) as video:
        assert video.streams.video[0].codec_context.name == "h264"
        frames = sum(1 for _ in video.decode(video=0))
    assert frames >= row["duration_s"] * camera.fps * 0.8
    meta = json.loads((folder / META_FILE).read_text())
    assert meta["device_id"] == "e2e-feeder" and meta["camera"]["backend"] == "sim"

    # It was uploaded to the S3 stand-in under the device's prefix.
    s3 = make_client(load_settings(conn))
    keys = {o["Key"] for o in s3.list_objects_v2(Bucket=bucket)["Contents"]}
    prefix = f"e2e-feeder/clips/{name[:4]}/{name[4:6]}/{name[6:8]}/{name}/"
    assert {prefix + "clip.mp4", prefix + "thumb.jpg", prefix + "meta.json"} <= keys

    # The dashboard lists it, shows it as uploaded, and serves the video.
    page = web.get("/").text
    assert name in page and "Uploaded" in page
    video = web.get(f"/media/{name}/clip.mp4")
    assert video.status_code == 200 and video.headers["content-type"] == "video/mp4"
    assert len(video.content) == (folder / CLIP_FILE).stat().st_size
    conn.close()
