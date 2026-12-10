"""Camera-independent acceptance tests for #34; real timestamps, not frame counts.

Power-ups exist only in the challenge mode (#126); the mechanics are tested there."""
import random

import pytest

from blade import Blade
from swipes import swipe
from game import Game
from challenge import ChallengeGame
from fruit import Fruit
from powerups import PowerUps, PowerFruit, SLOW, DOUBLE, SHIELD


@pytest.mark.parametrize('kind,duration', [(SLOW, 3), (DOUBLE, 5), (SHIELD, 8)])
def test_collecting_activates_at_once_and_expires_in_real_time(kind, duration):
    power = PowerUps()
    power.tick(100)
    assert power.collect(kind)
    assert power.active == kind and power.remaining == pytest.approx(duration)
    assert not power.collect(SLOW)                     # one effect at a time
    power.tick(100 + duration - .1)
    assert power.remaining == pytest.approx(.1)
    power.tick(100 + duration)
    assert power.active is None and power.remaining == 0
    assert power.collect(SLOW)
    power.reset()
    assert power.active is None and power.available


def at(x=400, y=250, bomb=False):
    f = Fruit(960, 540, rng=random.Random(3))
    f.x, f.y, f.vx, f.vy, f.is_bomb = x, y, 100, -100, bomb
    return f


def test_shield_consumes_once_and_does_not_protect_misses():
    game = ChallengeGame(960, 540)
    game.powerups.collect(SHIELD)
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
    game.update(Blade(), .1)
    assert fruit.x == pytest.approx(405)
    game.powerups.reset()
    game.powerups.collect(DOUBLE)
    blade, motion = swipe(fruit.center, 960)
    game.update(blade, 0, motion)
    assert game.score == 2
    game._end_game()
    assert game.powerups.active is None


def test_cutting_a_power_fruit_activates_it_without_points(monkeypatch):
    game = ChallengeGame(960, 540, rng=random.Random(4))
    monkeypatch.setattr('config.POWERUP_SPAWN_SHARE', 1)
    fruit = game._new_fruit()
    assert isinstance(fruit, PowerFruit)
    game.fruits = [fruit]
    assert not isinstance(game._new_fruit(), PowerFruit)
    fruit.x, fruit.y = 400, 250
    blade, motion = swipe(fruit.center, 960)
    game.update(blade, 0, motion)
    assert game.powerups.active == fruit.powerup and game.score == 0
    assert not isinstance(game._new_fruit(), PowerFruit)       # blocked while it runs


def test_effects_follow_real_time_and_a_new_run_clears_them():
    game = ChallengeGame(960, 540)
    game.tick_powerups(100)
    game.powerups.collect(DOUBLE)
    game.tick_powerups(104)
    assert game.powerups.remaining == pytest.approx(1)
    game.tick_powerups(105)                            # real seconds, not clamped frame dt
    assert game.powerups.active is None
    game.powerups.collect(SLOW)
    game.reset()
    assert game.powerups.available


def test_expired_shield_cannot_save_a_bomb_hit():
    game = ChallengeGame(960, 540)
    game.tick_powerups(100)
    game.powerups.collect(SHIELD)
    game.tick_powerups(108)
    game.fruits = [at(bomb=True)]
    blade, motion = swipe((400, 250), 960)
    game.update(blade, 0, motion)
    assert game.game_over


def test_one_shield_cannot_stop_two_bombs_in_same_frame():
    game = ChallengeGame(960, 540)
    game.powerups.collect(SHIELD)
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
def test_camera_loop_activates_by_cutting_with_the_real_marker(monkeypatch, tmp_path, kind):
    import main as m
    from loop_harness import FakeCamera, green_frame, with_pen, run_loop
    points = [(460, 270), (580, 270), (700, 270)]                  # one swipe through the fruit
    frames = [with_pen(green_frame(person=False), x, y + 30) for x, y in points]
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
        snapshots.append(game.powerups.active)

    monkeypatch.setattr(m.GameLoop, '_run_screen', screen)
    monkeypatch.setattr(m.time, 'monotonic', lambda: 100 + camera.reads / 30)
    run_loop(monkeypatch, tmp_path, camera, len(frames), BG_MODE='off', SABER_ENABLED=False)
    assert snapshots[1] == kind and snapshots[-1] == kind
    assert game.score == 0 and not game.game_over


# -- #126: power-ups belong to the challenge mode only ---------------------------------------
def test_the_classic_game_never_throws_a_power_fruit(monkeypatch):
    monkeypatch.setattr('config.POWERUP_SPAWN_SHARE', 1)
    game = Game(960, 540, rng=random.Random(3))
    game._handle_spawn(20)
    assert game.fruits and not any(isinstance(f, PowerFruit) for f in game.fruits)
    assert isinstance(ChallengeGame(960, 540, rng=random.Random(3))._new_fruit(), PowerFruit)


def test_only_the_challenge_hud_shows_the_power_up_box():
    import numpy as np
    def box_pixels(game):
        frame = np.zeros((540, 960, 3), np.uint8)
        game.draw_hud(frame)
        return int(frame[18:102, 960 - 290:960 - 12].any(axis=2).sum())
    assert box_pixels(Game(960, 540)) == 0
    assert box_pixels(ChallengeGame(960, 540)) > 0
