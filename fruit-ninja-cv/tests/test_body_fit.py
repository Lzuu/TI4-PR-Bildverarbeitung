"""Image-space fit: body shape, arm contamination and bounded missing geometry."""
import cv2
import numpy as np
import pytest

from pose_tracking import Pose
from body_fit import measure_body


def body(width=100, length=140, scale=1, angle=0, arms=False):
    points = np.zeros((33, 3), np.float32)
    confidence = np.zeros(33, np.float32)
    joints = {11: (-50, 0), 12: (50, 0), 23: (-32, length), 24: (32, length)}
    if arms:
        joints.update({13: (-width / 2 - 15, 60), 15: (-width / 2 - 15, length),
                       14: (width / 2 + 15, 60), 16: (width / 2 + 15, length)})
        if arms == 'side':
            joints.update({13: (-110, 20), 15: (-180, 20), 14: (110, 20), 16: (180, 20)})
        elif arms == 'up':
            joints.update({13: (-90, -50), 15: (-100, -130), 14: (90, -50), 16: (100, -130)})
        elif arms == 'cross':
            joints.update({13: (-65, 75), 15: (65, 65), 14: (65, 75), 16: (-65, 65)})
    rotation = cv2.getRotationMatrix2D((0, 0), angle, scale)[:, :2]
    origin = np.float32((250, 100)) * scale
    for i, xy in joints.items():
        points[i, :2] = rotation @ xy + origin
        confidence[i] = 1
    mask = np.zeros((round(400 * scale), round(500 * scale)), np.uint8)
    quad = np.float32([(-width / 2, 0), (width / 2, 0),
                       (width / 2, length + 8), (-width / 2, length + 8)])
    cv2.fillConvexPoly(mask, np.rint(quad @ rotation.T + origin).astype(np.int32), 255)
    if arms:
        for a, b in ((11, 13), (13, 15), (12, 14), (14, 16)):
            cv2.line(mask, tuple(np.rint(points[a, :2]).astype(int)),
                     tuple(np.rint(points[b, :2]).astype(int)), 255, round(38 * scale))
    return Pose(points, confidence), mask


@pytest.mark.parametrize('scale,angle', [(0.65, 0), (1, 25), (1.4, -25)])
def test_fit_follows_scale_and_lean(scale, angle):
    expected = measure_body(*body(width=120, length=175))
    actual = measure_body(*body(width=120, length=175, scale=scale, angle=angle))
    for name in ('shoulder_width', 'hip_width', 'torso_length'):
        assert getattr(actual, name) / scale == pytest.approx(getattr(expected, name), rel=.04)
    assert actual.quality == 'mask'


def test_different_body_shapes_keep_their_width_and_length():
    slim = measure_body(*body(width=90, length=110))
    broad = measure_body(*body(width=130, length=190))
    assert broad.shoulder_width > slim.shoulder_width * 1.15
    assert broad.hip_width > slim.hip_width * 1.2
    assert broad.torso_length > slim.torso_length * 1.6


def test_translation_and_mirroring_keep_anatomical_dimensions():
    pose, mask = body(width=120, length=175, angle=15)
    expected = measure_body(pose, mask)
    shifted = pose.copy()
    shifted.points[:, :2] += (12, 8)
    shifted_mask = cv2.warpAffine(mask, np.float32([[1,0,12],[0,1,8]]), (mask.shape[1],mask.shape[0]))
    mirrored = pose.copy()
    mirrored.points[:, 0] = mask.shape[1] - 1 - mirrored.points[:, 0]
    for actual in (measure_body(shifted, shifted_mask), measure_body(mirrored, mask[:, ::-1])):
        for name in ('shoulder_width', 'hip_width', 'torso_length'):
            assert getattr(actual, name) == pytest.approx(getattr(expected, name), rel=.02)


@pytest.mark.parametrize('arms', [True, 'side', 'up', 'cross'])
def test_connected_arms_do_not_become_torso_width(arms):
    expected = measure_body(*body())
    actual = measure_body(*body(arms=arms))
    assert actual.shoulder_width <= expected.shoulder_width * 1.08
    assert actual.hip_width <= expected.hip_width * 1.08


