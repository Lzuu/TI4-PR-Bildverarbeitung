"""Screen detection and canvas size (#41, CR-08) -- headless, no real display."""

import subprocess
import types

import config
import main


class FakeUser32:
    def __init__(self, w, h):
        self.size = {0: w, 1: h}

    def GetSystemMetrics(self, index):
        return self.size[index]


def test_windows_uses_system_metrics(monkeypatch):
    user32 = FakeUser32(1440, 960)
    monkeypatch.setattr(main, "_windows_user32", lambda: user32)
    assert main.detect_screen_size("win32") == (1440, 960)


def test_windows_failure_falls_back(monkeypatch):
    def broken():
        raise OSError("no user32")
    monkeypatch.setattr(main, "_windows_user32", broken)
    assert main.detect_screen_size("win32") == main.DEFAULT_SCREEN


def test_windows_zero_metrics_fall_back(monkeypatch):
    monkeypatch.setattr(main, "_windows_user32", lambda: FakeUser32(0, 0))
    assert main.detect_screen_size("win32") == main.DEFAULT_SCREEN


def test_mac_reads_system_profiler(monkeypatch):
    out = "Resolution: 3024 x 1964 Retina\n  UI Looks like: 1512 x 982 @ 120.00Hz\n"
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: types.SimpleNamespace(stdout=out))
    assert main.detect_screen_size("darwin") == (1512, 982)


def test_unknown_platform_falls_back():
    assert main.detect_screen_size("linux") == main.DEFAULT_SCREEN


def test_windows_canvas_keeps_screen_aspect():
    # Target device: 1440x960 logical (3:2). Height capped for frame rate.
    w, h = main.canvas_size(1440, 960, "win32")
    assert h == config.MAX_CANVAS_HEIGHT
    assert abs(w / h - 1440 / 960) < 0.01


def test_windows_canvas_small_screen_not_upscaled():
    assert main.canvas_size(800, 480, "win32") == (800, 480)


def test_windows_canvas_is_capped_at_the_reference_height():
    # #97: more pixels cost frame time with the suit; the gameplay is tuned for this height
    assert config.MAX_CANVAS_HEIGHT == config.REF_HEIGHT
    assert main.canvas_size(1920, 1080, "win32") == (960, 540)


def test_mac_canvas_unchanged():
    # macOS keeps the 16:10 usable fullscreen area and the full screen height.
    assert main.canvas_size(1512, 982, "darwin") == (round(982 * config.ASPECT), 982)



# -- #144: zoom -------------------------------------------------------------------
import cv2
import numpy as np

import main as m

def _gradient(h=540, w=960):
    img = np.zeros((h, w, 3), np.uint8)
    img[:, :, 0] = np.linspace(0, 255, w, dtype=np.uint8)[None, :]
    img[:, :, 1] = np.linspace(0, 255, h, dtype=np.uint8)[:, None]
    return img


def test_zoom_100_percent_only_scales_to_the_canvas():
    img = _gradient(1080, 1920)
    out, rect = m.zoom_view(img, 1.0, 960, 540)
    assert out.shape == (540, 960, 3) and rect == (0, 0, 960, 540)
    assert np.array_equal(out, cv2.resize(img, (960, 540)))


def test_zoom_out_shrinks_the_picture_to_the_bottom_centre():
    out, rect = m.zoom_view(_gradient(), 0.5, 960, 540)
    assert rect == (240, 270, 480, 270)                   # half size, centred, on the floor
    assert out[:270].max() == 0 and out[:, :240].max() == 0   # empty border
    assert out[400, 480].any()


def test_zoom_in_shows_the_centre_enlarged():
    img = _gradient()
    out, rect = m.zoom_view(img, 2.0, 960, 540)
    assert rect == (0, 0, 960, 540)
    assert abs(int(out[0, 0, 0]) - int(img[135, 240, 0])) <= 2     # top-left = inner quarter
    assert abs(int(out[539, 959, 1]) - int(img[404, 719, 1])) <= 2


def test_zoom_steps_are_clamped_at_both_ends():
    steps = m.config.ZOOM_STEPS
    assert m.next_zoom(1.0, +1) > 1.0 and m.next_zoom(1.0, -1) < 1.0
    assert m.next_zoom(steps[0], -1) == steps[0] and m.next_zoom(steps[-1], +1) == steps[-1]
    assert m.next_zoom(0.77, +1) in steps                 # an odd saved value snaps to a step



def test_fit_to_span_zooms_until_the_screen_edges_are_the_picture_edges():
    img = _gradient()
    out, rect = m.fit_to_span(img, (200, 760, 40, 540), 960, 540)
    assert rect == (0, 0, 960, 540)
    assert abs(int(out[270, 0, 0]) - int(img[270, 200, 0])) <= 3          # left edge = screen
    assert abs(int(out[270, 959, 0]) - int(img[270, 759, 0])) <= 3        # right edge = screen


def test_fit_to_span_never_leaves_the_camera_picture():
    img = _gradient()
    out, rect = m.fit_to_span(img, (0, 960, 0, 540), 960, 540)            # screen fills all
    assert np.array_equal(out, cv2.resize(img, (960, 540)))
    out, _ = m.fit_to_span(img, (700, 960, 0, 100), 960, 540)            # at the corner
    assert out.shape == (540, 960, 3)
