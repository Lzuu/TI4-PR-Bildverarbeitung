"""Tests for the space-background replacement (foreground segmentation).

Pure, headless logic -- no camera, no GUI. Synthetic numpy frames stand in for
camera images.
"""

import cv2
import pytest
import numpy as np

from background import (foreground_mask, composite_space, load_space,
                        greenscreen_mask, MODES,
                        MODE_GREENSCREEN, MODE_NORMAL, MODE_OFF, MODE_YOLO)

H, W = 120, 160


def _solid(bgr):
    return np.full((H, W, 3), bgr, np.uint8)


def test_feathered_space_composite_softens_only_inside_the_person_boundary():
    frame=_solid((160,170,180));space=_solid((20,30,40))
    mask=np.zeros((H,W),np.uint8);mask[20:100,30:130]=255
    out=composite_space(frame,mask,space,feather=2.)
    assert np.array_equal(out[10,10],space[10,10])
    assert np.array_equal(out[60,80],(160,170,180))
    assert 20<out[20,80,0]<160


def test_identical_frames_give_empty_mask():
    ref = _solid((100, 100, 100))
    mask = foreground_mask(ref, ref.copy(), threshold=25)
    assert mask.shape == (H, W)
    assert mask.max() == 0


def test_foreground_block_is_detected():
    ref = _solid((100, 100, 100))
    frame = ref.copy()
    cv2.rectangle(frame, (40, 30), (120, 90), (10, 200, 10), -1)  # the "player"
    mask = foreground_mask(frame, ref, threshold=25)
    assert mask[60, 80] == 255      # inside the block -> foreground
    assert mask[5, 5] == 0          # far corner -> background


def test_foreground_mask_scaled_detects_block_full_size():
    # Segmentation runs at reduced resolution (perf), but the returned mask is
    # upscaled back to the full frame size and still marks the foreground.
    ref = _solid((100, 100, 100))
    frame = ref.copy()
    cv2.rectangle(frame, (40, 30), (120, 90), (10, 200, 10), -1)
    mask = foreground_mask(frame, ref, threshold=25, scale=0.5)
    assert mask.shape == (H, W)      # upscaled back to full frame size
    assert mask[60, 80] == 255       # block still detected
    assert mask[5, 5] == 0           # background still empty


def test_composite_writes_in_place():
    # Hot path: composite writes the backdrop into the frame buffer in place
    # rather than allocating a new full-frame array each call.
    frame = _solid((0, 0, 255))
    space = _solid((50, 20, 10))
    mask = np.zeros((H, W), np.uint8)
    mask[40:80, 50:100] = 255
    composite_space(frame, mask, space)
    assert tuple(int(c) for c in frame[5, 5]) == (50, 20, 10)   # background replaced
    assert tuple(int(c) for c in frame[60, 70]) == (0, 0, 255)  # foreground kept


def test_fill_holes_closes_interior_gap():
    ref = _solid((100, 100, 100))
    frame = ref.copy()
    cv2.rectangle(frame, (30, 20), (130, 100), (10, 200, 10), -1)   # player blob
    cv2.rectangle(frame, (70, 50), (90, 70), (100, 100, 100), -1)   # hole == background
    # Without hole filling, the low-contrast "face" region stays background.
    m0 = foreground_mask(frame, ref, threshold=25, scale=1.0, fill_holes=False)
    assert m0[60, 80] == 0
    # With hole filling, the interior gap becomes part of the solid silhouette.
    m1 = foreground_mask(frame, ref, threshold=25, scale=1.0, fill_holes=True)
    assert m1[60, 80] == 255


def test_small_noise_blob_is_dropped():
    ref = _solid((100, 100, 100))
    frame = ref.copy()
    cv2.rectangle(frame, (10, 10), (13, 13), (10, 200, 10), -1)     # tiny speck
    mask = foreground_mask(frame, ref, threshold=25, scale=1.0, fill_holes=True)
    assert mask.max() == 0


def test_load_space_generates_when_missing(tmp_path):
    path = str(tmp_path / "space.png")
    img = load_space((W, H), path=path)
    assert img is not None
    assert img.shape == (H, W, 3)


