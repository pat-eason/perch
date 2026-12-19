import time
import uuid

import pytest
from botocore.exceptions import ClientError, EndpointConnectionError

from perch.clips import get_clip
from perch.settings import load_settings, save_settings
from perch.sim import point_at_stand_in
from perch.spaces import make_client
from perch.uploader import Uploader, backoff_s


@pytest.fixture
def configured(conn, s3_endpoint):
    bucket = f"test-{uuid.uuid4().hex[:12]}"
    point_at_stand_in(conn, s3_endpoint, bucket)
    save_settings(conn, {"device_id": "feeder"})
    return load_settings(conn)


def test_uploads_pending_clip(conn, storage, add_clip, configured):
    name = add_clip("20261219_081502-081531")
    uploader = Uploader(storage=storage, db_file=None)
    assert uploader.upload_due(conn, configured) == 1

    row = get_clip(conn, name)
    assert row["upload_status"] == "uploaded"
    prefix = "feeder/clips/2026/12/19/20261219_081502-081531/"
    assert row["remote_prefix"] == prefix
    s3 = make_client(configured)
    keys = {o["Key"] for o in s3.list_objects_v2(Bucket=configured.spaces_bucket)["Contents"]}
    assert keys == {prefix + f for f in ("clip.mp4", "thumb.jpg", "meta.json")}
    head = s3.head_object(Bucket=configured.spaces_bucket, Key=prefix + "clip.mp4")
    assert head["ContentType"] == "video/mp4"
    assert uploader.upload_due(conn, configured) == 0  # nothing left


def test_failed_upload_backs_off(conn, storage, add_clip, configured):
    name = add_clip()

    def broken(_settings):
        raise ClientError({"Error": {"Code": "AccessDenied", "Message": "Access Denied"}}, "PutObject")

    uploader = Uploader(storage=storage, db_file=None, client_factory=broken)
    assert uploader.upload_due(conn, configured) == 0
    row = get_clip(conn, name)
    assert row["upload_status"] == "pending" and row["upload_attempts"] == 1
    assert "AccessDenied" in row["upload_error"]
    assert row["next_upload_at"] > time.time() + 20
    assert uploader.upload_due(conn, configured) == 0  # not due yet
    assert backoff_s(1) == 30 and backoff_s(3) == 120 and backoff_s(20) == 3600


def test_offline_waits_without_backing_off(conn, storage, add_clip, configured):
    first, second = add_clip("20261219_081502-081531"), add_clip("20261219_091502-091531")
    online = False

    def factory(settings):
        if not online:
            raise EndpointConnectionError(endpoint_url=settings.spaces_endpoint)
        return make_client(settings)

    uploader = Uploader(storage=storage, db_file=None, client_factory=factory, offline_retry_s=30)
    now = time.time()
    assert uploader.upload_due(conn, configured, now=now) == 0
    for name in (first, second):
        row = get_clip(conn, name)
        assert row["upload_attempts"] == 0 and row["next_upload_at"] == 0  # being offline isn't the clip's fault
    assert get_clip(conn, first)["upload_error"].startswith("Offline")

    online = True
    assert uploader.upload_due(conn, configured, now=now + 10) == 0  # waits out the offline check interval
    assert uploader.upload_due(conn, configured, now=now + 31) == 2  # then the whole backlog goes
    assert uploader.offline_until == 0


def test_waits_when_spaces_not_configured(conn, storage, add_clip):
    add_clip()
    assert Uploader(storage=storage, db_file=None).upload_due(conn, load_settings(conn)) == 0


def test_retention(conn, storage, add_clip):
    now = time.time()
    old_uploaded = add_clip("20261101_080000-080030", started=now - 20 * 86400, uploaded=True)
    old_pending = add_clip("20261101_090000-090030", started=now - 20 * 86400)
    recent = add_clip("20261218_080000-080030", started=now - 86400, uploaded=True)
    disk = {"free": 50, "total": 100}
    uploader = Uploader(storage=storage, db_file=None, disk_usage=lambda _root: (disk["free"], disk["total"]))

    assert uploader.apply_retention(conn, load_settings(conn), now=now) == 1
    assert get_clip(conn, old_uploaded)["local_deleted_at"] is not None
    assert not storage.has_local(old_uploaded)
    assert storage.has_local(old_pending) and storage.has_local(recent)

    # Under 15% free: uploaded clips are removed from the device first.
    uploader.disk_usage = lambda _root: (12, 100)
    uploader.apply_retention(conn, load_settings(conn), now=now)
    assert not storage.has_local(recent)
    assert get_clip(conn, recent)["local_deleted_at"] is not None
    assert storage.has_local(old_pending)  # still above the 5% emergency level

    # Under 5% free: clips not yet uploaded go too, oldest first.
    uploader.disk_usage = lambda _root: (2, 100)
    uploader.apply_retention(conn, load_settings(conn), now=now)
    assert get_clip(conn, old_pending) is None
    assert not storage.has_local(old_pending)
