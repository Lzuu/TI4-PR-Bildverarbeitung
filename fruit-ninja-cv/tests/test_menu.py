"""Tests for the start-menu layout."""

import cv2
import numpy as np
import pytest

import config
import main as m


def test_start_target_is_above_quit_target():
    start = m.menu_start_target(config.WIDTH, config.HEIGHT)
    quit_t = m.quit_target(config.WIDTH, config.HEIGHT)
    assert start[1] < quit_t[1]        # Start sits above Quit, no overlap


# -- Challenge mode in the start menu (#33) -----------------------------------
import math

import numpy as np

from challenge import ChallengeGame
from difficulty import MEDIUM
from game import Game


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def test_challenge_is_a_separate_menu_target_that_overlaps_nothing():
    w, h = config.WIDTH, config.HEIGHT
    c = m.challenge_target(w, h)
    others = [m.menu_start_target(w, h), m.quit_target(w, h), m.player_target(w, h)]
    for o in others:
        assert _dist(c, o) > c[2] + o[2], (c, o)
    assert c[0] - c[2] >= 0 and c[0] + c[2] <= w and c[1] - c[2] >= 0 and c[1] + c[2] <= h


def test_menu_targets_keep_a_fixed_order():
    w, h = config.WIDTH, config.HEIGHT
    with_player = m.menu_targets(w, h, True)
    assert with_player == [m.menu_start_target(w, h), m.quit_target(w, h),
                           m.challenge_target(w, h), m.player_target(w, h)]
    assert m.menu_targets(w, h, False) == with_player[:3]
    assert (m.MENU_START, m.MENU_QUIT, m.MENU_CHALLENGE, m.MENU_PLAYER) == (0, 1, 2, 3)


def test_the_game_mode_decides_which_game_is_created():
    classic = m.new_game(m.MODE_CLASSIC, MEDIUM, None)
    challenge = m.new_game(m.MODE_CHALLENGE, MEDIUM, None)
    assert type(classic) is Game
    assert isinstance(challenge, ChallengeGame)


def test_menu_draws_with_the_challenge_circle():
    w, h = config.WIDTH, config.HEIGHT
    frame = np.zeros((h, w, 3), np.uint8)
    from colors import PINK
    m.draw_menu(frame, m.menu_start_target(w, h), m.quit_target(w, h),
                PINK, m.MENU_CHALLENGE, 0.5, None, m.player_target(w, h), "Leon",
                challenge_t=m.challenge_target(w, h))
    assert frame.any()


# -- PERF-14 (#61): darkening without a black overlay copy ---------------------
@pytest.mark.parametrize("alpha", [0.35, 0.45, 0.5, 0.55, 0.6])
def test_dim_darkens_like_a_black_overlay(alpha):
    frame = np.random.default_rng(4).integers(0, 256, (60, 80, 3), dtype=np.uint8)
    overlay = np.zeros_like(frame)
    expected = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)
    m._dim(frame, alpha)
    assert np.array_equal(frame, expected)


# -- #135: players are told that touching is not enough ------------------------
def test_difficulty_screen_explains_the_swipe(monkeypatch):
    texts = []
    monkeypatch.setattr(m, "draw_text", lambda frame, text, *a, **k: texts.append(text))
    frame = np.zeros((config.HEIGHT, config.WIDTH, 3), np.uint8)
    m.draw_difficulty_screen(frame, m.row_targets(config.WIDTH, config.HEIGHT, 3),
                             m.quit_target(config.WIDTH, config.HEIGHT), None, 0.0, None,
                             (255, 0, 255))
    assert m.SWIPE_HINT in texts



# -- #153: key k cycles through the cameras found at startup --------------------------
def test_next_camera_cycles_through_the_found_cameras():
    assert m.next_camera([0, 1, 2], 1) == 2
    assert m.next_camera([0, 1, 2], 2) == 0          # wraps around
    assert m.next_camera([0, 2], 5) == 0             # unknown current: the first one


def test_next_camera_without_a_second_camera_is_none():
    assert m.next_camera([1], 1) is None
    assert m.next_camera([], 0) is None


# -- #158: outfit choices right of Start, a small "Spieler wechseln" bottom right ------
SCREENS = [(960, 540, 1.0), (1491, 932, 1.73), (1280, 720, 1.33)]


def _label_box(t):
    """Where a circle's caption may be drawn: below the circle, about 50 px high."""
    cx, cy, r = t
    return (cx - m._s(60), cy + r, cx + m._s(60), cy + r + m._s(48))


def _circle_hits_box(t, box):
    cx, cy, r = t
    x0, y0, x1, y1 = box
    nx, ny = min(max(cx, x0), x1), min(max(cy, y0), y1)
    return (cx - nx) ** 2 + (cy - ny) ** 2 < r * r


@pytest.mark.parametrize("w,h,scale", SCREENS)
def test_menu_circles_and_captions_do_not_collide(monkeypatch, w, h, scale):
    monkeypatch.setattr(config, "SCALE", scale)
    ts = m.menu_layout(w, h, True, extras=True)
    assert len(ts) == 4 + 4 + 1                 # Start, Quit, Challenge, Player, 4 outfits, extras
    for i, a in enumerate(ts):
        cx, cy, r = a
        assert cx - r >= 0 and cx + r <= w and cy - r >= 0
        assert _label_box(a)[3] <= h, a        # its caption still fits on screen
        for b in ts[i + 1:]:
            assert _dist(a, b) > a[2] + b[2], (a, b)
    for i, a in enumerate(ts):
        if i == m.MENU_PLAYER:                 # its name sits above, its caption is small
            continue
        for j, b in enumerate(ts):
            if i != j:
                assert not _circle_hits_box(b, _label_box(a)), (a, b)


@pytest.mark.parametrize("w,h,scale", SCREENS)
def test_outfits_sit_right_of_start_and_player_is_small_bottom_right(monkeypatch, w, h, scale):
    monkeypatch.setattr(config, "SCALE", scale)
    sx, sy, sr = m.menu_start_target(w, h)
    outfit_ts = m.outfit_targets(w, h)
    assert len(outfit_ts) == len(m.outfits.CATALOG)
    assert all(x - r > sx + sr for x, y, r in outfit_ts)
    px, py, pr = m.player_target(w, h)
    assert pr < m.challenge_target(w, h)[2] / 2
    assert px > w * 0.75 and py > h * 0.75


def test_extras_switch_is_only_a_target_while_the_chef_is_chosen():
    w, h = config.WIDTH, config.HEIGHT
    assert m.menu_layout(w, h, True, extras=True)[-1] == m.extras_target(w, h)
    assert m.extras_target(w, h) not in m.menu_layout(w, h, True, extras=False)


def test_menu_layout_without_face_id_has_no_player_circle():
    w, h = config.WIDTH, config.HEIGHT
    with_player = m.menu_layout(w, h, True)
    without = m.menu_layout(w, h, False)
    assert without == with_player[:3] + with_player[4:]


def test_pen_missing_hint_sits_above_the_quit_circle(monkeypatch):
    spots = {}
    monkeypatch.setattr(m, "draw_text", lambda frame, text, org, *a, **k: spots.setdefault(text, org))
    w, h = config.WIDTH, config.HEIGHT
    from colors import PINK
    m.draw_menu(np.zeros((h, w, 3), np.uint8), m.menu_start_target(w, h), m.quit_target(w, h),
                PINK, None, 0.0, None)
    qx, qy, qr = m.quit_target(w, h)
    assert spots["Stift nicht erkannt"][1] < qy - qr       # baseline above the circle
