"""The Wi-Fi watchdog and setup mode, driven tick by tick against the simulated Wi-Fi."""

import pytest

from perch.network import NetworkService
from perch.network.sim_wifi import SimWifi
from perch.settings import Settings


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += seconds

    advance = sleep


@pytest.fixture
def world():
    """Returns a function that builds a service; `saved` is the networks Perch already knows."""

    def build(saved=None, **settings):
        clock = Clock()
        wifi = SimWifi(
            portal_address="10.42.0.1", saved=saved, connect_s=2, autoconnect_s=3, now=clock, sleep=clock.sleep
        )
        config = Settings(device_id="feeder", **settings)
        clock_sets = []
        service = NetworkService(
            wifi,
            load_settings=lambda: config,
            set_clock=clock_sets.append,
            clock_synced=lambda: None,
            now=clock,
            sleep=clock.sleep,
        )
        return service, wifi, clock, clock_sets

    return build


HOME = {"Backyard": "birdseed"}


def test_stays_connected(world):
    service, wifi, clock, _ = world(HOME)
    service.tick()
    status = service.status()
    assert status.mode == "connected" and status.ssid == "Backyard" and status.ip
    assert service.hotspot_name.startswith("Perch-Setup-") and len(service.hotspot_name) == 16


def test_new_device_starts_setup_right_away(world):
    service, wifi, clock, _ = world()
    service.tick()
    status = service.status()
    assert status.mode == "setup" and wifi.mode == "hotspot" and wifi.hotspot_ssid == service.hotspot_name
    assert status.setup_reason == "No Wi-Fi network is saved yet"
    assert [n.ssid for n in status.networks][:2] == ["Backyard", "Neighbors"]  # scanned before the hotspot
    assert service.in_setup


def test_lost_network_starts_setup_after_the_delay(world):
    service, wifi, clock, _ = world(HOME, setup_after_s=90)
    service.tick()
    wifi.set_router("Backyard", False)
    service.tick()
    assert service.status().mode == "offline"
    assert service.status().setup_starts_at == clock() + 90
    clock.advance(89)
    service.tick()
    assert service.status().mode == "offline"
    clock.advance(1)
    service.tick()
    assert service.status().mode == "setup"
    assert "No Wi-Fi connection for 90 s" in service.status().setup_reason


def test_short_outage_never_reaches_setup(world):
    service, wifi, clock, _ = world(HOME, setup_after_s=90)
    service.tick()
    wifi.set_router("Backyard", False)
    service.tick()
    clock.advance(30)
    wifi.set_router("Backyard", True)
    clock.advance(3)  # NetworkManager rejoins on its own
    service.tick()
    assert service.status().mode == "connected"
    texts = [e.text for e in service.status().events]
    assert texts[0].startswith("Connected to Backyard (192.168.1.")
    assert "Lost the connection to Backyard" in texts


def test_idle_setup_mode_closes_and_perch_rejoins(world):
    service, wifi, clock, _ = world(HOME, setup_after_s=90, setup_timeout_s=900)
    service.tick()
    wifi.set_router("Backyard", False)
    service.tick()
    clock.advance(90)
    service.tick()
    assert service.status().mode == "setup"
    wifi.set_router("Backyard", True)  # the router comes back, but the radio is busy with the hotspot
    clock.advance(600)
    service.touch()  # someone looked at the setup page
    clock.advance(899)
    service.tick()
    assert service.status().mode == "setup"
    clock.advance(1)
    service.tick()
    assert service.status().mode == "offline" and wifi.mode == "down"
    clock.advance(3)
    service.tick()
    assert service.status().mode == "connected"


def test_wrong_password_returns_to_setup_with_the_reason(world):
    service, wifi, clock, _ = world()
    service.tick()
    service.request_join("Backyard", "wrong-password")
    assert service.status().mode == "joining" and service.status().joining_ssid == "Backyard"
    assert not service.in_setup  # the captive portal steps aside while joining
    service.tick()
    status = service.status()
    assert status.mode == "setup" and wifi.mode == "hotspot"
    assert status.last_error == "Couldn't join Backyard: The password was wrong."
    assert status.setup_reason == "Joining Backyard didn't work"
    assert service.saved() == []


def test_joining_from_setup_mode(world):
    service, wifi, clock, _ = world()
    service.tick()
    started = clock()
    service.request_join("Backyard", "birdseed")
    service.tick()
    status = service.status()
    assert status.mode == "connected" and status.ssid == "Backyard" and status.last_error is None
    assert clock() - started >= service.handoff_s  # the page got out before the hotspot went
    assert [n.ssid for n in service.saved()] == ["Backyard"]
    clock.advance(1000)
    service.tick()
    assert service.status().mode == "connected"


def test_failed_switch_falls_back_to_the_old_network(world):
    service, wifi, clock, _ = world(HOME)
    service.tick()
    service.request_join("Neighbors", "guess-again")
    service.tick()
    assert service.status().mode == "offline"
    assert "password was wrong" in service.status().last_error
    clock.advance(3)
    service.tick()
    assert service.status().mode == "connected" and service.status().ssid == "Backyard"


def test_button_and_dashboard_start_and_leave_setup(world):
    service, wifi, clock, _ = world(HOME)
    service.tick()
    service.request_setup("Setup button held for 5 s")
    service.tick()
    assert service.status().mode == "setup" and service.status().setup_reason == "Setup button held for 5 s"
    service.request_leave_setup()
    service.tick()
    assert service.status().mode == "offline"
    clock.advance(3)
    service.tick()
    assert service.status().mode == "connected"


def test_hotspot_that_drops_is_restarted(world):
    service, wifi, clock, _ = world()
    service.tick()
    wifi.stop_hotspot()
    service.tick()
    assert wifi.mode == "hotspot" and service.status().mode == "setup"
    assert service.status().events[0].problem


def test_adopts_a_hotspot_that_is_already_on(world):
    service, wifi, clock, _ = world(HOME)
    wifi.start_hotspot(service.hotspot_name, "perchsetup")
    service.tick()
    assert service.status().mode == "setup"


def test_rescan_during_setup_keeps_the_earlier_list(world):
    service, wifi, clock, _ = world()
    service.tick()
    before = service.status().networks
    wifi.set_router("Neighbors", False)
    assert service.rescan() == before  # the hotspot blocks scanning; keep what we had


def test_forget(world):
    service, wifi, clock, _ = world({"Backyard": "birdseed", "Garden Shed": ""})
    service.tick()
    service.request_forget("Garden Shed")
    service.tick()
    assert [n.ssid for n in service.saved()] == ["Backyard"]
    assert service.status().events[0].text == "Forgot Garden Shed"


def test_clock_set_from_a_phone_only_when_needed(world):
    service, wifi, clock, clock_sets = world(HOME)
    assert not service.set_clock_from_client(clock() + 30)  # close enough
    assert service.set_clock_from_client(clock() + 3600)
    assert clock_sets == [clock() + 3600]
    service.clock_synced = lambda: True
    assert not service.set_clock_from_client(clock() + 7200)  # the internet's time wins
