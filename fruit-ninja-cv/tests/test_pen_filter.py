"""Pen point smoothing and gap bridging (#146, Teilaufgabe 3).

Only positions and timestamps go in, so every rule is tested with synthetic sequences.
"""

import math

import pytest

import config
from blade import Blade
from motion import StrokeTracker
from pen_filter import PenFilter

W = 960                     # field width in px (test canvas)
FPS = 30
DT = 1.0 / FPS


def run(filt, points, t0=10.0, dt=DT):
    """Feed ``points`` (None = pen not seen) at a fixed rate, return the outputs."""
    return [filt(p, t0 + i * dt) for i, p in enumerate(points)]


def test_first_measurement_passes_unchanged():
    assert PenFilter(W)((400, 300), 1.0) == (400, 300)


def test_no_pen_at_all_stays_none():
    assert run(PenFilter(W), [None, None, None]) == [None, None, None]


def test_jitter_of_a_resting_pen_is_reduced():
    # the tracker's point dances +-4 px around a pen that does not move
    raw = [(500 + (4 if i % 2 else -4), 300 + (3 if i % 3 else -3)) for i in range(60)]
    out = run(PenFilter(W), raw)[30:]                    # after settling
    spread_raw = max(p[0] for p in raw[30:]) - min(p[0] for p in raw[30:])
    spread_out = max(p[0] for p in out) - min(p[0] for p in out)
    assert spread_out <= spread_raw / 3


def test_fast_swipe_passes_with_little_lag():
    # 2 field widths per second: a clear cut
    v = 2.0 * W
    raw = [(int(100 + v * i * DT), 300) for i in range(12)]
    out = run(PenFilter(W), raw)
    lag = raw[-1][0] - out[-1][0]
    assert 0 <= lag <= 0.015 * W                         # under 15 px at 960 px


def test_short_dropout_holds_the_last_point():
    f = PenFilter(W)
    out = run(f, [(400, 300), (410, 300), None, None, (440, 300)])
    assert out[2] == out[1] and out[3] == out[1]         # bridged: held, not extrapolated
    assert out[4] is not None


def test_bridged_flag_marks_held_frames_only():
    f = PenFilter(W)
    flags = []
    for i, p in enumerate([(400, 300), None, (420, 300)]):
        f(p, 10.0 + i * DT)
        flags.append(f.bridged)
    assert flags == [False, True, False]


def test_long_dropout_ends_the_track_and_restarts_the_filter():
    f = PenFilter(W)
    points = [(400, 300)] * 5 + [None] * 10 + [(700, 200)]
    out = run(f, points)
    assert out[-2] is None                               # 0.3 s without pen: lost
    assert out[-1] == (700, 200)                         # fresh start, no pull to the old spot


def test_impossible_jump_restarts_instead_of_smoothing_across():
    f = PenFilter(W)
    run(f, [(100, 300)] * 5)
    far = (int(100 + config.CUT_MAX_SPEED * W * DT * 2), 300)   # twice the max speed
    assert f(far, 10.0 + 5 * DT) == far


def test_low_frame_rate_still_bridges_one_missing_frame():
    f = PenFilter(W)
    dt = 1.0 / 8                                         # 125 ms per frame
    out = run(f, [(400, 300)] * 6 + [None], dt=dt)
    assert out[-1] is not None


def test_repeated_or_invalid_time_never_raises():
    f = PenFilter(W)
    first = f((400, 300), 1.0)
    assert f((410, 300), 1.0) == first                   # same time: nothing new
    assert f((410, 300), float("nan")) == first
    assert f((410, 300), 0.5) == first                   # backwards


def test_reset_forgets_the_track():
    f = PenFilter(W)
    run(f, [(100, 100)] * 5)
    f.reset()
    assert f((800, 400), 20.0) == (800, 400)


def test_swipe_with_a_dropout_stays_one_cut_for_blade_and_motion():
    # motion blur hides the pen for two frames mid-swipe; before #146 the track ended
    # there and the swipe was split in two
    f, blade, motion = PenFilter(W), Blade(), StrokeTracker(W)
    v = 2.0 * W
    raw = [(int(100 + v * i * DT), 300) for i in range(10)]
    raw[5] = raw[6] = None
    for i, p in enumerate(raw):
        t = 10.0 + i * DT
        point = f(p, t)
        blade.add(point)
        motion.add(point, t)
        if i == 7:                                       # first frame after the gap
            (ax, _), (bx, _) = blade.segment()
            assert bx - ax > 0.1 * W                     # the step across the gap is kept
            assert motion.stroke().speed > config.SLICE_MIN_SPEED


def test_held_point_does_not_move_so_nothing_is_cut_from_it():
    f, blade = PenFilter(W), Blade()
    for i, p in enumerate([(100, 300), (300, 300), None]):
        blade.add(f(p, 10.0 + i * DT))
    a, b = blade.segment()
    assert math.dist(a, b) < 0.05 * W                    # only the filter catching up


@pytest.mark.parametrize("fps", [8, 15, 30, 60])
def test_resting_pen_settles_on_its_position_at_any_frame_rate(fps):
    out = run(PenFilter(W), [(500, 300)] * (fps * 2), dt=1.0 / fps)
    assert out[-1] == (500, 300)
