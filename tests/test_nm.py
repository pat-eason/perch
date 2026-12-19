"""The NetworkManager backend, against a fake nmcli that records what it was asked."""

import pytest

from perch.network import WifiError
from perch.network.nm import HOTSPOT_CONNECTION, NmWifi, friendly_error, split_terse

OLD_UUID = "11111111-1111-1111-1111-111111111111"
NEW_UUID = "22222222-2222-2222-2222-222222222222"
AP_UUID = "33333333-3333-3333-3333-333333333333"
DEVICE_SHOW = ("-t", "-f", "GENERAL.STATE,GENERAL.CONNECTION,IP4.ADDRESS")


class FakeNmcli:
    """Answers nmcli commands from a table of {argument tuple: output or WifiError}."""

    def __init__(self, answers: dict[tuple[str, ...], object]):
        self.answers = answers
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str], timeout: float) -> str:
        assert args[0] == "nmcli"
        self.calls.append(args[1:])
        for key, answer in self.answers.items():
            if tuple(args[1 : 1 + len(key)]) == key:
                if isinstance(answer, Exception):
                    raise answer
                return answer() if callable(answer) else answer
        raise AssertionError(f"unexpected nmcli call: {args[1:]}")

    def called(self, *prefix: str) -> list[list[str]]:
        return [c for c in self.calls if tuple(c[: len(prefix)]) == prefix]


WIFI_LIST = (
    "*:Backyard:72:WPA2\n"
    " :Backyard:40:WPA2\n"  # a second access point for the same network
    " :Garden Shed:31:--\n"
    " ::55:WPA2\n"  # hidden network
    " :Caf\\\\e\\: Two:48:WPA1 WPA2\n"
)


def test_split_terse_handles_escapes():
    assert split_terse("*:My\\:Net:80:WPA2") == ["*", "My:Net", "80", "WPA2"]
    assert split_terse("a\\\\b:c") == ["a\\b", "c"]


def test_link_when_connected():
    nmcli = FakeNmcli({
        DEVICE_SHOW: "GENERAL.STATE:100 (connected)\nGENERAL.CONNECTION:preconfigured\nIP4.ADDRESS[1]:192.168.1.50/24\n",
        ("-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY"): WIFI_LIST,
    })  # fmt: skip
    link = NmWifi(run=nmcli).link()
    assert (link.mode, link.ssid, link.ip, link.signal) == ("client", "Backyard", "192.168.1.50", 72)


def test_link_in_hotspot_and_down():
    hotspot = FakeNmcli({
        DEVICE_SHOW: f"GENERAL.STATE:100 (connected)\nGENERAL.CONNECTION:{HOTSPOT_CONNECTION}\nIP4.ADDRESS[1]:10.42.0.1/24\n",
    })  # fmt: skip
    assert NmWifi(run=hotspot).link().mode == "hotspot"
    down = FakeNmcli({DEVICE_SHOW: "GENERAL.STATE:30 (disconnected)\nGENERAL.CONNECTION:\n"})
    assert NmWifi(run=down).link().mode == "down"
    broken = FakeNmcli({DEVICE_SHOW: WifiError("NetworkManager is not running.")})
    assert NmWifi(run=broken).link().mode == "down"


def test_scan_dedupes_sorts_and_skips_hidden():
    nmcli = FakeNmcli({("-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY"): WIFI_LIST})
    networks = NmWifi(run=nmcli).scan()
    assert [(n.ssid, n.signal, n.security) for n in networks] == [
        ("Backyard", 72, "WPA2"),
        ("Caf\\e: Two", 48, "WPA1 WPA2"),
        ("Garden Shed", 31, ""),
    ]
    assert networks[2].is_open
    assert nmcli.calls[0][-2:] == ["--rescan", "yes"]


def saved_profiles():
    return {
        ("-t", "-f", "UUID,TYPE,NAME", "connection", "show"): (
            f"{OLD_UUID}:802-11-wireless:preconfigured\n"
            f"{AP_UUID}:802-11-wireless:{HOTSPOT_CONNECTION}\n"
            "44444444-4444-4444-4444-444444444444:loopback:lo\n"
        ),
        ("-g", "802-11-wireless.ssid,802-11-wireless.mode", "connection", "show", "uuid", OLD_UUID): "Backyard\ninfrastructure\n",
        ("-g", "802-11-wireless.ssid", "connection", "show", "uuid", OLD_UUID): "Backyard\n",
    }  # fmt: skip


def test_saved_uses_ssids_not_profile_names():
    networks = NmWifi(run=FakeNmcli(saved_profiles())).saved()
    assert [(n.name, n.ssid) for n in networks] == [("preconfigured", "Backyard")]


