"""Game state: spawning, physics update, collision, score, lives, combos."""

import logging
import random

import config
from fruit import Fruit
from difficulty import DEFAULT
from sound import NullSound
from utils import point_segment_distance, draw_text
from heart import draw_heart
from powerups import PowerUps, PowerFruit, KINDS, SLOW
from circle_gesture import CircleGesture

logger = logging.getLogger(__name__)


class Game:
    """Game state; ``update(blade, dt)`` advances it by ``dt`` real seconds.

    Physics, throws and the combo window run in *game time* (``dt`` times
    ``time_scale``, e.g. 0.5 for a slow-motion power-up); the combo banner runs
    in real time. ``rng`` makes throws reproducible in tests.
    """

    POWERUPS = False                       # only the challenge mode has power-ups (#126)

    def __init__(self, width, height, difficulty=None, sounds=None, rng=random):
        self.width = width
        self.height = height
        self.difficulty = difficulty or DEFAULT
        self.sounds = sounds or NullSound()
        self.rng = rng
        self.time_scale = 1.0
        self._motion = None
        self.reset()

    def reset(self):
        self.powerups = PowerUps()
        self.gesture = CircleGesture(self.width)
        self._pen_source = None
        self.fruits = []
        self.score = 0
        self.lives = self.difficulty.lives
        self.game_over = False
        self._spawn_timer = 0.0
        self._next_spawn = self.rng.uniform(*self.difficulty.spawn_interval)
        # Combo tracking
        self._combo_count = 0
        self._combo_left = 0.0            # game seconds until the open combo closes
        self.combo_text = ""
        self.combo_banner_left = 0.0      # real seconds the banner is still shown

    # -- core update --------------------------------------------------------
    def update(self, blade, dt=1.0 / config.REF_FPS, motion=None):
        """One camera frame: cut with the current blade, then advance ``dt`` seconds.

        ``motion`` (a ``motion.StrokeTracker``) measures how fast the pen moves: only a
        swipe cuts (Teilaufgabe 4). Without it nothing is cut.

        Cutting uses the positions the player saw; afterwards the fruits move
        and new ones are thrown, each already advanced by the part of ``dt``
        after its throw time -- so the result does not depend on the frame rate.
        """
        if self.game_over:
            return
        real_dt = min(max(dt, 0.0), config.MAX_FRAME_DT)
        effect_scale = config.POWERUP_SLOW_SCALE if self.powerups.active == SLOW else 1.0
        game_dt = real_dt * self.time_scale * effect_scale

        self._motion = motion
        sliced = self._handle_slicing(blade)
        if self.game_over:                    # a bomb ended the run: nothing moves any more (#64)
            return
        self._update_combo(sliced, game_dt)

        # Advance physics and prune finished / missed fruits
        remaining = []
        for fruit in self.fruits:
            fruit.update(game_dt)
            if fruit.is_finished():
                continue
            if fruit.is_missed(self.height):
                if not fruit.is_bomb and not isinstance(fruit, PowerFruit):
                    self.lives -= 1          # Missing a bomb is fine
                    logger.info("Missed %s -- lives left: %d",
                                fruit.name, self.lives)
                    self.sounds.play("miss")
                continue
            remaining.append(fruit)
        self.fruits = remaining
        if not self.game_over:
            self._handle_spawn(game_dt)

        if self.combo_banner_left > 0:
            self.combo_banner_left = max(0.0, self.combo_banner_left - real_dt)

        if self.lives <= 0:
            self.lives = 0
            self._end_game()

    def _end_game(self):
        if self._combo_left > 0:
            self._finalize_combo()
        self.game_over = True
        self.powerups.reset()
        self.gesture.reset()

    def observe_pen(self, point, now, source=None):
        """Current camera measurement only; called even when tracking is lost.

        Advance real-time effects before collision handling. Source changes discard
        unfinished gestures. No simulated/held saber positions enter this path.
        """
        if self.game_over or not self.POWERUPS:
            return
        self.powerups.tick(now)
        if source != self._pen_source:
            self.gesture.reset()
            self._pen_source = source
        if self.powerups.slot is None:
            self.gesture.reset()
            return
        if self.gesture.add(point, now):
            self.powerups.activate()

    def _handle_spawn(self, dt):
        self._spawn_timer += dt
        while self._spawn_timer >= self._next_spawn:
            self._spawn_timer -= self._next_spawn
            age = self._spawn_timer              # thrown this long before the frame ends
            self._next_spawn = self.rng.uniform(*self.difficulty.spawn_interval)
            # A throw may toss 1-3 fruits at once (a "burst"), like the original
            count = self.rng.choices((1, 2, 3),
                                     weights=self.difficulty.burst_weights)[0]
            for _ in range(count):
                fruit = self._new_fruit()
                fruit.update(age)
                self.fruits.append(fruit)

    def _new_fruit(self):
        """One thrown object; the challenge mode adds direction fruits here."""
        if (self.POWERUPS and self.powerups.available
                and not any(isinstance(f, PowerFruit) and not f.sliced for f in self.fruits)
                and self.rng.random() < config.POWERUP_SPAWN_SHARE):
            return PowerFruit(self.width, self.height, self.rng.choice(KINDS), self.difficulty, self.rng)
        return Fruit(self.width, self.height, self.difficulty, self.rng)

    def _is_swipe(self):
        """Whether the pen currently moves fast enough to cut. Resting or slow moves do not."""
        stroke = self._motion.stroke() if self._motion is not None else None
        return stroke is not None and stroke.speed >= config.SLICE_MIN_SPEED

    def _handle_slicing(self, blade):
        """Slice fruits a swipe passes through. Returns the number of fruits cut."""
        seg = blade.segment()                    # the path between two frames, so a fast
        if seg is None or not self._is_swipe():  # move cannot jump over a fruit
            return 0
        prev, cur = seg
        cut_angle = blade.angle()
        sliced = 0
        for fruit in self.fruits:
            if fruit.sliced or not self._swipe_cuttable(fruit):
                continue
            if point_segment_distance(fruit.center, prev, cur) <= fruit.radius:
                fruit.slice(cut_angle)
                if isinstance(fruit, PowerFruit):
                    if self.powerups.collect(fruit.powerup):
                        self.gesture.reset()  # a pre-collection path cannot trigger it
                        self.sounds.play("combo")
                    continue
                if fruit.is_bomb:
                    if self.powerups.absorb_bomb():
                        self.sounds.play("combo")
                        continue
                    self.sounds.play("bomb")
                    logger.info("Sliced a BOMB -- game over at score %d",
                                self.score)
                    if sliced:                # the fruits cut before the bomb belong to the combo
                        self._combo_count += sliced
                        self._combo_left = config.COMBO_WINDOW_SECONDS
                    self._end_game()
                    break                    # no further scoring this frame
                self.score += self.powerups.multiplier
                sliced += 1
                self.sounds.play("slice")
        return sliced

    def _swipe_cuttable(self, fruit):
        """Whether any swipe cuts ``fruit`` (direction fruits need the right direction)."""
        return True

    # -- combos -------------------------------------------------------------
    def _update_combo(self, sliced, dt=1.0 / config.REF_FPS):
        if self.game_over:
            return
        if sliced > 0:
            self._combo_count += sliced
            self._combo_left = config.COMBO_WINDOW_SECONDS
        elif self._combo_left > 0:
            self._combo_left -= dt
            if self._combo_left <= 1e-9:
                self._finalize_combo()

    def _finalize_combo(self):
        if self._combo_count >= config.COMBO_MIN:
            bonus = self._combo_count * config.COMBO_BONUS_PER_FRUIT
            self.score += bonus
            self.combo_text = f"COMBO x{self._combo_count}!  +{bonus}"
            self.combo_banner_left = config.COMBO_BANNER_SECONDS
            self.sounds.play("combo")
            logger.info("Combo x%d -> +%d (score now %d)",
                        self._combo_count, bonus, self.score)
        self._combo_count = 0
        self._combo_left = 0.0

    # -- what the screens show ---------------------------------------------
    @property
    def board_name(self):
        """Name of the leaderboard this game's score belongs to."""
        return self.difficulty.name

    @property
    def title(self):
        return "GAME OVER"

    def result_text(self):
        return str(self.score)

    # -- drawing ------------------------------------------------------------
    def draw_feedback(self, frame):
        """Short on-screen notices (the challenge mode shows cut results)."""

    def draw(self, frame):
        for fruit in self.fruits:
            fruit.draw(frame)

    def draw_hud(self, frame):
        s = config.SCALE
        draw_text(frame, f"Score: {self.score}", (int(16 * s), int(38 * s)),
                  scale=0.9)
        draw_text(frame, "Leben", (int(16 * s), int(84 * s)), scale=0.75)
        hsize = int(30 * s)
        hx = int(135 * s)
        for i in range(self.lives):
            draw_heart(frame, (hx + i * int(40 * s), int(78 * s)), hsize)
        draw_text(frame, self.difficulty.name, (int(16 * s), int(120 * s)),
                  scale=0.6, color=(200, 200, 200))
        if self.POWERUPS:
            self.powerups.draw(frame)
        if config.CIRCLE_DEBUG and self.gesture.samples:
            import cv2
            import numpy as np
            pts = np.array([(int(p[0] * self.width), int(p[1] * self.width))
                            for _, p in self.gesture.samples], np.int32)
            cv2.polylines(frame, [pts], False, (255, 220, 80), max(1, int(2 * s)))
            info = self.gesture.features
            draw_text(frame, f"Kreis: r={info.get('radius', 0):.2f} Winkel={info.get('sweep', 0):.1f}",
                      (int(16*s), frame.shape[0] - int(30*s)), scale=.5)

    def draw_combo(self, frame):
        if self.combo_banner_left > 0 and self.combo_text:
            h, w = frame.shape[:2]
            draw_text(frame, self.combo_text, (w // 2, int(h * 0.28)),
                      scale=1.2, color=(0, 215, 255), thickness=3, center=True)
