"""Bounded, resolution-independent circle recognition from camera timestamps (#34)."""
import math
from collections import deque

import config


class CircleGesture:
    def __init__(self, field_width):
        self.width = float(field_width)
        self.samples = deque(maxlen=512)
        self.features = {}
        self.cooldown_until = -math.inf
        self._raw = None

    def reset(self):
        self.samples.clear()
        self.features = {}
        self._raw = None

    def add(self, point, t):
        try:
            valid = point is not None and math.isfinite(t) and all(math.isfinite(v) for v in point)
        except (TypeError, ValueError):
            valid = False
        if not valid:
            self.reset()
            return False
        p = (point[0] / self.width, point[1] / self.width)
        if self.samples:
            last_t, last = self._raw
            dt = t - last_t
            if dt <= 0 or dt > config.CIRCLE_MAX_GAP or math.dist(p, last) > config.CIRCLE_MAX_SPEED * dt:
                self.reset()
                return False
        if t < self.cooldown_until:
            self.reset()
            return False
        self._raw = (t, p)
        if self.samples:
            last_t, last = self.samples[-1]
            alpha = 1 - math.exp(-(t - last_t) / .012)
            p = tuple(a + alpha * (b - a) for a, b in zip(last, p))
        self.samples.append((t, p))
        while self.samples and t - self.samples[0][0] > config.CIRCLE_WINDOW:
            self.samples.popleft()
        # Try suffixes too: a lead-in cut must not poison an otherwise complete circle.
        # Work is bounded by the sample cap, evaluated only on spatially useful paths.
        samples = list(self.samples)
        for start in range(0, max(0, len(samples) - 5), 2):
            track = samples[start:]
            duration = t - track[0][0]
            if duration < config.CIRCLE_MIN_SECONDS:
                break
            points = [p for _, p in track]
            xmin, xmax = min(p[0] for p in points), max(p[0] for p in points)
            ymin, ymax = min(p[1] for p in points), max(p[1] for p in points)
            rx, ry = (xmax - xmin) / 2, (ymax - ymin) / 2
            radius = (rx + ry) / 2
            if not config.CIRCLE_MIN_RADIUS <= radius <= config.CIRCLE_MAX_RADIUS:
                continue
            if min(rx, ry) / max(rx, ry) < .65 or math.dist(points[0], points[-1]) > radius * .55:
                continue
            center = ((xmax + xmin) / 2, (ymax + ymin) / 2)
            radii = [math.dist(p, center) for p in points]
            scatter = math.sqrt(sum((r - radius) ** 2 for r in radii) / len(radii)) / radius
            angles = [math.atan2(p[1] - center[1], p[0] - center[0]) for p in points]
            steps = [math.atan2(math.sin(b - a), math.cos(b - a)) for a, b in zip(angles, angles[1:])]
            sweep, travel = abs(sum(steps)), sum(abs(s) for s in steps)
            self.features = dict(radius=radius, scatter=scatter, sweep=sweep,
                                 duration=duration, coherence=sweep / max(travel, 1e-9))
            if scatter <= .22 and 5.6 <= sweep <= 7.3 and sweep / max(travel, 1e-9) >= .85:
                self.reset()
                self.cooldown_until = t + config.CIRCLE_COOLDOWN
                return True
        return False
