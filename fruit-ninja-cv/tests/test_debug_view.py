"""Debug window (#148): camera picture with the pen position marked -- headless."""

import numpy as np

import config
import main as m
from loop_harness import FakeCamera, green_frame, run_loop, with_pen

H, W = 540, 960
RAW = config.DEBUG_RAW_COLOR
FILTERED = config.DEBUG_POINT_COLOR


def clean():
    return np.full((H, W, 3), 60, np.uint8)


def mask():
    out = np.zeros((H, W), np.uint8)
    out[100:200, 100:200] = 255
    return out


def test_input_picture_is_not_drawn_on():
    picture = clean()
    m.draw_debug_view(picture, mask(), (300, 200), (310, 205), False)
    assert (picture == 60).all()


def test_raw_and_filtered_point_are_marked_in_their_own_colours():
    view = m.draw_debug_view(clean(), mask(), (300, 200), (500, 300), False)
    assert view.shape == (H, W, 3)
    assert tuple(view[200, 300]) == RAW
    assert any(tuple(view[300 + dy, 500]) == FILTERED for dy in range(-12, 13))


def test_colour_mask_is_shown_small_in_the_top_right_corner():
    view = m.draw_debug_view(clean(), mask(), None, None, False)
    k = config.DEBUG_MASK_SHRINK
    x0 = W - W // k
    # the white square of the mask at (100..200) appears scaled into the corner
    assert (view[150 // k, x0 + 150 // k] > 200).all()
    assert (view[H - 5, 5] == 60).all()                 # outside the corner: camera picture


def test_without_mask_the_view_still_works():
    view = m.draw_debug_view(clean(), None, None, None, False)
    assert view.shape == (H, W, 3)


def test_label_differs_for_found_bridged_and_lost():
    assert m.debug_label((300, 200), (300, 200), False) != m.debug_label(None, (300, 200), True)
    assert m.debug_label(None, None, False) == "kein Stift"
    assert "ueberbrueckt" in m.debug_label(None, (300, 200), True)


def test_key_d_shows_the_debug_view_of_the_current_frame(monkeypatch, tmp_path):
    calls = []
    original = m.draw_debug_view

    def recording(picture, *args):
        calls.append(args)
        return original(picture, *args)
    monkeypatch.setattr(m, "draw_debug_view", recording)
    frame = with_pen(green_frame(), 300)
    run_loop(monkeypatch, tmp_path, FakeCamera([frame]), 4, keys={1: ord("d")},
             BG_MODE="greenscreen")
    assert calls                                        # shown after the key press
    _mask, raw, point, _bridged = calls[-1]
    assert raw is not None and point is not None
    assert abs(raw[0] - 300) < 15                        # the pen of THIS frame


def test_without_key_d_no_debug_view_is_drawn(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(m, "draw_debug_view", lambda *a: calls.append(a))
    run_loop(monkeypatch, tmp_path, FakeCamera([green_frame()]), 3, BG_MODE="greenscreen")
    assert calls == []
