"""DigitalOcean Spaces, or any S3-compatible store (the simulator uses a local one)."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from .clips import CLIP_FILE, CLIP_FILES, CONTENT_TYPES, META_FILE, THUMB_FILE, Storage
from .settings import Settings

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def remote_prefix(device_id: str, name: str) -> str:
    """`<device id>/clips/YYYY/MM/DD/<clip name>/`."""
    return f"{device_id}/clips/{name[0:4]}/{name[4:6]}/{name[6:8]}/{name}/"


def make_client(settings: Settings) -> Any:
    import boto3
    from botocore.config import Config

    host = urlparse(settings.spaces_endpoint).hostname or ""
    return boto3.session.Session().client(
        "s3",
        endpoint_url=settings.spaces_endpoint,
        region_name=settings.spaces_region or "us-east-1",
        aws_access_key_id=settings.spaces_key,
        aws_secret_access_key=settings.spaces_secret,
        config=Config(
            signature_version="s3v4",
            connect_timeout=10,
            read_timeout=60,
            retries={"max_attempts": 3, "mode": "standard"},
            # Spaces serves buckets as <bucket>.<region>.digitaloceanspaces.com; a local stand-in can't.
            s3={"addressing_style": "path" if host in LOCAL_HOSTS else "virtual"},
            # Only send checksums S3 requires; not every S3-compatible service accepts the newer ones.
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def upload_clip(client: Any, settings: Settings, storage: Storage, name: str) -> str:
    """Upload a clip's files. Returns the key prefix they were stored under."""
    prefix = remote_prefix(settings.device_id, name)
    folder = storage.clip_dir(name)
    # The video goes last, so a clip whose video is in Spaces is complete.
    for filename in (THUMB_FILE, META_FILE, CLIP_FILE):
        path = folder / filename
        if path.exists():
            client.upload_file(
                str(path),
                settings.spaces_bucket,
                prefix + filename,
                ExtraArgs={"ContentType": CONTENT_TYPES[filename], "ACL": "private"},
            )
    return prefix


def delete_remote(client: Any, settings: Settings, prefix: str) -> None:
    client.delete_objects(
        Bucket=settings.spaces_bucket,
        Delete={"Objects": [{"Key": prefix + f} for f in CLIP_FILES], "Quiet": True},
    )


def presigned_url(client: Any, settings: Settings, key: str, expires_s: int = 3600) -> str:
    return client.generate_presigned_url(
        "get_object", Params={"Bucket": settings.spaces_bucket, "Key": key}, ExpiresIn=expires_s
    )
