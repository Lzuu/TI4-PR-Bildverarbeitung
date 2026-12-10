"""#109: actual material sizes, common body scale and bounded hand geometry."""
import cv2
import numpy as np
import pytest

import config
from suit_proportions import PROPORTIONS, material_metrics
from suit_rig import SuitRenderer
from tools.preview_suit import scene


def visible_width(renderer, part, endpoint):
    image = renderer.assets[part['asset']].image
    meta = renderer.meta[part['asset']]
    y = round(meta['anchors'][endpoint][1] * image.shape[0])
    cols = np.flatnonzero(image[y, :, 3] > 32)
    a = np.array((cols[0], y, 1))
    b = np.array((cols[-1] + 1, y, 1))
    return np.linalg.norm(part['matrix'] @ b - part['matrix'] @ a)


@pytest.mark.parametrize('reference', ['maximum','proximal'])
def test_faint_canvas_haze_does_not_count_as_garment_width(reference):
    image = np.zeros((100, 100, 4), np.uint8)
    image[:, :, 3] = 1
    image[10:90, 30:70, 3] = 255
    metrics = material_metrics(image, ((.5, .2), (.5, .8)), reference)
    assert metrics['width'] * 100 == pytest.approx(40)
    padded = cv2.copyMakeBorder(image, 0, 0, 50, 50, cv2.BORDER_CONSTANT)
    other = material_metrics(padded, ((.5, .2), (.5, .8)), reference)
    assert other['width'] * 200 == pytest.approx(40)


def test_invalid_empty_material_is_rejected():
    with pytest.raises(ValueError):
        material_metrics(np.zeros((40, 40, 4), np.uint8), ((.5,.2),(.5,.8)), 'proximal')


@pytest.mark.parametrize('scale', [.65, 1, 1.4])
def test_cuffs_match_actual_material_and_scale_together(monkeypatch, scale):
    monkeypatch.setattr(config, 'SUIT_STYLE', 'rig')
    raw, mask, pose, face, keep = scene('side', scale=scale)
    renderer = SuitRenderer()
    renderer.render(raw.copy(), raw, mask, pose, face, keep, now=0)
    parts = {p['name']:p for p in renderer.last_parts}
    for side in ('l','r'):
        upper, fore, glove = [parts[name+'_'+side] for name in ('upper_arm','forearm','glove')]
        assert visible_width(renderer, upper, 1) == pytest.approx(visible_width(renderer, fore, 0), rel=.08)
        assert visible_width(renderer, glove, 0) == pytest.approx(visible_width(renderer, fore, 1), rel=.04)
        if 'boot_'+side in parts:
            assert visible_width(renderer, parts['boot_'+side], 0) == pytest.approx(
                visible_width(renderer, parts['shin_'+side], 1), rel=.04)
    widths = PROPORTIONS.widths(renderer._body_size, renderer.meta)
    for name in ('upper_arm', 'forearm', 'glove', 'thigh', 'shin', 'boot'):
        if name+'_l' not in parts:  # feet are genuinely cropped in the close-up scene
            assert name in ('shin','boot') and scale > 1
            continue
        assert parts[name+'_l']['width'] == pytest.approx(widths[name])
        assert parts[name+'_r']['width'] == pytest.approx(widths[name])


def test_short_bones_do_not_shrink_widths_or_make_unbounded_gloves(monkeypatch):
    monkeypatch.setattr(config, 'SUIT_STYLE', 'rig')
    raw, mask, pose, face, keep = scene('side')
    renderer = SuitRenderer()
    renderer.render(raw.copy(),raw,mask,pose,face,keep,now=0)
    before = {p['name']:p for p in renderer.last_parts}
    pose.points[13,:2] = pose.points[11,:2]+(4,1)
    pose.points[15,:2] = pose.points[13,:2]+(3,1)
    pose.points[19,:2] = pose.points[15,:2]+(0,.1)
    # Keep body/mask constant: only projected arm lengths change.
    renderer.render(raw.copy(),raw,mask,pose,face,keep,now=.03)
    after = {p['name']:p for p in renderer.last_parts}
    for name in ('upper_arm_l','forearm_l','glove_l'):
        assert after[name]['width'] == pytest.approx(before[name]['width'], rel=.03)
    glove = after['glove_l']
    length = np.linalg.norm(glove['endpoints'][1]-glove['endpoints'][0])
    assert length / renderer._body_size == pytest.approx(PROPORTIONS.hand_min+PROPORTIONS.hand_back)


def test_hand_orientation_falls_back_to_forearm_and_lost_wrist_hides_it():
    _, _, pose, _, _ = scene('side')
    pose.confidence[19] = 0
    segment = PROPORTIONS.hand_segment(pose, 13, 15, 19, 200)
    assert segment is not None
    d = pose.points[15,:2]-pose.points[13,:2]
    h = segment[1]-segment[0]
    assert d[0]*h[1]-d[1]*h[0] == pytest.approx(0, abs=.01)
    pose.confidence[15] = 0
    assert PROPORTIONS.hand_segment(pose, 13, 15, 19, 200) is None
