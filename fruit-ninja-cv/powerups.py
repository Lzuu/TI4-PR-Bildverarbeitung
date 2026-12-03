"""One-slot power-ups, real-time lifecycle and code-native collectible symbols."""
import logging
import math

import cv2
import numpy as np

import config
from fruit import Fruit
from utils import draw_text

logger = logging.getLogger(__name__)
SLOW, DOUBLE, SHIELD = 'slow', 'double', 'shield'
KINDS = (SLOW, DOUBLE, SHIELD)
LABELS = {SLOW: 'Zeitlupe', DOUBLE: 'Doppelpunkte', SHIELD: 'Schutzschild'}
COLORS = {SLOW: (255, 215, 80), DOUBLE: (70, 220, 255), SHIELD: (130, 245, 110)}


class PowerUps:
    """Explicit monotonic timestamps: never derive expiry from clamped simulation dt."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.slot = self.active = None
        self.now = 0.0
        self.expires = 0.0

    @property
    def remaining(self):
        return max(0.0, self.expires - self.now) if self.active else 0.0

    @property
    def available(self):
        return self.slot is None and self.active is None

    @property
    def multiplier(self):
        return 2 if self.active == DOUBLE else 1

    def tick(self, now):
        if not math.isfinite(now) or now < self.now:
            return
        self.now = now
        if self.active and self.remaining <= 0:
            logger.info('Power-up expired: %s', self.active)
            self.active = None

    def collect(self, kind):
        if kind not in KINDS or not self.available:
            return False
        self.slot = kind
        logger.info('Power-up collected: %s', kind)
        return True

    def activate(self):
        if self.slot is None or self.active is not None:
            return False
        self.active, self.slot = self.slot, None
        durations = {SLOW: config.POWERUP_SLOW_SECONDS, DOUBLE: config.POWERUP_DOUBLE_SECONDS,
                     SHIELD: config.POWERUP_SHIELD_SECONDS}
        self.expires = self.now + durations[self.active]
        logger.info('Power-up activated: %s', self.active)
        return True

    def absorb_bomb(self):
        if self.active != SHIELD:
            return False
        logger.info('Power-up consumed: shield blocked bomb')
        self.active = None
        return True

    def draw(self, frame):
        s = config.SCALE
        w = frame.shape[1]
        x, y = w - int(290 * s), int(18 * s)
        cv2.rectangle(frame, (x, y), (w - int(12 * s), y + int(84 * s)), (32, 38, 48), -1)
        kind = self.active or self.slot
        color = COLORS.get(kind, (180, 180, 180))
        cv2.rectangle(frame, (x, y), (w - int(12 * s), y + int(84 * s)), color, max(1, int(2 * s)))
        if kind:
            draw_icon(frame, kind, (x + int(27 * s), y + int(28 * s)), int(17 * s))
        draw_text(frame, LABELS.get(kind, 'Power-up: leer'), (x + int(52 * s), y + int(32 * s)), scale=.58, color=color)
        text = f'Aktiv: {self.remaining:.1f} s' if self.active else ('Kreis zeichnen!' if self.slot else 'Spezialfrucht sammeln')
        draw_text(frame, text, (x + int(12 * s), y + int(65 * s)), scale=.53, color=color)


def draw_icon(frame, kind, center, radius):
    x, y = center
    r = max(3, radius)
    c, thickness = COLORS[kind], max(1, round(r / 7))
    if kind == SLOW:
        cv2.circle(frame, center, r, c, thickness, cv2.LINE_AA)
        cv2.line(frame, center, (x, y - int(.65 * r)), c, thickness, cv2.LINE_AA)
        cv2.line(frame, center, (x + int(.5 * r), y), c, thickness, cv2.LINE_AA)
    elif kind == DOUBLE:
        cv2.putText(frame, 'x2', (x - r, y + r // 2), cv2.FONT_HERSHEY_DUPLEX, r / 22, c, thickness, cv2.LINE_AA)
    else:
        pts = np.array([(x - r, y - r), (x + r, y - r), (x + int(.8*r), y + r//3),
                        (x, y + r), (x - int(.8*r), y + r//3)], np.int32)
        cv2.polylines(frame, [pts], True, c, thickness, cv2.LINE_AA)


class PowerFruit(Fruit):
    def __init__(self, width, height, kind, diff=None, rng=None):
        kwargs = {} if rng is None else {'rng': rng}
        super().__init__(width, height, diff, **kwargs)
        self.is_bomb = False
        self.name, self.powerup = 'powerup_' + kind, kind

    def draw(self, frame):
        if self.sliced:
            return
        r = self.radius
        cv2.circle(frame, self.center, r + max(3, int(6 * config.SCALE)), COLORS[self.powerup], max(2, int(3 * config.SCALE)), cv2.LINE_AA)
        cv2.circle(frame, self.center, r, (38, 34, 30), -1, cv2.LINE_AA)
        draw_icon(frame, self.powerup, self.center, int(r * .65))
