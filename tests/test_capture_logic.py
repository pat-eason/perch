import numpy as np

from perch.capture.motion import MotionDetector
from perch.capture.recorder import ClipRecorder

H, W = 180, 320
rng = np.random.default_rng(0)


def scene(square_at: int | None = None, brightness: int = 100) -> np.ndarray:
    frame = np.full((H, W), brightness, np.int16) + rng.normal(0, 3, (H, W)).astype(np.int16)
    if square_at is not None:
        frame[60:120, square_at : square_at + 60] = 220
    return np.clip(frame, 0, 255).astype(np.uint8)


def run(detector: MotionDetector, frames) -> list[bool]:
    return [detector.update(f)[1] for f in frames]


def test_noise_alone_is_not_motion():
    assert not any(run(MotionDetector(), [scene() for _ in range(50)]))


def test_moving_object_triggers_after_a_few_frames():
    d = MotionDetector(trigger_frames=3)
    run(d, [scene() for _ in range(10)])
    results = run(d, [scene(square_at=40 + 10 * i) for i in range(6)])
    assert results[:2] == [False, False]
    assert all(results[2:])


def test_lighting_change_is_not_motion():
    d = MotionDetector()
    run(d, [scene() for _ in range(10)])
    assert not any(run(d, [scene(brightness=160) for _ in range(10)]))


def test_motion_outside_region_is_ignored():
    d = MotionDetector(region=[0.75, 0.0, 0.25, 1.0])  # right quarter only
    run(d, [scene() for _ in range(10)])
    assert not any(run(d, [scene(square_at=20 + 5 * i) for i in range(10)]))


def recorder() -> ClipRecorder:
    return ClipRecorder(post_roll_s=5, min_motion_s=0.5, max_clip_s=60)


def test_clip_stops_after_post_roll_and_is_kept():
    r = recorder()
    assert r.update(0.0, True).start
    for t in (1.0, 2.0, 3.0):
        assert not r.update(t, True).stop
    assert not r.update(7.9, False).stop
    d = r.update(8.0, False)
    assert d.stop and d.keep and not r.recording


def test_brief_blip_is_discarded():
    r = recorder()
    r.update(0.0, True)
    d = r.update(5.0, False)
    assert d.stop and not d.keep


def test_long_visit_is_split_at_max_length():
    r = recorder()
    r.update(0.0, True)
    t = 0.0
    while t < 59.5:
        t += 0.5
        assert not r.update(t, True).stop
    d = r.update(60.0, True)
    assert d.stop and d.keep and d.start and r.recording


def test_finish_stops_an_open_clip():
    r = recorder()
    r.update(0.0, True)
    r.update(2.0, True)
    d = r.finish()
    assert d.stop and d.keep and not r.recording
    assert not r.finish().stop
