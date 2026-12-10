"""Camera-independent acceptance tests for #34; real timestamps, not frame counts.

Power-ups exist only in the challenge mode (#126); the mechanics are tested there."""
import math
import random

import pytest

from blade import Blade
from swipes import swipe
from game import Game
from challenge import ChallengeGame
from fruit import Fruit
from powerups import PowerUps, PowerFruit, SLOW, DOUBLE, SHIELD
from circle_gesture import CircleGesture


def circle(fps=30, radius=100, turns=1, reverse=False, noise=0, start=0):
    rng = random.Random(7)
    n = round(fps * 1.4)
    return [((480 + radius * math.cos(a) + rng.uniform(-noise, noise),
              270 + radius * math.sin(a) + rng.uniform(-noise, noise)), start + i / fps)
            for i in range(n + 1)
            for a in [(i / n) * math.tau * turns * (-1 if reverse else 1)]]


@pytest.mark.parametrize('fps', [8, 15, 30, 60, 120])
@pytest.mark.parametrize('reverse', [False, True])
def test_circle_across_rates_and_directions(fps, reverse):
    detector = CircleGesture(960)
    assert sum(detector.add(p, t) for p, t in circle(fps, reverse=reverse, noise=2)) == 1


@pytest.mark.parametrize('path', [circle(radius=5), circle(turns=.6),
                                [((i * 10, 200), i / 30) for i in range(40)]])
def test_jitter_open_arc_and_straight_cut_do_not_activate(path):
    detector = CircleGesture(960)
    assert not any(detector.add(p, t) for p, t in path)


@pytest.mark.parametrize('fault', ['lost', 'gap', 'jump', 'backwards', 'nan'])
def test_broken_track_cannot_finish_old_circle(fault):
    detector = CircleGesture(960)
    path = circle()
    for p, t in path[:22]:
        assert not detector.add(p, t)
    if fault == 'lost':
        detector.add(None, .72)
    elif fault == 'gap':
        path = [(p, t + 1) for p, t in path]
    elif fault == 'jump':
        detector.add((9000, 9000), .72)
    elif fault == 'backwards':
        detector.add((400, 200), 0)
    else:
        detector.add((float('nan'), 200), .72)
    assert not any(detector.add(p, t) for p, t in path[22:])


@pytest.mark.parametrize('kind,duration', [(SLOW, 3), (DOUBLE, 5), (SHIELD, 8)])
def test_inventory_activation_and_real_expiry(kind, duration):
    power = PowerUps()
    power.tick(100)
    assert power.collect(kind)
    assert not power.collect(SLOW)
    assert power.activate()
    assert power.slot is None and power.active == kind
    assert not power.activate() and not power.collect(SLOW)
    power.tick(100 + duration - .1)
    assert power.remaining == pytest.approx(.1)
    power.tick(100 + duration)
    assert power.active is None and power.remaining == 0
    assert power.collect(SLOW)
    power.reset()
    assert power.slot is None and power.active is None


def at(x=400, y=250, bomb=False):
    f = Fruit(960, 540, rng=random.Random(3))
    f.x, f.y, f.vx, f.vy, f.is_bomb = x, y, 100, -100, bomb
    return f


def test_shield_consumes_once_and_does_not_protect_misses():
    game = ChallengeGame(960, 540)
    game.powerups.collect(SHIELD)
    game.powerups.activate()
    blade, motion = swipe((400, 250), 960)
    game.fruits = [at(bomb=True)]
    game.update(blade, 0, motion)
    assert not game.game_over and game.powerups.active is None
    game.fruits = [at(y=700)]
    game.fruits[0].vy = 100
    lives = game.lives
    game.update(Blade(), 0)
    assert game.lives == lives - 1
    game.fruits = [at(bomb=True)]
    game.update(blade, 0, motion)
    assert game.game_over