@pytest.mark.parametrize('fault', ['missing_hips', 'far_hips', 'empty', 'all_foreground', 'edge'])
def test_unreliable_measurements_have_bounded_fallback(fault):
    pose, mask = body(angle=15)
    if fault == 'missing_hips':
        pose.confidence[[23, 24]] = 0
    elif fault == 'far_hips':
        pose.points[[23, 24], 1] += 5000
    elif fault == 'empty':
        mask[:] = 0
    elif fault == 'all_foreground':
        mask[:] = 255
    else:
        pose.points[:, 0] -= 245
        mask = np.roll(mask, -245, axis=1)
        mask[:, 255:] = 0
    fit = measure_body(pose, mask)
    assert fit.quality in ('pose', 'estimated')
    assert 95 <= fit.shoulder_width <= 145
    assert 65 <= fit.hip_width <= 145
    assert 65 <= fit.torso_length <= 240
    assert np.isfinite(fit.quad()).all()


def test_missing_shoulders_do_not_invent_body_measurements():
    pose, mask = body()
    pose.confidence[11] = 0
    assert measure_body(pose, mask) is None


def test_impossible_tracking_jump_is_rejected_before_sampling_a_huge_mask_run():
    pose, mask = body()
    pose.points[12, 0] = 1e9
    assert measure_body(pose, mask) is None


def test_fabric_ignores_unsupported_hips_but_uses_visible_body_length():
    pose, mask = body(length=190)
    assert measure_body(pose, mask, require_hip_support=True).torso_length == pytest.approx(190)
    for bad in (np.zeros_like(mask), np.full_like(mask, 255), mask[:180]):
        fit = measure_body(pose, bad, require_hip_support=True)
        assert fit.quality == 'estimated' and fit.torso_length == pytest.approx(135)


@pytest.mark.parametrize('style', ['rig', 'fabric'])
def test_renderer_consumes_shared_model_and_drops_it_on_tracking_loss(monkeypatch, style):
    import config
    from suit_rig import SuitRenderer
    monkeypatch.setattr(config, 'SUIT_STYLE', style)
    pose, mask = body(width=120, length=190)
    raw = np.full((*mask.shape, 3), 80, np.uint8)
    renderer = SuitRenderer()
    renderer.render(raw.copy(), raw, mask, pose=pose, now=0)
    quad = next(p for p in renderer.last_parts if p['name'] == 'torso')['endpoints']
    assert np.allclose(quad, renderer.measurements.quad())
    assert renderer.measurements.torso_length == pytest.approx(190)
    pose.confidence[[11, 12]] = 0
    renderer.render(raw.copy(), raw, mask, pose=pose, now=.05)
    assert renderer.measurements is None
    assert not renderer.last_parts


def test_torso_length_fallback_is_smoothed_and_new_source_starts_fresh(monkeypatch):
    import config
    from suit_rig import SuitRenderer
    monkeypatch.setattr(config, 'SUIT_STYLE', 'fabric')
    pose, mask = body(length=190)
    raw = np.full((*mask.shape, 3), 80, np.uint8)
    renderer = SuitRenderer()
    renderer.render(raw.copy(), raw, mask, pose=pose, now=0, source=0)
    pose.confidence[[23, 24]] = 0
    renderer.render(raw.copy(), raw, mask, pose=pose, now=1/30, source=0)
    quad = next(p for p in renderer.last_parts if p['name'] == 'torso')['endpoints']
    length = np.linalg.norm(quad[2:].mean(axis=0) - quad[:2].mean(axis=0))
    assert length == pytest.approx(190)  # brief hip-only loss preserves measured proportions
    renderer.render(raw.copy(), raw, mask, pose=pose, now=.5, source=0)
    quad = next(p for p in renderer.last_parts if p['name'] == 'torso')['endpoints']
    length = np.linalg.norm(quad[2:].mean(axis=0) - quad[:2].mean(axis=0))
    assert 135 < length < 190  # hold expires; fallback is approached smoothly
    renderer.render(raw.copy(), raw, mask, pose=pose, now=.6, source=1)
    quad = next(p for p in renderer.last_parts if p['name'] == 'torso')['endpoints']
    assert np.linalg.norm(quad[2:].mean(axis=0) - quad[:2].mean(axis=0)) == pytest.approx(135)
