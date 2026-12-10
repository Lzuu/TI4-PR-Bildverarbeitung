"""Tests for camera discovery, selection and persistence (issue #31).

All tests use fake captures, so they run without any real camera.
"""

import json

import cv2
import numpy as np

import cameras
import config
import main as m


class FakeCap:
    def __init__(self, frame=None, opens=True):
        self._frame = frame
        self._opens = opens
        self.released = False
        self.props = {}

    def isOpened(self):
        return self._opens and not self.released

    def read(self):
        if self._frame is None or self.released:
            return False, None
        return True, self._frame.copy()

    def set(self, prop, value):
        self.props[prop] = value
        return True

    def get(self, prop):
        return self.props.get(prop, 0)

    def release(self):
        self.released = True


class FakeOpener:
    """Simulates the cameras of a machine: ``{index: frame or None}``."""

    def __init__(self, cams):
        self.cams = cams
        self.opened = []

    def __call__(self, index):
        if index not in self.cams:
            cap = FakeCap(opens=False)
        else:
            cap = FakeCap(self.cams[index])
        self.opened.append(cap)
        return cap


def frame(value=100):
    return np.full((1080, 1920, 3), value, np.uint8)


# --------------------------------------------------------------------------- #
# Discovery
# --------------------------------------------------------------------------- #
def test_probe_finds_only_working_cameras_and_releases_them():
    opener = FakeOpener({0: frame(), 2: frame()})
    found = cameras.probe(range(4), opener)
    assert sorted(found) == [0, 2]
    assert all(cap.released for cap in opener.opened)


def test_probe_skips_camera_without_picture():
    found = cameras.probe(range(2), FakeOpener({0: None, 1: frame()}))
    assert sorted(found) == [1]


def test_probe_returns_small_previews():
    preview = cameras.probe([0], FakeOpener({0: frame()}))[0]
    assert preview.shape[:2] == (cameras.PREVIEW_SIZE[1], cameras.PREVIEW_SIZE[0])


def test_choose_saved_camera_if_it_was_found():
    assert cameras.choose_index(2, 1, [0, 1, 2]) == 2


def test_choose_default_when_saved_camera_is_gone():
    assert cameras.choose_index(3, 1, [0, 1]) == 1


def test_choose_any_found_camera_as_last_resort():
    assert cameras.choose_index(3, 4, [0, 2]) == 0


def test_choose_nothing_without_cameras():
    assert cameras.choose_index(1, 1, []) is None


# --------------------------------------------------------------------------- #
# Opening and switching
# --------------------------------------------------------------------------- #
def test_candidate_order_saved_then_default_then_rest():
    assert cameras.candidate_order(2, 1, 4) == [2, 1, 0, 3]
    assert cameras.candidate_order(None, 1, 3) == [1, 0, 2]
    assert cameras.candidate_order(1, 1, 3) == [1, 0, 2]


def test_open_uses_saved_camera_if_available():
    cam = cameras.Camera(FakeOpener({0: frame(), 2: frame()}))
    assert cam.open_first(cameras.candidate_order(2, 1, 4))
    assert cam.index == 2


def test_open_falls_back_when_saved_camera_is_gone():
    cam = cameras.Camera(FakeOpener({0: frame()}))
    assert cam.open_first(cameras.candidate_order(2, 1, 4))
    assert cam.index == 0


def test_open_fails_without_any_camera():
    cam = cameras.Camera(FakeOpener({}))
    assert not cam.open_first(cameras.candidate_order(None, 1, 3))
    assert cam.index is None


def test_open_requests_full_hd_mjpg():
    opener = FakeOpener({0: frame()})
    cameras.Camera(opener).open_first([0])
    props = opener.opened[0].props
    assert props[cv2.CAP_PROP_FRAME_WIDTH] == 1920
    assert props[cv2.CAP_PROP_FRAME_HEIGHT] == 1080
    assert props[cv2.CAP_PROP_FOURCC] == cv2.VideoWriter_fourcc(*"MJPG")


def test_switch_releases_old_camera():
    opener = FakeOpener({0: frame(10), 2: frame(20)})
    cam = cameras.Camera(opener)
    cam.open_first([0])
    old = cam.cap
    assert cam.switch(2)
    assert cam.index == 2 and old.released
    assert cam.read()[1][0, 0, 0] == 20


# --------------------------------------------------------------------------- #
# Persistence
# --------------------------------------------------------------------------- #