def test_load_space_resizes_existing(tmp_path):
    path = str(tmp_path / "space.png")
    cv2.imwrite(path, np.full((10, 10, 3), 7, np.uint8))
    img = load_space((W, H), path=path)
    assert img is not None and img.shape == (H, W, 3)


# --------------------------------------------------------------------------- #
# Green-screen chroma key
# --------------------------------------------------------------------------- #
def test_greenscreen_keys_out_green_keeps_player():
    frame = _solid((0, 255, 0))                                 # green screen (BGR)
    cv2.rectangle(frame, (40, 30), (120, 90), (0, 0, 255), -1)  # red "player"
    mask = greenscreen_mask(frame)
    assert mask.shape == (H, W)
    assert mask[60, 80] == 255      # player region kept
    assert mask[5, 5] == 0          # green keyed out -> background


def test_greenscreen_keeps_enclosed_green_hole_as_background():
    # Player loops their arms into a ring; the green *inside* the loop must stay
    # keyed out, not filled in. Regression: silhouette filling closed real holes.
    frame = _solid((0, 255, 0))                         # all green
    cv2.circle(frame, (80, 60), 40, (0, 0, 255), 18)    # red ring = the looped arms
    mask = greenscreen_mask(frame)
    assert mask[60, 80] == 0        # centre of the loop = enclosed green -> background
    assert mask[60, 40] == 255      # on the ring = player


def test_greenscreen_full_green_frame_is_all_background():
    # The whole point: a pure green field must be keyed out completely, never
    # left showing through.
    mask = greenscreen_mask(_solid((0, 255, 0)))
    assert mask.max() == 0


def test_greenscreen_keys_out_off_shade_and_shadowed_green():
    # Uneven lighting makes the green vary in brightness/saturation; all of it
    # must still be removed, not just the pixels in a narrow hue band.
    frame = _solid((0, 255, 0))
    cv2.rectangle(frame, (0, 0), (W, 40), (30, 150, 40), -1)      # darker, less sat. green
    cv2.rectangle(frame, (0, 80), (W, H), (60, 90, 30), -1)       # shadowed green
    cv2.rectangle(frame, (50, 45), (110, 75), (0, 0, 255), -1)    # red player in the middle band
    mask = greenscreen_mask(frame)
    assert mask[10, 80] == 0       # off-shade green -> background
    assert mask[110, 80] == 0      # shadowed green -> background
    assert mask[60, 80] == 255     # player kept


# --------------------------------------------------------------------------- #
# Background mode selection
# --------------------------------------------------------------------------- #
def test_modes_are_the_four_options():
    assert set(MODES) == {MODE_GREENSCREEN, MODE_NORMAL, MODE_YOLO, MODE_OFF}


# -- PERF-04 (#42): greenscreen on a reduced scale stays close to full size ---
def _green_scene():
    img = np.full((720, 1080, 3), (40, 190, 50), np.uint8)
    cv2.rectangle(img, (350, 300), (700, 720), (90, 80, 70), -1)            # torso
    cv2.circle(img, (525, 230), 70, (120, 150, 200), -1)                     # head
    cv2.line(img, (700, 400), (820, 300), (120, 150, 200), 40)               # arm
    return img


def test_greenscreen_half_scale_stays_close_to_full_scale():
    from background import greenscreen_mask
    img = _green_scene()
    full = greenscreen_mask(img, scale=1.0) > 0
    half = greenscreen_mask(img, scale=0.5)
    assert half.shape == img.shape[:2]                      # back at full size
    half = half > 0
    iou = (full & half).sum() / (full | half).sum()
    assert iou > 0.99
    assert (full ^ half).sum() < 0.002 * full.size          # < 0.2 % of the pixels differ




# -- PERF-11 (#58): feather only in the person's rectangle, same picture -------
def _full_frame_feather(frame, mask, space, feather):
    """The former whole-frame version, kept as the test oracle."""
    distance = cv2.distanceTransform(mask, cv2.DIST_L2, 3)
    weight = np.minimum(distance / max(float(feather), .1), 1).astype(np.float32)
    return cv2.blendLinear(frame, space, weight, 1 - weight)


