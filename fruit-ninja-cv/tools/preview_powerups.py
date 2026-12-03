"""Reproducible #34 HUD/contact sheet and synthetic gesture evaluation, no camera.

Run from fruit-ninja-cv: python tools/preview_powerups.py
"""
import json
import math
from pathlib import Path
import random
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
from circle_gesture import CircleGesture
from powerups import PowerUps, PowerFruit, KINDS, LABELS
from utils import draw_text


def main():
    out = Path('docs/powerups-34')
    out.mkdir(parents=True, exist_ok=True)
    canvas = np.zeros((540, 960, 3), np.uint8)
    canvas[:] = (38, 24, 18)
    for row, kind in enumerate(KINDS):
        tile = np.full((180, 960, 3), (38, 24, 18), np.uint8)
        fruit = PowerFruit(960, 540, kind, rng=random.Random(3))
        fruit.x, fruit.y, fruit.radius = 90, 90, 38
        fruit.draw(tile)
        draw_text(tile, LABELS[kind], (155, 65), scale=.8)
        draw_text(tile, 'Sammeln > Kreis zeichnen > aktivieren', (155, 102), scale=.55)
        power = PowerUps()
        power.collect(kind)
        if row != 0:
            power.activate()
            power.tick(1.2)
        power.draw(tile)
        canvas[row * 180:(row + 1) * 180] = tile
    cv2.imwrite(str(out / 'powerups.png'), canvas)

    rng = random.Random(34)
    recognized, false_positives, timings = 0, 0, []
    for case in range(120):
        fps = (8, 15, 30, 60, 120)[case % 5]
        duration = (.65, 1.4, 2.2)[case % 3]
        n = round(fps * duration)
        radius = (60, 100, 160)[case % 3]
        reverse = -1 if case % 2 else 1
        path = [(480 + radius * math.cos(reverse * math.tau * i / n) + rng.uniform(-2, 2),
                 270 + radius * math.sin(reverse * math.tau * i / n) + rng.uniform(-2, 2))
                for i in range(n + 1)]
        # 60 complete circles and 60 open arcs/straight cuts/jitter paths.
        if case >= 60:
            mode = case % 3
            path = (path[:int(.65 * n)] if mode == 0 else
                    [(120 + i * 600 / n, 270) for i in range(n + 1)] if mode == 1 else
                    [(480 + rng.uniform(-5, 5), 270 + rng.uniform(-5, 5)) for _ in range(n + 1)])
        detector = CircleGesture(960)
        hits = 0
        for i, point in enumerate(path):
            t0 = time.perf_counter()
            hits += detector.add(point, i / fps)
            timings.append((time.perf_counter() - t0) * 1000)
        if case < 60:
            recognized += hits > 0
        else:
            false_positives += hits > 0
    report = dict(synthetic_circles=60, recognized=recognized, synthetic_negatives=60,
                  false_positives=false_positives, samples=len(timings),
                  gesture_ms_median=float(np.median(timings)),
                  gesture_ms_p95=float(np.percentile(timings, 95)),
                  gesture_ms_max=max(timings),
                  note='Synthetic data only; no human-camera recognition rate or full-game FPS.')
    (out / 'evaluation.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
