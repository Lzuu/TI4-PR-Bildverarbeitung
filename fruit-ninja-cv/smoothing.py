"""One Euro filter for noisy positions that are sampled at an uneven rate (#100).

Casiez, Roussel, Vogel: "1 Euro Filter: A Simple Speed-based Low-pass Filter for
Noisy Input in Interactive Systems", CHI 2012 (https://gery.casiez.net/1euro).

A low-pass filter whose cutoff rises with the speed of the signal: a resting joint
is smoothed strongly (jitter disappears), a fast arm swing passes with little lag.
Everything is based on the time between two samples, so the same movement is
filtered the same way at 8 or 60 frames per second.

The speed is measured in *body sizes per second* (``scale`` in pixels), like
MediaPipe's landmark smoothing does, so the parameters do not depend on how far
the player stands from the camera.
"""

import math

import numpy as np

import config


def _alpha(cutoff, dt):
    """Smoothing factor of an exponential low-pass with ``cutoff`` Hz for step ``dt`` s."""
    return 1.0 / (1.0 + 1.0 / (2 * math.pi * cutoff * dt))


class OneEuroFilter:
    """Filters an (N, D) array of positions, every element on its own."""

    def __init__(self, min_cutoff=None, beta=None, d_cutoff=None):
        self.min_cutoff = config.POSE_FILTER_MIN_CUTOFF if min_cutoff is None else min_cutoff
        self.beta = config.POSE_FILTER_BETA if beta is None else beta
        self.d_cutoff = config.POSE_FILTER_D_CUTOFF if d_cutoff is None else d_cutoff
        self.reset()

    def reset(self):
        self._x = None               # filtered positions
        self._raw = None             # last raw positions (the speed is measured on them)
        self._dx = None              # filtered speed, body sizes per second
        self._t = None

    def __call__(self, values, t, scale, restart=None):
        """Filtered ``values`` at time ``t`` (s); ``scale``: body size in pixels.

        ``restart``: (N,) bool, rows that are taken as they are because their old
        state belongs to another position (a joint that was lost and came back).
        A repeated, backward or invalid time changes nothing.
        """
        values = np.asarray(values, np.float64)
        if self._x is not None and self._x.shape == values.shape:
            if not (math.isfinite(t) and t > self._t):
                return self._x.copy()
            dt = t - self._t
            speed = (values - self._raw) / max(float(scale), 1.0) / dt
            dx = self._dx + _alpha(self.d_cutoff, dt) * (speed - self._dx)
            cutoff = self.min_cutoff + self.beta * np.abs(dx)
            x = self._x + _alpha(cutoff, dt) * (values - self._x)
            fresh = ~np.isfinite(x).all(axis=1) | ~np.isfinite(dx).all(axis=1)
            if restart is not None:
                fresh |= np.asarray(restart, bool)
            x[fresh], dx[fresh] = values[fresh], 0.0
        elif math.isfinite(t):
            x, dx = values.copy(), np.zeros_like(values)
        else:
            return values.copy()
        self._x, self._raw, self._dx, self._t = x, values.copy(), dx, t
        return x.copy()
