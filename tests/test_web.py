import pytest
from fastapi.testclient import TestClient

from perch.clips import get_clip
from perch.web.app import create_app


class FakeSpaces:
    def __init__(self):
        self.deleted = []

    def delete_objects(self, Bucket, Delete):
        self.deleted.append((Bucket, [o["Key"] for o in Delete["Objects"]]))

    def generate_presigned_url(self, op, Params, ExpiresIn):
        return f"http://spaces.example/{Params['Bucket']}/{Params['Key']}?signed"


class FakeSim:
    endpoint = "http://127.0.0.1:9000"
    bucket = "perch-sim"

    def __init__(self):
        self.birds = 0

    def trigger_bird(self):
        self.birds += 1
        return "cardinal"


@pytest.fixture
def spaces_fake():
    return FakeSpaces()


@pytest.fixture
def client(data_dir, storage, conn, spaces_fake):
    app = create_app(data_dir, client_factory=lambda _settings: spaces_fake)
    return TestClient(app, base_url="http://perch.test")


def login(client, password="perchPassword"):
    return client.post(
        "/login", data={"username": "perchAdmin", "password": password, "next": "/"}, follow_redirects=False
    )


def test_pages_need_login(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login?next=/"
    r = client.get("/media/20261219_081502-081531/clip.mp4", follow_redirects=False)
    assert r.status_code == 303


def test_default_login_and_banner(client):
    assert login(client, "wrong").status_code == 401
    r = login(client)
    assert r.status_code == 303 and "perch_session" in r.cookies
    page = client.get("/")
    assert page.status_code == 200
    assert "using the default password" in page.text
    assert "No clips" in page.text


def test_clip_list_detail_and_video(client, add_clip):
    name = add_clip(video=bytes(range(256)) * 40)
    login(client)
    assert name in client.get("/").text
    detail = client.get(f"/clips/{name}")
    assert detail.status_code == 200 and f"/media/{name}/clip.mp4" in detail.text

    # Browsers (Safari in particular) need range requests to play video.
    r = client.get(f"/media/{name}/clip.mp4", headers={"Range": "bytes=0-99"})
    assert r.status_code == 206 and len(r.content) == 100
    assert r.headers["content-type"] == "video/mp4"

    r = client.get(f"/media/{name}/clip.mp4?download=1")
    assert 'filename="20261219_081502-081531.mp4"' in r.headers["content-disposition"]

    assert client.get("/clips/not-a-clip", headers={"Accept": "text/html"}).status_code == 404
    assert client.get(f"/media/{name}/secret.key").status_code == 404


def test_remote_only_clip_redirects_to_spaces(client, conn, storage, add_clip):
    from perch.settings import save_settings

    save_settings(conn, {"spaces_endpoint": "https://x", "spaces_bucket": "b", "spaces_key": "k", "spaces_secret": "s"})
    name = add_clip(uploaded=True)
    storage.remove_local(name)
    login(client)
    r = client.get(f"/media/{name}/clip.mp4", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"].startswith("http://spaces.example/b/")


def test_delete_removes_local_and_remote(client, conn, storage, add_clip, spaces_fake):
    from perch.settings import save_settings

    save_settings(conn, {"spaces_endpoint": "https://x", "spaces_bucket": "b", "spaces_key": "k", "spaces_secret": "s"})
    name = add_clip(uploaded=True)
    login(client)
    r = client.post(f"/clips/{name}/delete", follow_redirects=False)
    assert r.status_code == 303
    assert get_clip(conn, name) is None and not storage.clip_dir(name).exists()
    assert spaces_fake.deleted and spaces_fake.deleted[0][1][0].endswith("/clip.mp4")


def test_change_password(client):
    login(client)
    r = client.post("/account/password", data={"current": "nope", "new": "birdsbirds", "confirm": "birdsbirds"})
    assert r.status_code == 400
    r = client.post("/account/password", data={"current": "perchPassword", "new": "birdsbirds", "confirm": "birdsbirds"})
    assert r.status_code == 200 and "Password changed" in r.text
    assert "using the default password" not in client.get("/").text  # new session still works
    client.cookies.clear()
    assert login(client).status_code == 401
    assert login(client, "birdsbirds").status_code == 303


def test_login_rate_limit(client):
    for _ in range(5):
        assert login(client, "wrong").status_code == 401
    assert login(client).status_code == 429


def test_cross_site_post_refused(client):
    login(client)
    r = client.post("/logout", headers={"Origin": "http://evil.example"}, follow_redirects=False)
    assert r.status_code == 403


def test_activity_and_system_pages(client, add_clip):
    add_clip()
    login(client)
    activity = client.get("/activity")
    assert activity.status_code == 200 and "Visits per day" in activity.text
    system = client.get("/system")
    assert system.status_code == 200 and "Storage and uploads" in system.text
    assert client.get("/api/latest").json() == {"name": "20261219_081502-081531"}


def test_sim_button(data_dir, storage):
    sim = FakeSim()
    client = TestClient(create_app(data_dir, sim=sim), base_url="http://perch.test")
    login(client)
    assert "Send a bird" in client.get("/").text
    r = client.post("/sim/bird", headers={"Referer": "http://perch.test/activity"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/activity"
    assert sim.birds == 1


def test_sim_button_absent_without_sim(client):
    login(client)
    assert "Send a bird" not in client.get("/").text
    assert client.post("/sim/bird", follow_redirects=False).status_code == 404
