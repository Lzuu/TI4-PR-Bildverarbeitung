"""Cutting needs a fast movement (Teilaufgabe 4, #135): swipes for the game tests."""

import config
from blade import Blade
from motion import StrokeTracker


def feed(points, width=config.WIDTH, fps=30, blade=None, motion=None, t0=10.0):
    """(blade, motion) fed like the game loop does, one sample per frame (None = pen lost)."""
    blade = Blade() if blade is None else blade
    motion = StrokeTracker(width) if motion is None else motion
    for i, p in enumerate(points):
        blade.add(p)
        motion.add(p, t0 + i / fps)
    return blade, motion


def swipe(point, width=config.WIDTH, step=100, fps=30):
    """A fast left-to-right swipe (``step`` px per frame) that ends at ``point``."""
    x, y = point
    return feed([(x - step, y), (x, y)], width, fps)