def _soft_person(shape, center):
    mask = np.zeros(shape, np.uint8)
    cv2.ellipse(mask, center, (60, 110), 15, 0, 360, 255, -1, cv2.LINE_AA)   # soft edge
    cv2.circle(mask, center, 12, 0, -1)                                       # hole
    cv2.circle(mask, (20, 20), 6, 255, -1)                                    # second blob
    return mask


@pytest.mark.parametrize('center', [(160, 150), (30, 150), (300, 230)])  # middle, left/bottom edge
@pytest.mark.parametrize('feather', [1.5, 4.])
def test_feather_in_the_person_rectangle_equals_the_whole_frame_feather(center, feather):
    rng = np.random.default_rng(1)
    frame = rng.integers(0, 256, (240, 320, 3), dtype=np.uint8)
    space = rng.integers(0, 256, frame.shape, dtype=np.uint8)
    mask = _soft_person(frame.shape[:2], center)
    expected = _full_frame_feather(frame, mask, space, feather)
    assert np.array_equal(composite_space(frame.copy(), mask, space, feather=feather), expected)


def test_feather_without_a_person_shows_only_space():
    frame = np.full((40, 60, 3), 90, np.uint8)
    space = np.full_like(frame, 7)
    out = composite_space(frame, np.zeros((40, 60), np.uint8), space, feather=1.5)
    assert np.array_equal(out, space)



# -- #144: the greenscreen's left and right edge set the zoom ---------------------
import background

def _studio(h=540, w=960, left=200, right=760):
    """Room (grey) with a green screen from ``left`` to ``right``, a person in front."""
    frame = np.full((h, w, 3), (90, 95, 100), np.uint8)
    frame[40:, left:right] = (0, 200, 0)
    frame[150:, 420:540] = (128, 128, 128)
    return frame


def test_green_span_finds_the_left_and_right_edge_of_the_screen():
    x0, x1, y0, y1 = background.green_span(_studio())
    assert abs(x0 - 200) <= 4 and abs(x1 - 760) <= 4
    assert abs(y0 - 40) <= 4 and y1 >= 535


def test_green_span_ignores_a_little_green_and_needs_a_screen():
    frame = np.full((540, 960, 3), (90, 95, 100), np.uint8)
    assert background.green_span(frame) is None
    frame[100:130, 50:80] = (0, 200, 0)                    # small green object only
    assert background.green_span(frame) is None


# -- steadier mask edge (greenscreen flicker) -------------------------------------
from background import MaskSmoother


def _block(x0, x1):
    mask = np.zeros((H, W), np.uint8)
    mask[20:100, x0:x1] = 255
    return mask


def test_a_one_frame_edge_flip_does_not_reach_the_output():
    smoother = MaskSmoother()
    steady = _block(40, 100)
    for _ in range(3):
        out = smoother.update(steady)
    out = smoother.update(_block(40, 104))         # edge grows by 4 px for one frame
    assert np.array_equal(out, steady)
    out = smoother.update(_block(40, 96))          # ... and shrinks for one frame
    assert np.array_equal(out, steady)


def test_a_lasting_change_shows_after_two_frames():
    smoother = MaskSmoother()
    for _ in range(3):
        smoother.update(_block(40, 100))
    moved = _block(40, 120)
    smoother.update(moved)
    assert np.array_equal(smoother.update(moved), moved)


def test_the_first_mask_and_a_new_shape_pass_through_unchanged():
    smoother = MaskSmoother()
    first = _block(40, 100)
    assert np.array_equal(smoother.update(first), first)
    small = np.zeros((60, 80), np.uint8)
    small[10:50, 20:60] = 255
    assert np.array_equal(smoother.update(small), small)


def test_reset_forgets_the_old_mask():
    smoother = MaskSmoother()
    for _ in range(3):
        smoother.update(_block(40, 100))
    smoother.reset()
    other = _block(10, 30)
    assert np.array_equal(smoother.update(other), other)


def test_output_is_a_new_array_so_callers_cannot_corrupt_the_state():
    smoother = MaskSmoother()
    out = smoother.update(_block(40, 100))
    out[:] = 0
    assert smoother.update(_block(40, 100)).any()
