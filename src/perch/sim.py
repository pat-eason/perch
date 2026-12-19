"""`perch sim`: the whole system on your computer, no Raspberry Pi needed.

One process runs:
- the capture service with the simulated camera (cartoon birds at random, or on demand)
- the uploader, pointed at a local S3 server standing in for DigitalOcean Spaces
- the dashboard, with a "Send a bird" button

Clips, the database and settings are real files in the data folder (./var/sim by default).
The S3 stand-in keeps uploads in memory, so it starts empty each run; clips already on
disk are queued to upload again at startup.
"""

from __future__ import annotations

import logging
import shutil
import socketserver
import sqlite3
import threading
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .capture.service import CaptureService
from .capture.sim_camera import SimCamera
from .clips import Storage
from .db import connect, db_path
from .settings import load_settings, save_settings
from .uploader import Uploader

log = logging.getLogger(__name__)

SIM_BUCKET = "perch-sim"
SIM_KEY = "perch-sim"
SIM_SECRET = "perch-sim"


@dataclass
class SimControls:
    """What the dashboard can do in simulation mode."""

    camera: SimCamera
    endpoint: str
    bucket: str = SIM_BUCKET

    def trigger_bird(self) -> str:
        return self.camera.trigger_bird()


class S3StandIn:
    """A local S3-compatible server (moto) playing the part of DigitalOcean Spaces."""

    def __init__(self, port: int, host: str = "127.0.0.1"):
        self.host, self.port = host, port
        self._server: Any = None
        self._thread: threading.Thread | None = None

    @property
    def endpoint(self) -> str:
        return f"http://{self.host}:{self.port}"

    def start(self) -> str:
        try:
            from moto.moto_server.werkzeug_app import (
                DomainDispatcherApplication,
                MotoRequestHandler,
                create_backend_app,
            )
            from werkzeug.serving import ThreadedWSGIServer
        except ImportError as exc:
            raise SystemExit("The simulator needs moto: pip install -e '.[sim]'") from exc

        class QuickServer(ThreadedWSGIServer):
            def server_bind(self) -> None:
                # Python's HTTP server looks up the hostname for the address here (reverse
                # DNS), which takes ~35 s on some networks. The name isn't needed.
                socketserver.TCPServer.server_bind(self)
                self.server_name, self.server_port = str(self.server_address[0]), self.server_address[1]

        app = DomainDispatcherApplication(create_backend_app)
        self._server = QuickServer(self.host, self.port, app, handler=MotoRequestHandler)
        self._thread = threading.Thread(target=self._server.serve_forever, name="s3-stand-in", daemon=True)
        self._thread.start()
        return self.endpoint

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None


def point_at_stand_in(conn: sqlite3.Connection, endpoint: str, bucket: str = SIM_BUCKET) -> None:
    """Configure uploads for the stand-in, create the bucket, and re-queue clips on disk."""
    from botocore.exceptions import ClientError

    from .spaces import make_client

    save_settings(
        conn,
        {
            "spaces_endpoint": endpoint,
            "spaces_region": "us-east-1",
            "spaces_bucket": bucket,
            "spaces_key": SIM_KEY,
            "spaces_secret": SIM_SECRET,
        },
    )
    try:
        make_client(load_settings(conn)).create_bucket(Bucket=bucket)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
            raise
    conn.execute(
        "UPDATE clips SET upload_status = 'pending', upload_attempts = 0, upload_error = NULL,"
        " next_upload_at = 0, uploaded_at = NULL, remote_prefix = NULL WHERE local_deleted_at IS NULL"
    )


def _guarded(target: Callable[[], None], name: str, stop: threading.Event) -> Callable[[], None]:
    def run() -> None:
        try:
            target()
        except Exception:  # noqa: BLE001 - report and shut the sim down
            log.exception("%s crashed; stopping the simulator", name)
            stop.set()

    return run


def run_sim(
    *,
    data_dir: Path,
    host: str = "127.0.0.1",
    port: int = 8080,
    s3_port: int = 9000,
    bird_interval_s: float = 45.0,
    video: Path | None = None,
    fresh: bool = False,
) -> None:
    import uvicorn

    from .web.app import create_app

    data_dir = Path(data_dir)
    if fresh and data_dir.exists():
        shutil.rmtree(data_dir)
    storage = Storage(data_dir)
    storage.ensure()
    db_file = db_path(data_dir)

    s3 = S3StandIn(s3_port)
    endpoint = s3.start()
    with closing(connect(db_file)) as conn:
        point_at_stand_in(conn, endpoint)
        settings = load_settings(conn)

    stop = threading.Event()
    camera = SimCamera(settings, bird_interval_s=bird_interval_s, video=video)
    capture = CaptureService(settings=settings, storage=storage, db_file=db_file, camera=camera, stop=stop)
    uploader = Uploader(storage=storage, db_file=db_file, stop=stop, poll_s=2.0)
    threads = [
        threading.Thread(target=_guarded(capture.run, "Capture", stop), name="capture", daemon=True),
        threading.Thread(target=_guarded(uploader.run, "Uploader", stop), name="uploader", daemon=True),
    ]
    for t in threads:
        t.start()

    app = create_app(data_dir, sim=SimControls(camera=camera, endpoint=endpoint))
    birds = f"a bird about every {bird_interval_s:g}s" if bird_interval_s > 0 else "birds only when you send one"
    print(
        "\nPerch simulator\n"
        f"  Dashboard:   http://{host}:{port}   (perchAdmin / perchPassword)\n"
        f"  Camera:      simulated, {birds}\n"
        f"  S3 stand-in: {endpoint}   bucket {SIM_BUCKET}  (browse it at {endpoint}/moto-api/)\n"
        f"  Data folder: {data_dir.resolve()}\n"
        "Press Ctrl+C to stop.\n",
        flush=True,
    )
    try:
        config = uvicorn.Config(app, host=host, port=port, log_level="warning")
        server = uvicorn.Server(config)
        watcher = threading.Thread(target=lambda: (stop.wait(), setattr(server, "should_exit", True)), daemon=True)
        watcher.start()
        server.run()
    finally:
        stop.set()
        for t in threads:
            t.join(timeout=15)
        s3.stop()
        print(f"Simulator stopped. {capture.clips_saved} clip(s) recorded, {uploader.uploaded} uploaded.")
