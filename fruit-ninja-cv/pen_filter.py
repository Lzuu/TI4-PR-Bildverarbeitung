"""Smooths the pen point and bridges short detection dropouts (#146, Teilaufgabe 3).

Sits between ``MarkerTracker.track`` and everything that uses the pen point (menus,
blade, stroke analysis, saber), so all of them see the same filtered point.

* **Noise:** a One Euro filter (``smoothing.OneEuroFilter``, Casiez et al. 2012). Its
  cutoff rises with the pen speed, measured in field widths per second: a resting pen
  stops jittering, a fast swipe passes with very little lag.
* **Dropouts:** when the tracker misses the pen for a moment (typically motion blur in
  the middle of a fast swipe), the last filtered point is *held* -- not extrapolated --
  for at most ``PEN_BRIDGE_MAX_GAP`` seconds, a few frames longer at a low frame rate
  (``FramePace``). A held point does not move, so nothing is cut from it; the first new
  measurement continues the same track, so the swipe is not split in two.
* **Limits (CR-01, #41):** a longer gap, or a jump faster than any hand
  (``CUT_MAX_SPEED``, e.g. another pink object), ends the track as before. The filter
  then starts again at the raw point instead of pulling it towards the old position.

Time is passed in, never measured, so every rule is testable with synthetic samples.
"""

import math

import config
from frame_pace import FramePace
from smoothing import OneEuroFilter


class PenFilter:
    def __init__(self, field_width, min_cutoff=None, beta=None, d_cutoff=None,
                 max_gap=None, max_speed=None):
        self.field_width = float(field_width)
        self.max_gap = config.PEN_BRIDGE_MAX_GAP if max_gap is None else max_gap
        self.max_speed = config.CUT_MAX_SPEED if max_speed is None else max_speed
        self._euro = OneEuroFilter(
            config.PEN_FILTER_MIN_CUTOFF if min_cutoff is None else min_cutoff,
            config.PEN_FILTER_BETA if beta is None else beta,
            config.PEN_FILTER_D_CUTOFF if d_cutoff is None else d_cutoff)
        self.pace = FramePace()        # survives resets: it describes the game, not the pen
        self.bridged = False           # the last output was held across a dropout
        self.reset()

    def reset(self):
        self._euro.reset()
        self._out = None               # last output point (ints)
        self._seen = None              # (t, raw point) of the last real measurement
        self._t = None                 # time of the last accepted call
        self.bridged = False

    def __call__(self, point, t):
        """The filtered pen point for a measurement at time ``t`` (s), or ``None``."""
        try:
            t = float(t)
        except (TypeError, ValueError):
            return self._out
        if not math.isfinite(t) or (self._t is not None and t <= self._t):
            return self._out           # repeated, backward or invalid time: nothing new
        self._t = t
        self.pace.tick(t)
        if point is None:
            return self._hold(t)
        self.bridged = False
        restart = self._seen is None or self._out is None
        if not restart:
            t_seen, (x, y) = self._seen
            speed = math.hypot(point[0] - x, point[1] - y) / (t - t_seen) / self.field_width
            restart = speed > self.max_speed
        if restart:
            self._euro.reset()
        self._seen = (t, (float(point[0]), float(point[1])))
        (fx, fy), = self._euro([point], t, self.field_width)
        self._out = (int(round(fx)), int(round(fy)))
        return self._out

    def _hold(self, t):
        if self._seen is not None:
            budget = self.pace.budget(self.max_gap, 2, config.PEN_BRIDGE_CAP)
            if t - self._seen[0] <= budget + 1e-9:
                self.bridged = True
                return self._out
        self._out, self._seen = None, None
        self.bridged = False
        return None
