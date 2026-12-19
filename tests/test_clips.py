import json
from datetime import datetime

import pytest

from perch.clips import (
    CLIP_FILE,
    META_FILE,
    choose_name,
    clip_name,
    count_clips,
    delete_clip,
    get_clip,
    is_valid_name,
    list_clips,
    reconcile,
)


def test_clip_name_format():
    start = datetime(2026, 12, 19, 8, 15, 2)
    end = datetime(2026, 12, 19, 8, 15, 31)
    assert clip_name(start, end) == "20261219_081502-081531"


def test_clip_crossing_midnight_keeps_start_date():
    start = datetime(2026, 12, 19, 23, 59, 50)
    end = datetime(2026, 12, 20, 0, 0, 12)
    assert clip_name(start, end) == "20261219_235950-000012"


def test_choose_name_adds_suffix_when_taken():
    taken = {"20261101_013000-013020", "20261101_013000-013020_2"}
    assert choose_name("20261101_013000-013020", taken.__contains__) == "20261101_013000-013020_3"
    assert choose_name("20261101_020000-020010", taken.__contains__) == "20261101_020000-020010"


@pytest.mark.parametrize(
    "name,ok",
    [
        ("20261219_081502-081531", True),
        ("20261219_081502-081531_2", True),
        ("../etc", False),
        ("20261219_081502", False),
        ("20261219_081502-081531/clip.mp4", False),
    ],
)
def test_is_valid_name(name, ok):
    assert is_valid_name(name) is ok


def test_clip_dir_rejects_bad_names(storage):
    with pytest.raises(ValueError):
        storage.clip_dir("../../secret")


def test_list_count_and_delete(conn, storage, add_clip):
    a = add_clip("20261219_081502-081531", started=1000.0)
    b = add_clip("20261219_091502-091531", started=2000.0)
    assert [r["name"] for r in list_clips(conn)] == [b, a]
    assert count_clips(conn, start=1500.0) == 1
    assert delete_clip(conn, storage, a)
    assert get_clip(conn, a) is None
    assert not storage.clip_dir(a).exists()
    assert not delete_clip(conn, storage, a)


def test_reconcile_restores_orphans_and_clears_incoming(conn, storage):
    orphan = storage.clip_dir("20261219_101500-101530")
    orphan.mkdir()
    (orphan / CLIP_FILE).write_bytes(b"x" * 10)
    (orphan / META_FILE).write_text(json.dumps({"started_ts": 100.0, "ended_ts": 130.0, "motion_score": 0.2}))
    half_written = storage.new_incoming()
    (half_written / CLIP_FILE).write_bytes(b"partial")

    assert reconcile(conn, storage) == (1, 1)
    row = get_clip(conn, "20261219_101500-101530")
    assert row["duration_s"] == 30.0 and row["size_bytes"] == 10
    assert list(storage.incoming_dir.iterdir()) == []
    assert reconcile(conn, storage) == (0, 0)  # nothing left to do