def test_missing_or_corrupt_settings_give_none(tmp_path):
    assert cameras.load_camera_index(str(tmp_path / "fehlt.json")) is None
    bad = tmp_path / "settings.json"
    bad.write_text("kein json")
    assert cameras.load_camera_index(str(bad)) is None


def test_saving_keeps_other_settings(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"anderes": True}))
    cameras.save_camera_index(str(path), 1)
    assert json.loads(path.read_text()) == {"anderes": True, "camera_index": 1}


def test_background_mode_missing_or_corrupt_gives_none(tmp_path):
    assert cameras.load_background_mode(str(tmp_path / "fehlt.json")) is None


def test_camera_index_and_background_mode_coexist(tmp_path):
    path = str(tmp_path / "settings.json")
    cameras.save_camera_index(path, 2)
    cameras.save_background_mode(path, "off")
    assert cameras.load_camera_index(path) == 2          # neither clobbers the other
    assert cameras.load_background_mode(path) == "off"


def test_suit_setting_defaults_to_none_and_round_trips(tmp_path):
    path = str(tmp_path / "settings.json")
    assert cameras.load_suit_on(path) is None            # no file: caller uses its default
    cameras.save_background_mode(path, "greenscreen")
    cameras.save_suit_on(path, False)
    assert cameras.load_suit_on(path) is False
    assert cameras.load_background_mode(path) == "greenscreen"


# --------------------------------------------------------------------------- #
# Menu layout
# --------------------------------------------------------------------------- #
def _overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def test_camera_button_does_not_overlap_pen_colour_button():
    w, h = config.WIDTH, config.HEIGHT
    assert not _overlap(m.camera_button(w, h), m.settings_button(w, h))


def _two_cameras():
    cam = cameras.Camera(FakeOpener({0: frame(10), 2: frame(20)}))
    cam.open_first([0])
    return cam


def test_click_on_camera_button_opens_the_panel():
    w, h = config.WIDTH, config.HEIGHT
    bx, by, bw, bh = m.camera_button(w, h)
    is_open = m.handle_camera_click((bx + 5, by + 5), False, [0, 2], _two_cameras(), w, h)
    assert is_open


def test_click_on_a_tile_switches_and_closes_the_panel(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SETTINGS_FILE", str(tmp_path / "settings.json"))
    w, h = config.WIDTH, config.HEIGHT
    cam = _two_cameras()
    x, y, tw, th = m.camera_tiles(w, h, 2)[1]               # tile of camera 2
    is_open = m.handle_camera_click((x + 5, y + 5), True, [0, 2], cam, w, h)
    assert not is_open and cam.index == 2
    assert cameras.load_camera_index(config.SETTINGS_FILE) == 2


def test_no_camera_button_with_a_single_camera():
    w, h = config.WIDTH, config.HEIGHT
    bx, by, bw, bh = m.camera_button(w, h)
    assert not m.handle_camera_click((bx + 5, by + 5), False, [0], _two_cameras(), w, h)


def test_space_background_reference_is_dropped_after_camera_switch():
    # the empty-background reference belongs to the camera it was taken with
    assert m.reference_still_valid(reference_camera=0, camera_index=0)
    assert not m.reference_still_valid(reference_camera=0, camera_index=2)


def test_guest_circle_on_face_scan_does_not_overlap_camera_button():
    w, h = config.WIDTH, config.HEIGHT
    cx, cy, r = m.guest_target(w, h)
    assert not _overlap((cx - r, cy - r, 2 * r, 2 * r), m.camera_button(w, h))


def test_camera_tiles_fit_on_screen_without_overlap():
    w, h = config.WIDTH, config.HEIGHT
    for n in range(2, 6):
        tiles = m.camera_tiles(w, h, n)
        assert len(tiles) == n
        for i, (x, y, tw, th) in enumerate(tiles):
            assert x >= 0 and y >= 0 and x + tw <= w and y + th <= h
            assert all(not _overlap(tiles[i], t) for t in tiles[i + 1:])


# -- CR-02 (#41): failed camera switches are handled in a controlled way -----
class VanishingOpener(FakeOpener):
    """Camera 0 works for the first open only (e.g. unplugged during the switch)."""

    def __call__(self, index):
        cap = super().__call__(index)
        if index == 0:
            self.cams.pop(0, None)
        return cap


def test_open_skips_a_camera_that_opens_but_delivers_no_picture():
    cam = cameras.Camera(FakeOpener({0: None, 1: frame()}))     # 0 opens, but no image
    assert cam.open_first([0, 1])
    assert cam.index == 1


def test_switch_and_rollback_both_failing_does_not_crash(caplog):
    cam = cameras.Camera(VanishingOpener({0: frame()}))
    assert cam.open_first([0])
    assert not cam.switch(1)                                     # 1 missing, 0 gone too
    ok, img = cam.read()                                         # no AttributeError
    assert not ok and img is None
    assert not cam.is_open
    assert any("no camera" in r.getMessage().lower() for r in caplog.records)


def test_switch_failure_with_working_rollback_keeps_running():
    cam = cameras.Camera(FakeOpener({0: frame(10)}))
    cam.open_first([0])
    assert not cam.switch(5)
    assert cam.is_open and cam.index == 0 and cam.read()[0]


# -- CR-17 (#69): a lost camera can be opened again --------------------------
def test_reopen_brings_a_lost_camera_back():
    opener = VanishingOpener({0: frame()})
    cam = cameras.Camera(opener)
    assert cam.open_first([0])
    assert not cam.switch(1)                          # 1 missing, 0 gone too
    assert not cam.is_open
    assert not cam.reopen()                           # still unplugged
    opener.cams[0] = frame()                          # plugged in again
    assert cam.reopen()
    assert cam.is_open and cam.index == 0 and cam.read()[0]


def test_reopen_of_a_working_camera_changes_nothing():
    cam = cameras.Camera(FakeOpener({0: frame()}))
    cam.open_first([0])
    old = cam.cap
    assert cam.reopen() and cam.cap is old


# -- PERF-13 (#60): read the camera in its own thread, keep only the newest picture --
import threading
import time


class StepCap(FakeCap):
    """Delivers picture n (all pixels = n) each time the test releases one step."""

    def __init__(self, ok=True):
        super().__init__(np.zeros((2, 2, 3), np.uint8))
        self.steps = threading.Semaphore(0)
        self.ok = ok
        self.reads = 0
        self.read_after_release = False

    def read(self):
        if self.released:
            self.read_after_release = True
            return False, None
        if not self.steps.acquire(timeout=2):
            return False, None
        self.reads += 1
        return (True, np.full((2, 2, 3), self.reads, np.uint8)) if self.ok else (False, None)


def _wait_for(condition, seconds=2.0):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.002)


