"""Teilaufgabe 4 (#135): only a fast swipe cuts; resting or slow movements do not -- headless."""

import random

import pytest

import config
from fruit import Fruit
from game import Game
from motion import StrokeTracker
from swipes import feed

W, H = config.WIDTH, config.HEIGHT
CENTRE = (W / 2, H / 2)


def _game(bomb=False):
    g = Game(W, H, rng=random.Random(0))
    f = Fruit(W, H)
    f.is_bomb = bomb
    f.x, f.y, f.radius = CENTRE[0], CENTRE[1], 45
    f.vx = f.vy = f.gravity = 0.0
    g.fruits = [f]
    return g, f


def _play(g, points, fps=30):
    """Feed the points frame by frame through the real update, like the loop."""
    blade, motion = feed([], W)
    for i, p in enumerate(points):
        blade.add(p)
        motion.add(p, 10.0 + i / fps)
        g.update(blade, 1.0 / fps, motion)
    return g


def _across(speed, fps, y=CENTRE[1], lead=1.2):
    """A straight left-to-right pass through the fruit at ``speed`` field widths per second,
    long enough before the fruit for a few frames even at a low frame rate."""
    step = speed * W / fps
    n_before = max(6, int(lead * fps))
    start = CENTRE[0] - step * n_before
    return [(start + step * k, y) for k in range(n_before + 4)]


def test_a_fast_swipe_cuts_the_fruit():
    g, f = _game()
    _play(g, _across(2.5, 30))
    assert f.sliced and g.score == 1


def test_a_swipe_that_jumps_over_the_fruit_between_two_frames_still_cuts():
    g, f = _game()
    _play(g, [(CENTRE[0] - 150, CENTRE[1]), (CENTRE[0] + 150, CENTRE[1])])
    assert f.sliced


@pytest.mark.parametrize("bomb", [False, True])
def test_a_resting_pen_cuts_nothing(bomb):
    g, f = _game(bomb)
    _play(g, [CENTRE] * 60)
    assert not f.sliced and g.score == 0 and not g.game_over


@pytest.mark.parametrize("bomb", [False, True])
def test_a_slow_movement_through_a_fruit_cuts_nothing(bomb):
    g, f = _game(bomb)
    _play(g, _across(config.SLICE_MIN_SPEED * 0.4, 30, lead=0.5)
          + [(CENTRE[0] + 10 * k, CENTRE[1]) for k in range(10)])
    assert not f.sliced and not g.game_over


def test_tracking_noise_of_a_resting_pen_is_no_swipe():
    rng = random.Random(1)
    g, f = _game()
    _play(g, [(CENTRE[0] + rng.randint(-4, 4), CENTRE[1] + rng.randint(-4, 4)) for _ in range(90)])
    assert not f.sliced


def test_the_speed_threshold():
    for factor, cut in ((1.1, True), (0.9, False)):
        g, f = _game()
        _play(g, _across(config.SLICE_MIN_SPEED * factor, 30, lead=0.7))
        assert f.sliced is cut, factor


@pytest.mark.parametrize("fps", [3, 5, 10, 30, 60])
def test_the_decision_does_not_depend_on_the_frame_rate(fps):
    # 3 fps: without a gap limit that follows the frame rate no stroke would ever exist
    fast, f_fast = _game()
    _play(fast, _across(2.0, fps, lead=2.0), fps)
    assert f_fast.sliced, fps
    slow, f_slow = _game()
    _play(slow, _across(0.3, fps, lead=2.0), fps)
    assert not f_slow.sliced, fps


def test_a_reacquired_pen_does_not_cut_across_the_field():
    g, f = _game()
    _play(g, [(40, CENTRE[1]), (40, CENTRE[1]), None, (W - 40, CENTRE[1]), (W - 40, CENTRE[1])])
    assert not f.sliced


def test_without_a_movement_measurement_nothing_is_cut():
    g, f = _game()
    blade, _ = feed([(CENTRE[0] - 100, CENTRE[1]), CENTRE], W)
    g.update(blade, 1 / 30)                      # no StrokeTracker: no speed, no cut
    assert not f.sliced


def test_cut_angle_follows_the_swipe():
    g, f = _game()
    _play(g, [(CENTRE[0], CENTRE[1] - 120), (CENTRE[0], CENTRE[1])])
    assert f.sliced and f.cut_angle == pytest.approx(1.5708, abs=1e-3)   # downwards


# -- the stroke tracker at a low frame rate ----------------------------------------
def test_stroke_survives_a_steadily_low_frame_rate():
    tr = StrokeTracker(W)
    for i in range(10):
        tr.add((100 + 40 * i, 200), 10.0 + 0.4 * i)       # 2.5 fps, gap above CUT_MAX_GAP
    assert tr.segment() is not None and tr.stroke() is not None
