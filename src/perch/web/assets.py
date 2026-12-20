"""Cache-busting for the dashboard's static files (CSS, JS, icons).

Pages link them as `/static/style.css?v=<asset version>`, where the version is a short hash of
every file in the static folder. An update that changes any of them changes every URL, so a
phone fetches the new files instead of drawing new pages with old styles, and a file asked for
with the current version can be kept for a year. Anything else is checked with the server
each time (a cheap 304 when it hasn't changed).
"""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path
from urllib.parse import parse_qs

from starlette.responses import Response
from starlette.staticfiles import PathLike, StaticFiles
from starlette.types import Scope

LONG_CACHE = "public, max-age=31536000, immutable"
CHECK_EACH_TIME = "no-cache"


class AssetVersion:
    """A short hash of the contents of the files in a folder.

    Call it to get the current value. The hash is worked out again only when a file's name,
    size or modification time changes, so a call costs a directory listing; that keeps it right
    while the files are edited under a running server (as in `perch sim`) without rereading
    them for every page.
    """

    def __init__(self, directory: PathLike):
        self.directory = Path(directory)
        self._cached: tuple[tuple, str] | None = None  # (stamp, hash): one object, swapped whole

    def __call__(self) -> str:
        files = self._files()
        stamp = tuple((name, st.st_size, st.st_mtime_ns) for name, _path, st in files)
        cached = self._cached
        if cached is None or cached[0] != stamp:
            cached = self._cached = (stamp, self._hash(files))
        return cached[1]

    def _files(self) -> list[tuple[str, Path, os.stat_result]]:
        files = []
        for path in sorted(self.directory.rglob("*")):
            try:
                st = path.stat()
            except FileNotFoundError:  # removed while we looked
                continue
            if stat.S_ISREG(st.st_mode):
                files.append((path.relative_to(self.directory).as_posix(), path, st))
        return files

    @staticmethod
    def _hash(files: list[tuple[str, Path, os.stat_result]]) -> str:
        digest = hashlib.sha256()
        for name, path, _st in files:
            try:
                data = path.read_bytes()
            except FileNotFoundError:
                continue
            digest.update(name.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
        return digest.hexdigest()[:10]


class VersionedStaticFiles(StaticFiles):
    """StaticFiles that sends Cache-Control: long for `?v=<current version>`, no-cache otherwise."""

    def __init__(self, *, directory: PathLike, version: AssetVersion):
        super().__init__(directory=directory)
        self.version = version

    def file_response(
        self,
        full_path: PathLike,
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        response = super().file_response(full_path, stat_result, scope, status_code)
        asked = parse_qs(scope.get("query_string", b"").decode("latin-1")).get("v")
        current = asked == [self.version()]
        response.headers["Cache-Control"] = LONG_CACHE if current else CHECK_EACH_TIME
        return response
