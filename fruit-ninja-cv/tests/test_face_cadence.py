"""Deterministic #115 scheduling/diagnostic tests without camera or models."""
from types import SimpleNamespace
import numpy as np
import pytest
import main as m
from perf import FrameStats
from test_main_loop import CountingIdentifier, _eye_pose


def loop():
    obj = m.GameLoop.__new__(m.GameLoop)
    obj.cap = SimpleNamespace(index=0)
    obj.mode_session = 0
    obj.face_source = None
    obj.face_skips = 0
    obj.identifier = CountingIdentifier()
    obj.suit_renderer = SimpleNamespace(head=None)
    obj.stats = FrameStats(log=None)
    return obj


def frame():
    f = m.Frame(1/30, 100)
    f.clean = np.zeros((540, 960, 3), np.uint8)
    return f


@pytest.mark.parametrize('change', ['camera', 'mode', 'shape'])
def test_source_change_forces_fresh_detection(change):
    obj = loop()
    obj._detect_face_for_suit(frame(), None)
    obj._detect_face_for_suit(frame(), None)
    f = frame()
    if change == 'camera': obj.cap.index = 1
    if change == 'mode': obj.mode_session += 1
    if change == 'shape': f.clean = np.zeros((270, 480, 3), np.uint8)
    obj._detect_face_for_suit(f, None)
    assert obj.identifier.box_calls == 2 and f.face_box is not None


def test_diagnostics_distinguish_missing_head_eyes_and_regular_refresh():
    obj = loop()
    for i in range(9):
        obj.suit_renderer.head = None if i < 3 else ((100, 100, 60, 80), 0)
        obj._detect_face_for_suit(frame(), _eye_pose(eyes=i >= 6))
    assert obj.stats._counters['face_due_no_head'] == 1
    assert obj.stats._counters['face_due_eyes_invalid'] == 1
    assert obj.stats._counters['face_due_periodic'] == 1
    assert obj.stats._counters['face_suit_skipped'] == 6
    assert obj.stats._counters['face_eyes_invalid'] == 6
    assert obj.stats._counters['face_head_missing'] == 3


def test_scan_result_is_shared_without_duplicate_and_missing_result_stays_none():
    obj = loop()
    f = frame()
    f.face_checked, f.face_box = True, (10, 20, 40, 50)
    obj._detect_face_for_suit(f, None)
    assert obj.identifier.box_calls == 0
    assert f.face_box == (10, 20, 40, 50)
    skipped = frame()
    obj._detect_face_for_suit(skipped, None)
    assert skipped.face_checked and skipped.face_box is None
