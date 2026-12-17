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


# -- #153: the outfit is a dwell circle like Start and Challenge ----------------------
def test_outfit_circle_overlaps_no_other_menu_circle_and_fits_with_its_label():
    w, h = config.WIDTH, config.HEIGHT
    o = m.outfit_target(w, h)
    for t in m.menu_targets(w, h, True):
        assert _dist(o, t) > o[2] + t[2], (o, t)
    label_y = o[1] + o[2] + m._s(26)
    assert o[0] - o[2] >= 0 and o[0] + o[2] <= w and label_y <= h


def test_menu_draws_the_outfit_circle_with_its_name(monkeypatch):
    texts = []
    monkeypatch.setattr(m, "draw_text", lambda frame, text, *a, **k: texts.append(text))
    w, h = config.WIDTH, config.HEIGHT
    from colors import PINK
    m.draw_menu(np.zeros((h, w, 3), np.uint8), m.menu_start_target(w, h), m.quit_target(w, h),
                PINK, None, 0.0, None, outfit_t=m.outfit_target(w, h), outfit_label="Ritter")
    assert "Outfit: Ritter" in texts


def test_pen_missing_hint_sits_above_the_quit_circle(monkeypatch):
    spots = {}
    monkeypatch.setattr(m, "draw_text", lambda frame, text, org, *a, **k: spots.setdefault(text, org))
    w, h = config.WIDTH, config.HEIGHT
    from colors import PINK
    m.draw_menu(np.zeros((h, w, 3), np.uint8), m.menu_start_target(w, h), m.quit_target(w, h),
                PINK, None, 0.0, None)
    qx, qy, qr = m.quit_target(w, h)
    assert spots["Stift nicht erkannt"][1] < qy - qr       # baseline above the circle
