"""The Wi-Fi page, the captive portal and the simulator's Wi-Fi controls."""

from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

from perch.network import NetworkService
from perch.network.sim_wifi import SimNetwork, SimWifi, default_networks
from perch.settings import load_settings
from perch.web.app import create_app


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += seconds


@dataclass
class Sim:
    wifi: SimWifi
    endpoint: str = "http://127.0.0.1:9000"
    bucket: str = "perch-sim"

    def trigger_bird(self) -> str:
        return "cardinal"


@pytest.fixture
def setup(data_dir, storage, conn):
    """A Perch with the simulated Wi-Fi. Call it with the saved networks; it returns (client, service, wifi, clock)."""

    def build(saved=None, networks=None, sim=False):
        clock = Clock()
        wifi = SimWifi(
            portal_address="10.42.0.1",
            saved=saved,
            networks=networks,
            connect_s=2,
            autoconnect_s=3,
            now=clock,
            sleep=clock.sleep,
        )
        clock_sets = []
        service = NetworkService(
            wifi,
            load_settings=lambda: load_settings(conn),
            set_clock=clock_sets.append,
            clock_synced=lambda: None,
            now=clock,
            sleep=clock.sleep,
        )
        service.clock_sets = clock_sets
        app = create_app(data_dir, network=service, sim=Sim(wifi) if sim else None)
        client = TestClient(app, base_url="http://10.42.0.1")
        service.tick()
        return client, service, wifi, clock

    return build


def login(client, next="/"):
    return client.post("/login", data={"username": "perchAdmin", "password": "perchPassword", "next": next})