def test_slow_physics_double_scoring_and_clear_on_game_over():
    game = ChallengeGame(960, 540)
    fruit = at()
    game.fruits = [fruit]
    game.powerups.collect(SLOW)
    game.powerups.activate()
    game.update(Blade(), .1)
    assert fruit.x == pytest.approx(405)
    game.powerups.reset()
    game.powerups.collect(DOUBLE)
    game.powerups.activate()
    blade, motion = swipe(fruit.center, 960)
    game.update(blade, 0, motion)
    assert game.score == 2
    game._end_game()
    assert game.powerups.active is None and game.powerups.slot is None


def test_collectible_scores_no_points_and_blocks_additional_spawns(monkeypatch):
    game = ChallengeGame(960, 540, rng=random.Random(4))
    monkeypatch.setattr('config.POWERUP_SPAWN_SHARE', 1)
    fruit = game._new_fruit()
    assert isinstance(fruit, PowerFruit)
    game.fruits = [fruit]
    assert not isinstance(game._new_fruit(), PowerFruit)
    fruit.x, fruit.y = 400, 250
    blade, motion = swipe(fruit.center, 960)
    game.update(blade, 0, motion)
    assert game.powerups.slot == fruit.powerup and game.score == 0
    assert not isinstance(game._new_fruit(), PowerFruit)


def test_gesture_only_works_after_collection_and_resets_on_source_change():
    game = ChallengeGame(960, 540)
    for p, t in circle():
        game.observe_pen(p, t, source=0)
    assert game.powerups.active is None
    game.powerups.collect(SLOW)
    for p, t in circle(start=2)[:22]:
        game.observe_pen(p, t, source=0)
    for p, t in circle(start=2)[22:]:
        game.observe_pen(p, t, source=1)
    assert game.powerups.active is None
    for p, t in circle(start=4):
        game.observe_pen(p, t, source=1)
    assert game.powerups.active == SLOW
    game.observe_pen(None, 9, source=1)
    assert game.powerups.active is None  # actual five-second pause, not clamped frame dt


@pytest.mark.parametrize('width', [480, 960, 1920])
@pytest.mark.parametrize('duration', [.65, 1.4, 2.2])
@pytest.mark.parametrize('fps', [8, 30, 120])
def test_circle_size_and_duration_are_resolution_independent(width, duration, fps):
    detector = CircleGesture(width)
    n = round(fps * duration)
    path = [((480 + 100 * math.cos(math.tau * i / n),
              270 + 100 * math.sin(math.tau * i / n)), i / fps) for i in range(n + 1)]
    assert any(detector.add((p[0] * width / 960, p[1] * width / 960), t)
               for p, t in path)


def test_cooldown_does_not_repeat_and_reset_clears_inventory_and_track():
    detector = CircleGesture(960)
    path = circle()
    assert any(detector.add(p, t) for p, t in path)
    assert not any(detector.add(p, t) for p, t in circle(start=1.5))
    game = ChallengeGame(960, 540)
    game.powerups.collect(DOUBLE)
    for p, t in path[:20]:
        game.observe_pen(p, t)
    game.reset()
    assert game.powerups.available and not game.gesture.samples


def test_expired_shield_cannot_save_a_bomb_hit():
    game = ChallengeGame(960, 540)
    game.observe_pen(None, 100)
    game.powerups.collect(SHIELD)
    game.powerups.activate()
    game.observe_pen(None, 108)
    game.fruits = [at(bomb=True)]
    blade, motion = swipe((400, 250), 960)
    game.update(blade, 0, motion)
    assert game.game_over


def test_one_shield_cannot_stop_two_bombs_in_same_frame():
    game = ChallengeGame(960, 540)
    game.powerups.collect(SHIELD)
    game.powerups.activate()
    game.fruits = [at(bomb=True), at(bomb=True)]
    blade, motion = swipe((400, 250), 960)
    game.update(blade, 0, motion)
    assert game.game_over


