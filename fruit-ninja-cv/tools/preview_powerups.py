"""Reproducible HUD/contact sheet of the power-ups (#34, #141), no camera.

Run from fruit-ninja-cv: python tools/preview_powerups.py
"""
from pathlib import Path
import random
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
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
        draw_text(tile, 'Schneiden > sofort aktiv', (155, 102), scale=.55)
        power = PowerUps()
        power.collect(kind)
        power.tick(1.2 * row)
        power.draw(tile)
        canvas[row * 180:(row + 1) * 180] = tile
    cv2.imwrite(str(out / 'powerups.png'), canvas)


if __name__ == '__main__':
    main()
