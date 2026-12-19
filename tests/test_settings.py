from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from perch.settings import Settings, coerce, load_settings, parse_cli_value, save_settings


def test_defaults_when_nothing_stored(conn):
    s = load_settings(conn)
    assert s.pre_roll_s == 3.0 and s.post_roll_s == 5.0 and s.max_clip_s == 60.0
    assert not s.spaces_configured()


def test_saved_values_override_defaults(conn):
    save_settings(conn, {"post_roll_s": 4, "timezone": "America/Chicago", "motion_region": [0.1, 0.2, 0.5, 0.5]})
    s = load_settings(conn)
    assert s.post_roll_s == 4.0
    assert s.timezone == "America/Chicago"
    assert s.motion_region == [0.1, 0.2, 0.5, 0.5]


@pytest.mark.parametrize(
    "name,value",
    [
        ("timezone", "Mars/Olympus_Mons"),
        ("motion_region", [0.5, 0.5, 0.8, 0.2]),  # runs off the frame
        ("framerate", True),
        ("post_roll_s", "five"),
        ("nonexistent", 1),
        ("pre_roll_s", None),
    ],
)
def test_bad_values_are_refused(name, value):
    with pytest.raises(ValueError):
        coerce(name, value)


def test_cli_values():
    assert parse_cli_value("lens_position", "null") is None
    assert parse_cli_value("lens_position", "5") == 5.0
    assert parse_cli_value("device_id", "feeder-1") == "feeder-1"
    assert parse_cli_value("motion_region", "[0, 0, 1, 1]") == [0.0, 0.0, 1.0, 1.0]


def test_local_time_follows_daylight_saving():
    s = Settings(timezone="America/Chicago")
    summer = datetime(2026, 7, 1, 12, tzinfo=ZoneInfo("UTC")).timestamp()
    winter = datetime(2026, 12, 1, 12, tzinfo=ZoneInfo("UTC")).timestamp()
    assert s.local_time(summer).hour == 7
    assert s.local_time(winter).hour == 6
    assert s.local_midnight(2026, 12, 19) == datetime(2026, 12, 19, 6, tzinfo=ZoneInfo("UTC")).timestamp()


def test_secrets_are_masked():
    assert Settings(spaces_secret="hunter2").public_dict()["spaces_secret"] == "********"