def test_reader_returns_the_newest_picture_and_drops_older_ones():
    cap = StepCap()
    reader = cameras.LatestFrameReader(cap, timeout=1.0)
    try:
        for _ in range(3):
            cap.steps.release()
        _wait_for(lambda: cap.reads == 3)
        ok, image = reader.read()
        assert ok and image[0, 0, 0] == 3          # pictures 1 and 2 are skipped
        cap.steps.release()
        ok, image = reader.read()                  # waits for the next picture
        assert ok and image[0, 0, 0] == 4
    finally:
        cap.steps.release()
        reader.stop()


def test_reader_never_returns_the_same_picture_twice():
    cap = StepCap()
    reader = cameras.LatestFrameReader(cap, timeout=0.05)
    try:
        cap.steps.release()
        assert reader.read()[0]
        assert reader.read() == (False, None)      # no new picture within the timeout
    finally:
        cap.steps.release()
        reader.stop()


def test_reader_passes_a_failed_read_on():
    cap = StepCap(ok=False)
    reader = cameras.LatestFrameReader(cap, timeout=1.0)
    try:
        cap.steps.release()
        assert reader.read() == (False, None)
    finally:
        cap.steps.release()
        reader.stop()


def test_threaded_camera_stops_reading_before_a_switch_releases_it():
    caps = {0: StepCap(), 1: StepCap()}
    camera = cameras.Camera(opener=lambda index: caps[index], threaded=True)
    for cap in caps.values():                      # the first picture when opening
        cap.steps.release()
    assert camera.open_first([0])
    caps[0].steps.release()
    assert camera.read()[0]
    caps[0].steps.release()                        # lets a blocked read finish
    assert camera.switch(1)
    assert caps[0].released and not caps[0].read_after_release
    caps[1].steps.release()
    ok, image = camera.read()
    assert ok and image[0, 0, 0] == 2              # picture 1 was used to open the camera
    caps[1].steps.release()
    camera.release()
    assert caps[1].released and not caps[1].read_after_release



def test_zoom_setting_round_trips_and_rejects_nonsense(tmp_path):
    path = str(tmp_path / "settings.json")
    assert cameras.load_zoom(path) is None
    cameras.save_zoom(path, 0.7)
    assert cameras.load_zoom(path) == 0.7
    cameras.save_zoom(path, -3)
    assert cameras.load_zoom(path) is None
