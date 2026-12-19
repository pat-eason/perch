from __future__ import annotations

import json
import socket
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))  # for fake_picamera2

from perch.clips import CLIP_FILE, META_FILE, THUMB_FILE, NewClip, Storage, insert_clip  # noqa: E402
from perch.db import connect, db_path  # noqa: E402


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def storage(data_dir: Path) -> Storage:
    s = Storage(data_dir)
    s.ensure()
    return s


@pytest.fixture
def conn(data_dir: Path):
    c = connect(db_path(data_dir))
    yield c
    c.close()


@pytest.fixture
def add_clip(conn, storage):
    """Create a clip folder with placeholder files, plus its database row."""

    def add(name: str = "20261219_081502-081531", *, started: float | None = None, duration: float = 29.0,
            video: bytes = b"\x00" * 4096, uploaded: bool = False) -> str:
        started = started if started is not None else time.time() - 60
        folder = storage.clip_dir(name)
        folder.mkdir(parents=True)
        (folder / CLIP_FILE).write_bytes(video)
        (folder / THUMB_FILE).write_bytes(b"\xff\xd8\xff\xe0fakejpeg")
        (folder / META_FILE).write_text(json.dumps({"started_ts": started, "ended_ts": started + duration}))
        insert_clip(conn, NewClip(name, started, started + duration, len(video), 0.05, True))
        if uploaded:
            conn.execute(
                "UPDATE clips SET upload_status = 'uploaded', uploaded_at = ?, remote_prefix = ? WHERE name = ?",
                (time.time(), f"test/clips/{name[:4]}/{name[4:6]}/{name[6:8]}/{name}/", name),
            )
        return name

    return add


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def s3_endpoint():
    """A local S3 server (moto), shared by the tests that upload."""
    from perch.sim import S3StandIn

    stand_in = S3StandIn(_free_port())
    endpoint = stand_in.start()
    yield endpoint
    stand_in.stop()
