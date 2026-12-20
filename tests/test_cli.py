"""The `perch` command's own messages."""

import pytest

from perch.capture.service import CaptureService
from perch.cli import main
from perch.settings import CAPTURE_RESTART_FIELDS, WEB_RESTART_FIELDS, load_settings, setting_names


@pytest.mark.parametrize(
    ("name", "value", "says"),
    [
        ("framerate", "25", "Restart perch-capture for it to take effect"),
        ("pre_roll_s", "4", "Restart perch-capture for it to take effect"),
        ("status_led_gpio", "17", "Restart perch-web for it to take effect"),
        ("post_roll_s", "4", "No restart needed"),
        ("lens_position", "8.5", "No restart needed"),
        ("spaces_bucket", "birds", "No restart needed"),
    ],
)
def test_set_says_whether_a_restart_is_needed(data_dir, conn, capsys, name, value, says):
    assert main(["--data-dir", str(data_dir), "set", name, value]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"Set {name} = ")
    assert says in out
    assert getattr(load_settings(conn), name) == type(getattr(load_settings(conn), name))(value)


def test_set_hides_secrets(data_dir, capsys):
    assert main(["--data-dir", str(data_dir), "set", "spaces_secret", "hunter2"]) == 0
    out = capsys.readouterr().out
    assert "hunter2" not in out
    assert out.startswith("Set spaces_secret = ********. No restart needed")


def test_restart_lists_name_real_settings():
    assert set(CAPTURE_RESTART_FIELDS) | set(WEB_RESTART_FIELDS) <= set(setting_names())
    assert CaptureService.RESTART_FIELDS == CAPTURE_RESTART_FIELDS
