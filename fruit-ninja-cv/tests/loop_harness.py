"""Run the real game loop headless: fake camera, no window, scripted keys (#41).

Integration tests for things that only show up when several modules work
together in ``main._run_game_loop`` (frame order, camera/mode changes).
"""

import time

import cv2
import numpy as np

import config
import main as m
import yolo_seg
from sound import NullSound


class FakeCamera:
    """Plays a list of frames; ``index`` and ``switch`` like cameras.Camera.

    ``fail_reads``: numbers of the read calls (1-based) that fail.
    """

    is_open = True                       # like cameras.Camera: False once no camera is left

    def __init__(self, frames, index=0, switch_ok=True, fail_reads=()):
        self.frames = list(frames)
        self.index = index
        self.switch_ok = switch_ok
        self.fail_reads = set(fail_reads)
        self.reads = 0
        self.good_reads = 0

    def read(self):
        self.reads += 1
        if self.reads in self.fail_reads:
            return False, None
        frame = self.frames[min(self.good_reads, len(self.frames) - 1)]
        self.good_reads += 1
        return True, frame.copy()

    def switch(self, index):
        if self.switch_ok:
            self.index = index
        return self.switch_ok

    def reopen(self):
        return self.is_open

    def release(self):
        pass


class _FrameClock:
    """Stands in for the ``time`` module in ``main``: ``monotonic()`` advances only
    between frames, by a fixed interval, so frame timestamps do not depend on how
    fast the test machine runs the loop (#99). Everything else is the real module."""

    def __init__(self, interval):
        self.interval = interval
        self.t = 1000.0

    def tick(self):
        self.t += self.interval

    def monotonic(self):
        return self.t

    def __getattr__(self, name):
        return getattr(time, name)


def run_loop(monkeypatch, tmp_path, camera, frames_to_run, keys=None, on_frame=None,
             identifier=None, yolo_start=None, frame_interval=None, camera_indices=None,
             **cfg):
    """Run ``_run_game_loop`` for ``frames_to_run`` frames, then quit.

    ``keys``: {frame_number: keycode}; ``on_frame(n, mouse_cb)`` runs before each
    waitKey (e.g. to click; returning True ends the run); ``cfg`` overrides config values for this run.
    ``yolo_start`` replaces the background thread that loads YOLO; by default
    the model is loaded synchronously so the tests stay deterministic.
    ``frame_interval``: seconds between frames as the loop sees them; by default
    the real clock is used. Set it when a test depends on speeds (pen movement per
    second), which a fast machine would otherwise inflate.
    ``camera_indices``: the cameras found at startup (default: only ``camera``).
    The pen is pink here (``with_pen`` draws pink) unless ``PEN_COLOR`` is given.
    """
    clock = None
    if frame_interval is not None:
        clock = _FrameClock(frame_interval)
        monkeypatch.setattr(m, "time", clock)
    settings = dict(SETTINGS_FILE=str(tmp_path / "settings.json"),
                    HIGHSCORE_FILE=str(tmp_path / "hs.json"),
                    YOLO_ENABLED=False, POSE_ENABLED=False, ASYNC_INFERENCE=False, MIRROR=False, FULLSCREEN=False,
                    PERF_CSV=None, PEN_COLOR="Pink")
    settings.update(cfg)
    for name, value in settings.items():
        monkeypatch.setattr(config, name, value)
    keys = keys or {}
    state = {"n": 0, "mouse": None}

    def wait_key(_delay):
        state["n"] += 1
        if clock is not None:
            clock.tick()
        if on_frame is not None and on_frame(state["n"], state["mouse"]) is True:
            return ord("q")                      # on_frame asked to stop early
        if state["n"] >= frames_to_run:
            return ord("q")
        return keys.get(state["n"], 255)

    monkeypatch.setattr(yolo_seg, "start_loader", yolo_start or (lambda job: job()))
    monkeypatch.setattr(cv2, "imshow", lambda *a: None)
    monkeypatch.setattr(cv2, "namedWindow", lambda *a: None)
    monkeypatch.setattr(cv2, "setWindowProperty", lambda *a: None)
    monkeypatch.setattr(cv2, "destroyWindow", lambda *a: None)
    monkeypatch.setattr(cv2, "setMouseCallback", lambda name, cb: state.__setitem__("mouse", cb))
    monkeypatch.setattr(cv2, "waitKey", wait_key)
    previews = {i: np.zeros((108, 192, 3), np.uint8)
                for i in (camera_indices or [camera.index])}
    m._run_game_loop(camera, NullSound(), previews, identifier)
    return state["n"]


def green_frame(person=True):
    """Canvas-sized frame: green backdrop, optionally a grey 'person' block."""
    frame = np.full((config.HEIGHT, config.WIDTH, 3), (0, 200, 0), np.uint8)
    if person:
        frame[100:, 50:400] = (128, 128, 128)
    return frame


def with_pen(frame, x, y=300, color=(180, 0, 255)):
    """Draw a pink pen (20 x 60 px) centred at (x, y)."""
    out = frame.copy()
    cv2.rectangle(out, (x - 10, y - 30), (x + 10, y + 30), color, -1)
    return out