def test_connect_replaces_the_old_profile_only_after_success():
    nmcli = FakeNmcli({
        **saved_profiles(),
        ("-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY"): WIFI_LIST,
        ("connection", "add"): f"Connection 'Backyard' ({NEW_UUID}) successfully added.\n",
        ("--wait", "45", "connection", "up", "uuid", NEW_UUID): "Connection successfully activated\n",
        ("connection", "delete"): "",
    })  # fmt: skip
    NmWifi(run=nmcli).connect("Backyard", "new-password", hidden=False, timeout_s=45)
    add = nmcli.called("connection", "add")[0]
    assert add[add.index("ssid") + 1] == "Backyard"
    assert add[add.index("wifi-sec.key-mgmt") + 1] == "wpa-psk"
    assert add[add.index("wifi-sec.psk") + 1] == "new-password"
    assert nmcli.called("connection", "delete") == [["connection", "delete", "uuid", OLD_UUID]]


def test_failed_connect_removes_only_the_new_profile():
    nmcli = FakeNmcli({
        **saved_profiles(),
        ("-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY"): WIFI_LIST,
        ("connection", "add"): f"Connection 'Backyard' ({NEW_UUID}) successfully added.\n",
        ("--wait",): WifiError("Connection activation failed: (7) Secrets were required, but not provided."),
        ("connection", "delete"): "",
    })  # fmt: skip
    with pytest.raises(WifiError, match="The password was wrong"):
        NmWifi(run=nmcli).connect("Backyard", "wrong-one", hidden=False, timeout_s=45)
    assert nmcli.called("connection", "delete") == [["connection", "delete", "uuid", NEW_UUID]]


def test_connect_to_open_and_hidden_networks():
    nmcli = FakeNmcli({
        ("-t", "-f", "UUID,TYPE,NAME", "connection", "show"): "",
        ("-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY"): WIFI_LIST,
        ("connection", "add"): f"Connection 'x' ({NEW_UUID}) successfully added.\n",
        ("--wait",): "",
    })  # fmt: skip
    wifi = NmWifi(run=nmcli)
    wifi.connect("Garden Shed", "", hidden=False, timeout_s=45)
    assert "wifi-sec.key-mgmt" not in nmcli.called("connection", "add")[0]
    wifi.connect("Secret Garden", "hidden-pass", hidden=True, timeout_s=45)
    add = nmcli.called("connection", "add")[1]
    assert add[add.index("802-11-wireless.hidden") + 1] == "yes"
    with pytest.raises(WifiError, match="needs a password"):
        wifi.connect("Backyard", "", hidden=False, timeout_s=45)


def test_start_hotspot_settings():
    nmcli = FakeNmcli({
        ("connection", "delete", "id", HOTSPOT_CONNECTION): WifiError("unknown connection 'perch-setup'."),
        ("connection", "add"): f"Connection '{HOTSPOT_CONNECTION}' ({AP_UUID}) successfully added.\n",
        ("--wait", "20", "connection", "up", "id", HOTSPOT_CONNECTION): "",
    })  # fmt: skip
    NmWifi(run=nmcli).start_hotspot("Perch-Setup-A1B2", "perchsetup")
    add = nmcli.called("connection", "add")[0]
    settings = dict(zip(add[2::2], add[3::2]))
    assert settings["ssid"] == "Perch-Setup-A1B2"
    assert settings["802-11-wireless.mode"] == "ap"
    assert settings["ipv4.method"] == "shared" and settings["ipv4.addresses"] == "10.42.0.1/24"
    assert settings["wifi-sec.key-mgmt"] == "wpa-psk" and settings["wifi-sec.psk"] == "perchsetup"
    assert settings["wifi-sec.pmf"] == "disable" and settings["autoconnect"] == "no"


def test_stop_hotspot_when_already_off():
    nmcli = FakeNmcli({("connection", "down"): WifiError("'perch-setup' is not an active connection.")})
    NmWifi(run=nmcli).stop_hotspot()  # no error


def test_hotspot_clients():
    wifi = NmWifi(run=FakeNmcli({}))
    assert wifi.is_hotspot_client("10.42.0.23")
    assert not wifi.is_hotspot_client("10.42.0.1")  # the Pi itself
    assert not wifi.is_hotspot_client("192.168.1.20")
    assert not wifi.is_hotspot_client("testclient")


def test_friendly_errors():
    assert friendly_error("Connection activation failed: (7) Secrets were required, but not provided.") == (
        "The password was wrong."
    )
    assert "2.4 GHz" in friendly_error("No network with SSID 'Backyard' found.")
    assert "too long" in friendly_error("Timeout expired (45 seconds)")
    assert friendly_error("Something else") == "Something else"