def test_double_points_applies_to_direction_cuts_without_changing_challenge_time():
    from challenge import ChallengeGame, DirectionFruit
    from motion import RIGHT, StrokeTracker
    import config
    game = ChallengeGame(960, 540)
    game.powerups.collect(DOUBLE)
    game.powerups.activate()
    fruit = DirectionFruit(960, 540, RIGHT)
    fruit.x, fruit.y, fruit.vx, fruit.vy = 400, 250, 0, 0
    game.fruits = [fruit]
    blade, motion = Blade(), StrokeTracker(960)
    for p, t in [((340, 250), 0), ((460, 250), .05)]:
        blade.add(p)
        motion.add(p, t)
    game.update(blade, .05, motion)
    assert game.score == 2 * config.CHALLENGE_POINTS
    assert game.directions_done == 1 and game.time_left == pytest.approx(59.95)
    game.powerups.reset()
    game.powerups.collect(SLOW)
    game.powerups.activate()
    game.update(Blade(), .1)
    assert game.time_left == pytest.approx(59.85)


def test_missing_powerfruit_has_no_penalty_and_burst_never_contains_two(monkeypatch):
    monkeypatch.setattr('config.POWERUP_SPAWN_SHARE', 1)
    game = ChallengeGame(960, 540, rng=random.Random(3))
    game._handle_spawn(20)
    assert sum(isinstance(f, PowerFruit) for f in game.fruits) == 1
    f = PowerFruit(960, 540, SLOW)
    f.y, f.vy = 800, 200
    game.fruits = [f]
    lives = game.lives
    game.update(Blade(), 0)
    assert game.lives == lives


@pytest.mark.parametrize('kind', [SLOW, DOUBLE, SHIELD])
def test_camera_loop_collects_then_activates_from_real_marker(monkeypatch, tmp_path, kind):
    import main as m
    from loop_harness import FakeCamera, green_frame, with_pen, run_loop
    start = circle()[0][0]
    points = [(start[0] - 120, start[1]), start] + [p for p, _ in circle()]    # swipe, then circle
    frames = [with_pen(green_frame(person=False), round(p[0]), round(p[1]) + 30) for p in points]
    camera = FakeCamera(frames)
    game = ChallengeGame(960, 540)
    game._next_spawn = 1000
    fruit = PowerFruit(960, 540, kind)
    fruit.x, fruit.y, fruit.vx, fruit.vy, fruit.gravity = 580, 270, 0, 0, 0
    game.fruits = [fruit]
    original = m.GameLoop._run_screen
    snapshots = []

    def screen(loop, f):
        loop.state, loop.game = m.STATE_PLAY, game
        original(loop, f)
        snapshots.append((game.powerups.slot, game.powerups.active))

    monkeypatch.setattr(m.GameLoop, '_run_screen', screen)
    monkeypatch.setattr(m.time, 'monotonic', lambda: 100 + camera.reads / 30)
    run_loop(monkeypatch, tmp_path, camera, len(frames), BG_MODE='off', SABER_ENABLED=False)
    assert snapshots[1] == (kind, None)                # collected by the swipe
    assert snapshots[-1] == (None, kind)
    assert game.score == 0 and not game.game_over


# -- #126: power-ups belong to the challenge mode only ---------------------------------------
def test_the_classic_game_never_throws_a_power_fruit(monkeypatch):
    monkeypatch.setattr('config.POWERUP_SPAWN_SHARE', 1)
    game = Game(960, 540, rng=random.Random(3))
    game._handle_spawn(20)
    assert game.fruits and not any(isinstance(f, PowerFruit) for f in game.fruits)
    assert isinstance(ChallengeGame(960, 540, rng=random.Random(3))._new_fruit(), PowerFruit)


def test_the_classic_game_ignores_the_circle_gesture():
    game = Game(960, 540)
    game.powerups.collect(SLOW)                   # even a filled slot cannot be activated
    for p, t in circle():
        game.observe_pen(p, t, source=0)
    assert game.powerups.active is None


def test_only_the_challenge_hud_shows_the_power_up_box():
    import numpy as np
    def box_pixels(game):
        frame = np.zeros((540, 960, 3), np.uint8)
        game.draw_hud(frame)
        return int(frame[18:102, 960 - 290:960 - 12].any(axis=2).sum())
    assert box_pixels(Game(960, 540)) == 0
    assert box_pixels(ChallengeGame(960, 540)) > 0
