"""One Euro filter for the pose joints (#100): time-based, scale-free, per joint."""
import numpy as np

from smoothing import OneEuroFilter

RNG = np.random.default_rng(100)
SCALE = 200.0                                    # body size in pixels


def run(filter_, values, rate, start=0.0):
    out = []
    for i, value in enumerate(values):
        out.append(filter_(np.asarray(value, np.float64), start + i / rate, SCALE).copy())
    return np.array(out)


def test_resting_joint_with_noise_is_much_steadier():
    raw = 100 + RNG.normal(0, 3, (90, 1, 2))     # 3 s of a still joint, +-3 px
    out = run(OneEuroFilter(), raw, 30)
    assert out[30:].std(axis=0).max() < raw[30:].std(axis=0).min() * 0.5


def test_fast_movement_passes_with_little_lag():
    # one body size per second: a quick arm swing
    t = np.arange(30) / 30
    raw = np.stack([100 + SCALE * t, np.full_like(t, 50)], axis=1)[:, None, :]
    out = run(OneEuroFilter(), raw, 30)
    assert abs(out[-1, 0, 0] - raw[-1, 0, 0]) < 0.05 * SCALE


def test_result_does_not_depend_on_the_frame_rate():
    def settle(rate):
        t = np.arange(rate + 1) / rate            # one second: half a second of movement,
        x = 100 + 80 * np.minimum(t / 0.5, 1)     # then the joint holds still
        raw = np.stack([x, np.full_like(x, 50)], axis=1)[:, None, :]
        return run(OneEuroFilter(), raw, rate)[-1, 0, 0]
    assert abs(settle(15) - settle(60)) < 4


def test_first_sample_and_restarted_joints_are_taken_as_they_are():
    f = OneEuroFilter()
    first = f(np.array([[10.0, 10.0], [50.0, 50.0]]), 0.0, SCALE).copy()
    assert np.array_equal(first, [[10, 10], [50, 50]])
    f(np.array([[10.0, 10.0], [50.0, 50.0]]), 1 / 30, SCALE)
    out = f(np.array([[90.0, 90.0], [90.0, 90.0]]), 2 / 30, SCALE,
            restart=np.array([False, True]))
    assert np.array_equal(out[1], [90, 90])      # a joint that came back starts fresh
    assert out[0, 0] < 90                        # the tracked one is still filtered


def test_repeated_or_backward_time_changes_nothing():
    f = OneEuroFilter()
    f(np.array([[10.0, 10.0]]), 1.0, SCALE)
    same = f(np.array([[80.0, 80.0]]), 1.0, SCALE).copy()
    back = f(np.array([[80.0, 80.0]]), 0.5, SCALE).copy()
    assert np.array_equal(same, [[10, 10]]) and np.array_equal(back, [[10, 10]])


def test_reset_forgets_the_old_position():
    f = OneEuroFilter()
    f(np.array([[10.0, 10.0]]), 0.0, SCALE)
    f.reset()
    assert np.array_equal(f(np.array([[300.0, 300.0]]), 0.1, SCALE), [[300, 300]])
