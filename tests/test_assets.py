import os
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import perch.web.app as web_app
from perch.web.app import create_app
from perch.web.assets import CHECK_EACH_TIME, LONG_CACHE, AssetVersion


def test_asset_version_changes_when_a_static_file_changes(tmp_path):
    (tmp_path / "style.css").write_text("body { color: green; }")
    (tmp_path / "app.js").write_text("console.log(1);")
    version = AssetVersion(tmp_path)
    first = version()
    assert re.fullmatch(r"[0-9a-f]{10}", first)
    assert version() == first

    (tmp_path / "style.css").write_text("body { color: darkgreen; }")
    edited = version()
    assert edited != first

    # Same size, new content: the modification time gives it away.
    st = (tmp_path / "app.js").stat()
    (tmp_path / "app.js").write_text("console.log(2);")
    os.utime(tmp_path / "app.js", ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    assert version() not in {first, edited}

    (tmp_path / "icons.svg").write_text("<svg/>")
    with_icons = version()
    (tmp_path / "icons.svg").unlink()
    assert with_icons != version()


def test_asset_version_follows_content_not_file_times(tmp_path):
    # A reinstall copies the same files with new times: browsers should keep what they have.
    (tmp_path / "style.css").write_text("body {}")
    first = AssetVersion(tmp_path)()
    st = (tmp_path / "style.css").stat()
    os.utime(tmp_path / "style.css", ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    assert AssetVersion(tmp_path)() == first


STATIC = Path(web_app.__file__).parent / "static"
ASSET_URL = re.compile(r"/static/([\w.]+)\?v=([^\"#&]*)")


@pytest.fixture
def client(data_dir, storage, conn):
    return TestClient(create_app(data_dir), base_url="http://perch.test")


@pytest.mark.parametrize("path", ["/login", "/no-such-page"])  # a page, and the error page
def test_pages_link_assets_with_the_static_version(client, path):
    current = AssetVersion(STATIC)()
    html = client.get(path, headers={"accept": "text/html"}).text
    linked = ASSET_URL.findall(html)
    assert {name for name, _v in linked} >= {"style.css", "app.js", "icons.svg", "favicon.png"}
    assert {v for _name, v in linked} == {current}
    assert current != web_app.__version__


def test_versioned_assets_are_cached_long_and_others_checked(client):
    current = AssetVersion(STATIC)()
    fresh = client.get(f"/static/style.css?v={current}")
    assert fresh.status_code == 200
    assert fresh.headers["cache-control"] == LONG_CACHE

    for url in ("/static/style.css", f"/static/style.css?v={web_app.__version__}"):
        response = client.get(url)
        assert response.status_code == 200
        assert response.headers["cache-control"] == CHECK_EACH_TIME

    again = client.get(f"/static/style.css?v={current}", headers={"if-none-match": fresh.headers["etag"]})
    assert again.status_code == 304
    assert again.headers["cache-control"] == LONG_CACHE
