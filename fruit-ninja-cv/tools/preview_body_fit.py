"""Reproduce #108 headless before/after contact sheets and warm CPU timings.

python tools/preview_body_fit.py --baseline 644bf51
No webcam, model downloads or display. Baseline is a local Git revision.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import cv2
import numpy as np
import config

from body_fit import measure_body
from suit_rig import SuitRenderer
from tools.preview_suit import scene, label, measure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True)
    parser.add_argument('--style', choices=('fabric','rig'), default='fabric')
    parser.add_argument('--output', type=Path, default=ROOT.parent / 'docs/body-fit-108')
    args = parser.parse_args()
    config.SUIT_STYLE = args.style
    args.output.mkdir(parents=True, exist_ok=True)
    baseline = types.ModuleType('baseline_suit_rig')
    baseline.__file__ = str(ROOT / 'suit_rig.py')
    sys.modules[baseline.__name__] = baseline
    source = subprocess.check_output(['git', 'show', args.baseline + ':fruit-ninja-cv/suit_rig.py'], cwd=ROOT)
    exec(compile(source, baseline.__file__, 'exec'), baseline.__dict__)
    # Single thread makes comparison independent of OpenCV's machine defaults.
    cv2.setNumThreads(1)
    rows = []
    cases = [('down', 'Slim / long', .8, 1.15, 0),
             ('down', 'Broad / short', 1.25, .85, 0),
             ('side', 'Arms sideways', 1, 1, 0), ('up', 'Arms up', 1, 1, 0),
             ('cross', 'Crossed arms', 1, 1, 0), ('down', 'Lean 20 degrees', 1, 1, 20),
             ('side', 'Far', .65, .65, 0), ('down', 'Near / cropped', 1.4, 1.4, 0),
             ('side', 'Left edge', 1, 1, 0)]
    for kind, title, sx, sy, angle in cases:
        raw, mask, pose, face, keep = scene(kind)
        matrix = cv2.getRotationMatrix2D((480, 200), angle, 1)
        matrix[:, :2] = matrix[:, :2] @ np.diag((sx, sy))
        matrix[:, 2] = np.array((480, 200)) - matrix[:, :2] @ (480, 200)
        if title == 'Left edge':
            matrix[:, 2] -= (420, 0)
        h, w = mask.shape
        raw = cv2.warpAffine(raw, matrix, (w, h))
        mask = cv2.warpAffine(mask, matrix, (w, h), flags=cv2.INTER_NEAREST)
        keep = cv2.warpAffine(keep, matrix, (w, h), flags=cv2.INTER_NEAREST)
        pose.points[:, :2] = cv2.transform(pose.points[None, :, :2], matrix)[0]
        fx, fy, fw, fh = face
        center = matrix @ (fx + fw / 2, fy + fh / 2, 1)
        face = (center[0] - fw * sx / 2, center[1] - fh * sy / 2, fw * sx, fh * sy)
        pair = []
        for cls, version in ((baseline.SuitRenderer, 'Before'), (SuitRenderer, 'After')):
            out = cls().render(raw.copy(), raw, mask, pose, face, keep, now=0)
            pair.append(label(cv2.resize(out, (480, 360)), title + ' / ' + version))
        rows.append(np.hstack(pair))
    cv2.imwrite(str(args.output / f'comparison-{args.style}.png'), np.vstack(rows))
    # Consecutive frames exercise fast motion, partial body loss and recovery.
    renderers = (baseline.SuitRenderer(), SuitRenderer())
    sequence = []
    for tick, kind in enumerate(('down', 'side', 'up', 'cross', 'down', 'down', 'down', 'down')):
        raw, mask, pose, face, keep = scene(kind)
        if tick == 4:
            pose.confidence[[23, 24]] = 0
        if tick in (5, 6):
            pose = None
            face = None
        sequence.append(np.hstack([label(cv2.resize(r.render(raw.copy(), raw, mask, pose, face, keep,
                        now=tick * .15), (480, 360)), f'Frame {tick} / {version}')
                        for r, version in zip(renderers, ('Before', 'After'))]))
    cv2.imwrite(str(args.output / f'sequence-{args.style}.png'), np.vstack(sequence))
    raw, mask, pose, face, keep = scene('cross')
    old, new = baseline.SuitRenderer(), SuitRenderer()
    timings = [measure('before_fit', lambda: old.body_scale(pose, mask), 100),
               measure('after_fit', lambda: measure_body(pose, mask), 100),
               measure('before_render', lambda: old.render(raw.copy(), raw, mask, pose, face, keep, now=0)),
               measure('after_render', lambda: new.render(raw.copy(), raw, mask, pose, face, keep, now=0))]
    result = dict(baseline=args.baseline, style=args.style, opencv=cv2.__version__, opencv_threads=1,
                  camera=False, timings=timings,
                  limits='Synthetic geometry and warm CPU timings; no live camera acceptance or FPS claim.')
    (args.output / f'measurements-{args.style}.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