def test_captive_portal_sends_phones_to_the_wifi_page(setup):
    client, service, wifi, clock = setup()  # no saved network: straight into setup mode
    assert service.status().mode == "setup"
    for host, path in [
        ("captive.apple.com", "/hotspot-detect.html"),
        ("connectivitycheck.gstatic.com", "/generate_204"),
        ("www.msftconnecttest.com", "/connecttest.txt"),
    ]:
        r = client.get(path, headers={"Host": host}, follow_redirects=False)
        assert r.status_code == 302 and r.headers["location"] == "http://10.42.0.1/wifi", host

    # The portal itself is served normally, starting with the login.
    r = client.get("/wifi", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login?next=/wifi"
    page = client.get("/login?next=/wifi")
    assert "Log in to set up Perch" in page.text


def test_captive_portal_only_in_setup_mode(setup):
    client, service, wifi, clock = setup({"Backyard": "birdseed"})
    assert service.status().mode == "connected"
    r = client.get("/hotspot-detect.html", headers={"Host": "captive.apple.com"}, follow_redirects=False)
    assert r.status_code == 404


def test_captive_portal_ignores_clients_not_on_the_hotspot(setup):
    client, service, wifi, clock = setup()
    wifi.is_hotspot_client = lambda ip: False  # e.g. someone on the Pi's Ethernet port
    r = client.get("/hotspot-detect.html", headers={"Host": "captive.apple.com"}, follow_redirects=False)
    assert r.status_code == 404


def test_portal_use_keeps_setup_mode_open(setup):
    client, service, wifi, clock = setup()
    opened = service.last_activity
    clock.t += 600
    client.get("/login")
    assert service.last_activity == opened + 600


def test_wifi_page_lists_networks_safely(setup):
    networks = default_networks() + [SimNetwork("<b>sneaky</b>", "password1", 60)]
    client, service, wifi, clock = setup(networks=networks)
    login(client)
    page = client.get("/wifi").text
    assert service.hotspot_name in page and "perchsetup" in page
    assert "Backyard" in page and "Garden Shed" in page
    assert "&lt;b&gt;sneaky&lt;/b&gt;" in page and "<b>sneaky</b>" not in page
    assert "Setup mode" in page


@pytest.mark.parametrize(
    "form, problem",
    [
        ({}, "Pick a network"),
        ({"ssid": "Backyard", "password": "short"}, "8 to 63 characters"),
        ({"ssid": "Backyard"}, "Backyard needs a password"),
        ({"ssid": "__other__", "other_ssid": "x" * 33}, "at most 32 bytes"),
        ({"ssid": "Backyard", "password": "birdseed", "timezone": "Mars/Base"}, "Unknown time zone"),
    ],
)
def test_join_form_checks(setup, form, problem):
    client, service, wifi, clock = setup()
    login(client)
    r = client.post("/wifi/join", data=form)
    assert r.status_code == 400 and problem in r.text
    assert service.status().mode == "setup"


def test_join_from_setup_mode(setup, conn):
    client, service, wifi, clock = setup()
    login(client, "/wifi")
    r = client.post(
        "/wifi/join",
        data={
            "ssid": "Backyard",
            "password": "birdseed",
            "timezone": "America/Chicago",
            "client_time_ms": str(int((clock() + 7200) * 1000)),
        },
    )
    assert r.status_code == 200 and "Joining Backyard" in r.text and "its setup hotspot" in r.text
    assert client.get("/api/wifi").json()["mode"] == "joining"
    assert load_settings(conn).timezone == "America/Chicago"
    assert service.clock_sets == [clock() + 7200]

    service.tick()
    state = client.get("/api/wifi").json()
    assert state["mode"] == "connected" and state["ssid"] == "Backyard" and state["last_error"] is None
    page = client.get("/wifi").text
    assert "Connected to Backyard" in page and "Forget" in page


def test_wrong_password_shows_the_reason(setup):
    client, service, wifi, clock = setup()
    login(client)
    client.post("/wifi/join", data={"ssid": "Backyard", "password": "not-the-one"})
    service.tick()
    assert client.get("/api/wifi").json()["mode"] == "setup"
    assert "Couldn&#39;t join Backyard: The password was wrong." in client.get("/wifi").text


def test_hidden_network(setup):
    client, service, wifi, clock = setup()
    login(client)
    client.post("/wifi/join", data={"ssid": "__other__", "other_ssid": "Hideaway", "password": "whatever1"})
    service.tick()
    assert "Couldn't find that network" in service.status().last_error


def test_start_and_leave_setup_from_the_dashboard(setup):
    client, service, wifi, clock = setup({"Backyard": "birdseed"})
    login(client)
    r = client.post("/wifi/setup")
    assert r.status_code == 200 and service.hotspot_name in r.text and "perchsetup" in r.text
    service.tick()
    assert service.status().mode == "setup"
    assert "Wi-Fi setup mode" in client.get("/").text  # banner on other pages
    client.post("/wifi/setup/stop")
    service.tick()
    assert service.status().mode == "offline"


def test_forget_and_scan(setup):
    client, service, wifi, clock = setup({"Backyard": "birdseed"})
    login(client)
    assert client.post("/wifi/scan", follow_redirects=False).status_code == 303
    client.post("/wifi/forget", data={"ssid": "Backyard"})
    service.tick()
    assert service.saved() == []


def test_without_network_management(data_dir, storage):
    client = TestClient(create_app(data_dir), base_url="http://perch.test")
    login(client)
    assert "isn't managing Wi-Fi" in client.get("/wifi").text
    assert client.get("/api/wifi").status_code == 404
    assert client.post("/wifi/join", data={"ssid": "x"}).status_code == 404


def test_simulator_controls(setup):
    client, service, wifi, clock = setup({"Backyard": "birdseed"}, sim=True)
    login(client)
    page = client.get("/wifi").text
    assert "Simulated Wi-Fi" in page and "Hold the setup button" in page
    client.post("/sim/wifi/router", data={"ssid": "Backyard", "up": "0"})
    assert not wifi.networks["Backyard"].up
    service.tick()
    assert service.status().mode == "offline"
    client.post("/sim/wifi/button")
    service.tick()
    assert service.status().setup_reason == "Setup button held for 5 s"
    assert client.post("/sim/wifi/router", data={"ssid": "Nope", "up": "1"}).status_code == 404
