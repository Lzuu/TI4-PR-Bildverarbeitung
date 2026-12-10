"""Reproduce #109 previews and warm before/after timings without webcam/models.

python tools/preview_suit_proportions.py
python tools/preview_suit_proportions.py --style fabric
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.preview_body_fit import main as preview
from suit_proportions import PARTS, PROPORTIONS
from suit_rig import load_assets


def main():
    if '--baseline' not in sys.argv:
        sys.argv.extend(('--baseline', 'e237c46'))
    if '--style' not in sys.argv:
        sys.argv.extend(('--style', 'rig'))
    if '--output' not in sys.argv:
        sys.argv.extend(('--output', str(ROOT.parent/'docs/suit-proportions-109')))
    preview()
    output = Path(sys.argv[sys.argv.index('--output')+1])
    _, meta = load_assets()
    widths = PROPORTIONS.widths(1.0, meta)
    audit = {name:dict(reference=spec.reference,
                        body_relative_width=widths[name],
                        maximum_body_width=widths[name]*meta[name]['maximum_width']/meta[name]['width'],
                        proximal_body_width=widths[name]*meta[name]['proximal_width']/meta[name]['width'],
                        distal_body_width=widths[name]*meta[name]['distal_width']/meta[name]['width'])
             for name, spec in PARTS.items()}
    (output/'material-audit.json').write_text(json.dumps(audit, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
