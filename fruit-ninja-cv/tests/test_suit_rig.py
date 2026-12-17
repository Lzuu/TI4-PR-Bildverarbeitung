"""Render invariants; these test pixels and geometry, not a particular artwork."""
import cv2
import numpy as np
import pytest

import config

from suit_rig import alpha_over, segment_transform, SuitRenderer, load_assets
from test_pose_tracking import sample_pose
from suit_proportions import PROPORTIONS


@pytest.fixture(autouse=True)
def _rig_style(monkeypatch):
    """The tests in this file describe the articulated sprite suit (#121: 'rig');
    the fabric-style tests switch it themselves."""
    monkeypatch.setattr(config, "SUIT_STYLE", "rig")


def test_alpha_over_uses_premultiplied_color_without_a_black_fringe():
    image=np.full((40,40,3),100,np.uint8)
    sprite=np.zeros((10,10,4),np.uint8)
    sprite[2:8,2:8]=(240,220,200,128)
    alpha_over(image,sprite,np.array([[1,0,10],[0,1,10]],np.float32))
    assert np.allclose(image[14,14],(170,160,150),atol=1)
    assert np.array_equal(image[10,10],(100,100,100))


def test_segment_affine_maps_both_anchors_and_rotates_width_perpendicular():
    anchors=((50,10),(50,90))
    matrix=segment_transform(anchors,(20,30),(100,30),width=24,source_width=60)
    mapped=cv2.transform(np.array([anchors],np.float32),matrix)[0]
    assert np.allclose(mapped,((20,30),(100,30)),atol=1e-4)
    assert abs(matrix[0,0])<1e-5


def test_left_and_right_gloves_are_mirrored_without_moving_wrist_anchors():
    renderer=SuitRenderer()
    endpoints=np.float32([[50,30],[50,70]])
    left=renderer._part('glove','glove_l',endpoints,30)
    right=renderer._part('glove','glove_r',endpoints,30)
    assert np.linalg.det(left['matrix'][:,:2])*np.linalg.det(right['matrix'][:,:2])<0
    h,w=renderer.assets['glove'].image.shape[:2]
    anchors=np.asarray(renderer.meta['glove']['anchors'],np.float32)*(w,h)
    for part in (left,right):
        assert np.allclose(cv2.transform(anchors[None],part['matrix'])[0],endpoints,atol=1e-4)


def test_partially_offscreen_sprite_does_not_wrap_or_change_far_background():
    frame=np.full((50,50,3),30,np.uint8)
    sprite=np.full((20,20,4),255,np.uint8)
    alpha_over(frame,sprite,np.array([[1,0,-15],[0,1,8]],np.float32))
    assert (frame[10,1]==255).all()
    assert (frame[:,20:]==30).all()


def test_compositing_respects_current_person_mask_including_holes():
    frame=np.full((200,160,3),35,np.uint8)
    raw=np.full_like(frame,(100,140,180))
    mask=np.zeros((200,160),np.uint8)
    mask[20:190,30:130]=255
    mask[100:115,75:85]=0
    renderer=SuitRenderer()
    out=renderer.render(frame,raw,mask,pose=sample_pose(),face=(64,18,32,36),now=0)
    assert np.array_equal(out[105,80],(35,35,35))
    assert np.array_equal(out[180,150],(35,35,35))


def test_original_face_is_visible_even_when_input_canvas_head_is_already_painted():
    raw=np.full((240,320,3),(75,130,190),np.uint8)
    cv2.circle(raw,(150,60),4,(20,25,30),-1)
    cv2.circle(raw,(170,60),4,(20,25,30),-1)
    frame=np.full_like(raw,240)
    mask=np.full(raw.shape[:2],255,np.uint8)
    out=SuitRenderer().render(frame,raw,mask,face=(130,30,60,80),now=0)
    # Facial features and the centre of the face survive the clear glass.
    assert np.max(np.abs(out[60,150].astype(int)-raw[60,150]))<=10
    assert np.mean(np.abs(out[45:95,140:180].astype(float)-raw[45:95,140:180]))<10


def test_current_marker_is_restored_from_raw_even_if_yolo_excluded_it():
    raw=np.full((200,160,3),90,np.uint8)
    keep=np.zeros((200,160),np.uint8);keep[80:100,75:85]=255
    raw[keep>0]=(180,0,255)
    mask=np.full((200,160),255,np.uint8);mask[keep>0]=0
    out=SuitRenderer().render(np.zeros_like(raw),raw,mask,pose=sample_pose(),keep=keep,now=0)
    assert np.array_equal(out[keep>0],raw[keep>0])


def test_camera_backdrop_does_not_leak_into_the_helmet_cavity():
    raw=np.full((240,320,3),(0,200,0),np.uint8)
    mask=np.zeros(raw.shape[:2],np.uint8)
    cv2.ellipse(mask,(160,70),(30,44),0,0,360,255,-1)
    cv2.rectangle(mask,(125,105),(195,239),255,-1)
    raw[mask>0]=(75,130,190)
    out=SuitRenderer().render(np.full_like(raw,(25,20,15)),raw,mask,
                              face=(130,30,60,80),now=0)
    # Beside the face but inside the large opening: dark helmet interior, no green wall.
    assert int(out[70,124,1])-max(int(out[70,124,0]),int(out[70,124,2]))<15
    assert np.max(np.abs(out[65,160].astype(int)-raw[65,160]))<=10


def test_missing_player_is_a_noop_and_clears_head_history():
    renderer=SuitRenderer()
    frame=np.full((200,160,3),40,np.uint8)
    mask=np.full((200,160),255,np.uint8)
    renderer.render(frame.copy(),frame,mask,face=(60,15,40,45),now=0)
    out=renderer.render(frame.copy(),frame,np.zeros_like(mask),now=.05)
    assert np.array_equal(out,frame)
    assert renderer.head is None


def test_all_foreground_mask_does_not_overflow_distance_shading():
    frame=np.full((80,80,3),80,np.uint8)
    with np.errstate(over='raise'):
        SuitRenderer().render(frame.copy(),frame,np.full((80,80),255,np.uint8),now=0)


def test_packaged_helmet_has_real_transparent_opening_and_parts_have_alpha():
    assets,_=load_assets()
    for sprite in assets.values():
        assert sprite.image[0,0,3]==0
        assert np.count_nonzero(sprite.image[:,:,3])>100
    helmet=assets['helmet']
    h,w=helmet.image.shape[:2]
    assert helmet.image[h//2,w//2,3]==0
    assert helmet.opening[h//2,w//2]>0


def test_expired_pose_and_face_restore_original_head_instead_of_painting_it_white():
    renderer=SuitRenderer()
    raw=np.full((200,160,3),(70,125,180),np.uint8)
    mask=np.full((200,160),255,np.uint8)
    renderer.render(raw.copy(),raw,mask,face=(60,15,40,45),now=0)
    out=renderer.render(raw.copy(),raw,mask,now=.4)
    assert np.array_equal(out[20:50,65:95],raw[20:50,65:95])


def test_head_size_stays_calibrated_when_yunet_briefly_loses_the_face():
    renderer=SuitRenderer()
    pose=sample_pose();pose.points[2,:2]=(70,30);pose.points[5,:2]=(90,30)
    raw=np.full((200,160,3),90,np.uint8);mask=np.full((200,160),255,np.uint8)
    renderer.render(raw.copy(),raw,mask,pose=pose,face=(60,15,40,45),now=0)
    moved=pose.copy();moved.points[:,:2]+=(3,1)
    renderer.render(raw.copy(),raw,mask,pose=moved,face=None,now=.04)
    assert abs(renderer.head[0][2]-40)<2
    assert abs(renderer.head[0][3]-45)<2


def test_renderer_does_not_modify_the_original_camera_buffer():
    raw=np.full((200,160,3),(60,110,160),np.uint8);before=raw.copy()
    SuitRenderer().render(raw.copy(),raw,np.full((200,160),255,np.uint8),pose=sample_pose(),now=0)
    assert np.array_equal(raw,before)


def test_tracked_body_without_reliable_head_never_paints_the_face_white():
    pose=sample_pose();pose.confidence[:11]=0
    raw=np.full((200,160,3),(70,125,180),np.uint8)
    mask=np.full((200,160),255,np.uint8)
    out=SuitRenderer().render(raw.copy(),raw,mask,pose=pose,face=None,now=0)
    assert np.array_equal(out[15:35,65:95],raw[15:35,65:95])


def test_head_expires_after_short_dropout_and_a_new_source_resets_it():
    renderer=SuitRenderer()
    frame=np.full((240,320,3),90,np.uint8)
    mask=np.full(frame.shape[:2],255,np.uint8)
    renderer.render(frame.copy(),frame,mask,face=(130,30,60,80),now=0,source=0)
    renderer.render(frame.copy(),frame,mask,now=.05,source=0)
    assert renderer.head is not None
    renderer.render(frame.copy(),frame,mask,now=.5,source=0)
    assert renderer.head is None
    renderer.render(frame.copy(),frame,mask,face=(130,30,60,80),now=.6,source=0)
    renderer.render(frame.copy(),frame,mask,now=.63,source=1)
    assert renderer.head is None


def test_torso_and_raised_forearm_are_distinct_transformed_parts():
    renderer=SuitRenderer()
    pose=sample_pose();pose.points[13,:2]=(35,30);pose.points[15,:2]=(55,5)
    raw=np.full((200,160,3),80,np.uint8)
    mask=np.full((200,160),255,np.uint8)
    renderer.render(raw.copy(),raw,mask,pose=pose,now=0)
    names=[p['name'] for p in renderer.last_parts]
    assert 'torso' in names and 'forearm_l' in names
    arm=next(p for p in renderer.last_parts if p['name']=='forearm_l')
    assert np.allclose(arm['endpoints'],pose.points[[13,15],:2])


def test_torso_waist_adapts_to_body_outline_not_only_distance_between_hip_joints():
    pose=sample_pose()
    raw=np.full((200,160,3),80,np.uint8)
    # Plausible body outline relative to 50px shoulder landmarks. Whole-frame
    # widths (the old fixture) are now rejected as contamination, not body size.
    narrow=np.zeros((200,160),np.uint8);narrow[10:190,54:106]=255
    wide=np.zeros_like(narrow);wide[10:190,45:115]=255
    r=SuitRenderer();r.render(raw.copy(),raw,narrow,pose=pose,now=0)
    first=next(p for p in r.last_parts if p['name']=='torso')['endpoints']
    r=SuitRenderer();r.render(raw.copy(),raw,wide,pose=pose,now=0)
    second=next(p for p in r.last_parts if p['name']=='torso')['endpoints']
    assert np.linalg.norm(second[3]-second[2])>np.linalg.norm(first[3]-first[2])


def test_common_fit_uses_torso_outline_and_is_bilateral():
    pose=sample_pose();mask=np.zeros((200,160),np.uint8);mask[55:150,20:140]=255
    r=SuitRenderer()
    scale=r.body_scale(pose,mask)
    assert scale>=np.linalg.norm(pose.points[11,:2]-pose.points[12,:2])
    raw=np.full((200,160,3),80,np.uint8)
    r.render(raw.copy(),raw,mask,pose=pose,now=0)
    parts={p['name']:p for p in r.last_parts}
    assert parts['forearm_l']['width']==parts['forearm_r']['width']
    # Glove width now denotes the cuff, not the whole palm/transparent canvas.
    assert parts['glove_l']['width']==pytest.approx(PROPORTIONS.widths(scale,r.meta)['glove'])


def test_short_finger_projection_does_not_create_a_tiny_glove():
    pose=sample_pose();pose.points[19,:2]=pose.points[15,:2]+(0,1)
    raw=np.full((200,160,3),80,np.uint8)
    r=SuitRenderer();r.render(raw.copy(),raw,np.full((200,160),255,np.uint8),pose=pose,now=0)
    glove=next(p for p in r.last_parts if p['name']=='glove_l')
    forearm=next(p for p in r.last_parts if p['name']=='forearm_l')
    assert np.linalg.norm(glove['endpoints'][1]-glove['endpoints'][0])>=forearm['width']*.8


def test_sleeve_cuffs_have_matching_visible_widths_not_only_matching_canvases():
    r=SuitRenderer()
    widths=[]
    for name,endpoint,factor in [('upper_arm',1,.504),('forearm',0,.486)]:
        sprite=r.assets[name];meta=r.meta[name]
        row=round(meta['anchors'][endpoint][1]*sprite.image.shape[0])
        columns=np.flatnonzero(sprite.image[row,:,3]>128)
        widths.append((columns[-1]-columns[0]+1)/(meta['width']*sprite.image.shape[1])*factor)
    assert min(widths)/max(widths)>.9
    assert min(widths)>.405


def test_short_projected_arm_keeps_wide_sleeve_and_joint_overlap():
    pose=sample_pose();pose.points[13,:2]=(57,70);pose.points[15,:2]=(90,68)
    r=SuitRenderer();raw=np.full((200,160,3),80,np.uint8)
    r.render(raw.copy(),raw,np.full((200,160),255,np.uint8),pose=pose,now=0)
    parts={p['name']:p for p in r.last_parts}
    arm=parts['upper_arm_l'];forearm=parts['forearm_l']
    widths=PROPORTIONS.widths(r._body_size,r.meta)
    assert np.isclose(arm['width'],widths['upper_arm'])
    assert np.isclose(forearm['width'],widths['forearm'])
    assert np.isclose(parts['glove_l']['width'],widths['glove'])
    assert np.linalg.norm(arm['fit_endpoints'][1]-pose.points[13,:2])>=arm['width']*.18
    assert np.linalg.norm(forearm['fit_endpoints'][0]-pose.points[13,:2])>=forearm['width']*.18


def test_sleeve_follows_fast_arm_motion_without_position_smoothing_or_ghosts():
    from tools.preview_suit import scene
    r=SuitRenderer()
    for tick,kind in enumerate(('down','side','cross','up','down')):
        raw,mask,pose,face,keep=scene(kind)
        out=r.render(raw.copy(),raw,mask,pose,face,keep,now=tick*.033)
        parts={p['name']:p for p in r.last_parts}
        assert np.allclose(parts['forearm_l']['endpoints'],pose.points[[13,15],:2])
        assert np.array_equal(out[keep>0],raw[keep>0])
        assert parts['upper_arm_l']['width']==parts['upper_arm_r']['width']
    # Losing one wrist hides its forearm immediately; do not retain the last pose.
    pose.confidence[15]=0
    r.render(raw.copy(),raw,mask,pose,face,keep,now=.2)
    assert 'forearm_l' not in {p['name'] for p in r.last_parts}


def test_sleeve_padding_is_not_cut_back_to_the_narrow_real_arm():
    from tools.preview_suit import scene
    raw,mask,pose,face,keep=scene('side')
    out=SuitRenderer().render(raw.copy(),raw,mask,pose,face,keep,now=0)
    # Outside the real arm but inside the intentionally narrower #109 sleeve.
    assert mask[271,330]==0
    assert np.linalg.norm(out[271,330].astype(float)-raw[271,330])>80
    assert np.array_equal(out[280,330],raw[280,330])
    assert np.array_equal(out[310,330],raw[310,330])


# -- #97: the helmet runs in uint8 and the cost no longer explodes with the face size -------
def _reference_helmet(self, frame, original, head, phase, person_mask):
    """The float32 helmet from before #97 (the picture the fast version must reproduce)."""
    from suit_rig import _warp_roi
    (fx, fy, fw, fh), angle = head
    sprite = self.assets["helmet"]
    h, w = sprite.image.shape[:2]
    opening = self.meta["helmet"]
    center = np.asarray(opening["opening_center"]) * (w, h)
    axes = np.asarray(opening["opening_axes"]) * (w, h)
    sx, sy = fw * 0.66 / axes[0], fh * 0.48 / axes[1]
    radians = np.radians(angle)
    rotation = np.float32([[np.cos(radians), -np.sin(radians)], [np.sin(radians), np.cos(radians)]])
    linear = rotation @ np.diag((sx, sy))
    target = np.array((fx + fw / 2, fy + fh * 0.5))
    matrix = np.column_stack((linear, target - linear @ center)).astype(np.float32)
    glint = np.exp(-(((sprite.glass_x + 0.77 + 0.025 * np.sin(phase * 0.35)) / 0.065) ** 2))
    from suit_rig import GLASS_UNIT
    edge = sprite.glass_edge.astype(np.float32) / GLASS_UNIT      # stored as uint8 since #97
    glass = edge + (glint[None, :] * 0.07).astype(np.float32)
    warped = _warp_roi(cv2.merge([sprite.opening, glass]), matrix, frame.shape)
    x0, y0, x1, y1, fields = warped
    coverage, glass = fields[:, :, 0], fields[:, :, 1]
    roi, raw = frame[y0:y1, x0:x1], original[y0:y1, x0:x1]
    coverage = np.clip(coverage, 0, 1)
    support = person_mask[y0:y1, x0:x1].astype(np.float32) / 255
    face_support = np.zeros(support.shape, np.uint8)
    cv2.ellipse(face_support, (round(fx + fw / 2 - x0), round(fy + fh / 2 - y0)),
                (max(1, round(fw * 0.5)), max(1, round(fh * 0.53))), angle, 0, 360, 255, -1,
                cv2.LINE_AA)
    support = np.maximum(support, face_support / 255.0)
    interior = np.array((31, 34, 38), np.float32)
    camera = raw * support[:, :, None] + interior * (1 - support[:, :, None])
    roi[:] = (camera * coverage[:, :, None] + roi * (1 - coverage[:, :, None])).astype(np.uint8)
    alpha_over(frame, sprite, matrix)
    strength = glass * coverage
    tint = np.array((220, 225, 230), np.float32)
    roi[:] = np.clip(roi * (1 - strength[:, :, None]) + tint * strength[:, :, None], 0, 255
                     ).astype(np.uint8)


def _helmet_scene(face_width):
    rng = np.random.default_rng(5)
    raw = rng.integers(0, 255, (720, 960, 3), dtype=np.uint8)
    frame = cv2.GaussianBlur(rng.integers(0, 255, (720, 960, 3), dtype=np.uint8), (0, 0), 6)
    person = np.zeros((720, 960), np.uint8)
    cv2.ellipse(person, (480, 420), (face_width, int(face_width * 1.6)), 0, 0, 360, 255, -1)
    head = ((480 - face_width // 2, 250, face_width, int(face_width * 1.3)), 7.0)
    return raw, frame, person, head


def test_fast_helmet_matches_the_float_helmet_within_three_grey_levels():
    # worst case is pure noise; rounding in uint8 may cost a single pixel a 4th level
    for width in (100, 180, 300):
        raw, frame, person, head = _helmet_scene(width)
        expected, got = frame.copy(), frame.copy()
        renderer = SuitRenderer()
        _reference_helmet(renderer, expected, raw, head, 1.7, person)
        renderer._helmet(got, raw, head, 1.7, person)
        diff = np.abs(expected.astype(int) - got.astype(int))
        assert diff.max() <= 4, (width, diff.max())
        assert (diff > 3).mean() < 1e-4, width


def test_helmet_outside_the_picture_is_a_noop_not_a_crash():
    raw, frame, person, _ = _helmet_scene(100)
    before = frame.copy()
    SuitRenderer()._helmet(frame, raw, ((2000, 2000, 100, 130), 0.0), 0.0, person)
    assert np.array_equal(frame, before)


import pytest


@pytest.mark.perf
def test_helmet_time_stays_flat_for_a_large_face():
    import time
    raw, frame, person, head = _helmet_scene(180)
    renderer = SuitRenderer()
    renderer._helmet(frame, raw, head, 0.0, person)
    times = []
    for i in range(30):
        start = time.perf_counter()
        renderer._helmet(frame, raw, head, i * .03, person)
        times.append(time.perf_counter() - start)
    assert sorted(times)[len(times) // 2] < 0.015


# -- #102: size, waist and arm layer do not jump from frame to frame -----------------------
RAW = np.full((200, 160, 3), 80, np.uint8)


def _body(left, right):
    # widths stay between the shoulder distance (50 px) and its 1.65-fold upper limit
    mask = np.zeros((200, 160), np.uint8)
    mask[10:190, left:right] = 255
    return mask


def _torso_waist(r):
    quad = next(p for p in r.last_parts if p['name'] == 'torso')['endpoints']
    return float(np.linalg.norm(quad[3] - quad[2]))


def test_a_flickering_mask_outline_changes_size_and_waist_only_damped():
    narrow, wide = _body(54, 106), _body(45, 115)
    measured = []
    for mask in (narrow, wide):                       # what one frame alone would give
        r = SuitRenderer()
        r.render(RAW.copy(), RAW, mask, pose=sample_pose(), now=0)
        measured.append((r._body_size, _torso_waist(r)))
    assert measured[1][0] > measured[0][0] * 1.15     # a large change, not only a few %
    r = SuitRenderer()
    sizes, waists = [], []
    for i in range(40):
        r.render(RAW.copy(), RAW, (narrow, wide)[i % 2], pose=sample_pose(), now=i / 30)
        sizes.append(r._body_size)
        waists.append(_torso_waist(r))
    size_step = np.abs(np.diff(sizes[20:])).max()
    waist_step = np.abs(np.diff(waists[20:])).max()
    assert size_step < 0.15 * (measured[1][0] - measured[0][0])
    assert waist_step < 0.15 * (measured[1][1] - measured[0][1])


def test_a_real_change_of_size_is_followed_within_half_a_second():
    r = SuitRenderer()
    for i in range(10):
        r.render(RAW.copy(), RAW, _body(54, 106), pose=sample_pose(), now=i / 30)
    fresh = SuitRenderer()
    fresh.render(RAW.copy(), RAW, _body(45, 115), pose=sample_pose(), now=0)
    for i in range(10, 25):
        r.render(RAW.copy(), RAW, _body(45, 115), pose=sample_pose(), now=i / 30)
    assert abs(r._body_size / fresh._body_size - 1) < 0.05


def test_a_new_source_starts_with_the_measured_size():
    r = SuitRenderer()
    for i in range(10):
        r.render(RAW.copy(), RAW, _body(54, 106), pose=sample_pose(), now=i / 30, source=0)
    fresh = SuitRenderer()
    fresh.render(RAW.copy(), RAW, _body(45, 115), pose=sample_pose(), now=0)
    r.render(RAW.copy(), RAW, _body(45, 115), pose=sample_pose(), now=.4, source=1)
    assert r._body_size == fresh._body_size


def _forearm_behind(r):
    names = [p['name'] for p in r.last_parts]
    return names.index('forearm_l') < names.index('torso')


def test_the_arm_layer_does_not_flip_when_depth_wavers_around_the_threshold():
    r = SuitRenderer()
    behind = []
    for i in range(20):
        pose = sample_pose()
        width = r._body_size or 60.0
        # first clearly behind, then wavering just below the old single threshold
        z = .2 if i < 2 else (.11 if i % 2 else .13)
        pose.points[[13, 15], 2] = z * width
        r.render(RAW.copy(), RAW, _body(45, 115), pose=pose, now=i / 30)
        behind.append(_forearm_behind(r))
    assert all(behind), behind
    pose = sample_pose()
    pose.points[[13, 15], 2] = 0                      # clearly in front again
    r.render(RAW.copy(), RAW, _body(45, 115), pose=pose, now=1)
    assert not _forearm_behind(r)


# -- #117: the helmet is filtered over time instead of jumping with every face box ---------
HEAD_RAW = np.full((200, 160, 3), 80, np.uint8)
HEAD_MASK = np.full((200, 160), 255, np.uint8)


def _helmet_x(r, x, now, source=0):
    r.render(HEAD_RAW.copy(), HEAD_RAW, HEAD_MASK, face=(x, 30, 40, 50), now=now, source=source)
    box = r.head[0]
    return box[0] + box[2] / 2


def test_a_face_box_jumping_every_third_frame_moves_the_helmet_much_less():
    # YuNet every 3rd frame, eye-derived box in between: a few pixels apart (#59)
    r = SuitRenderer()
    raw = [58 + (4 if (i // 3) % 2 else -4) for i in range(60)]
    out = [_helmet_x(r, x, i / 17) for i, x in enumerate(raw)]
    assert np.abs(np.diff(out[17:])).mean() < 0.5 * np.abs(np.diff(raw[17:])).mean()


def test_a_fast_head_movement_is_caught_up_within_two_frames():
    r = SuitRenderer()
    t = 0.0
    for _ in range(10):
        _helmet_x(r, 20, t); t += 1 / 17
    x = 20
    for _ in range(3):
        x += 30; _helmet_x(r, x, t); t += 1 / 17
    _helmet_x(r, x, t); t += 1 / 17
    assert abs(_helmet_x(r, x, t) - (x + 20)) < 0.15 * 40


def test_a_new_source_puts_the_helmet_at_once_on_the_new_face():
    r = SuitRenderer()
    for i in range(10):
        _helmet_x(r, 10, i / 17, source=0)
    assert _helmet_x(r, 100, 1.0, source=1) == 120


# -- #121: fabric style -- the body is the mask, only torso and helmet follow the pose -------
def _fabric(monkeypatch):
    monkeypatch.setattr(config, "SUIT_STYLE", "fabric")


def test_fabric_style_draws_only_the_torso_and_paints_the_rest_of_the_body(monkeypatch):
    _fabric(monkeypatch)
    raw = np.full((200, 160, 3), (40, 60, 90), np.uint8)
    mask = np.zeros((200, 160), np.uint8); mask[20:200, 20:140] = 255
    r = SuitRenderer()
    out = r.render(raw.copy(), raw, mask, pose=sample_pose(), face=(64, 18, 32, 36), now=0)
    assert [p['name'] for p in r.last_parts] == ['torso']
    # an arm area outside the torso: suit fabric (light, cool), not the camera picture
    assert out[150, 30].min() > 120 and not np.array_equal(out[150, 30], raw[150, 30])
    assert np.array_equal(out[5, 5], raw[5, 5])              # outside the player: untouched


def test_fabric_torso_height_does_not_depend_on_seen_hips(monkeypatch):
    _fabric(monkeypatch)
    raw = np.full((200, 160, 3), 80, np.uint8); mask = np.full((200, 160), 255, np.uint8)
    heights = []
    for hips_seen in (True, False):
        pose = sample_pose()
        if not hips_seen:
            pose.confidence[[23, 24]] = 0
        r = SuitRenderer(); r.render(raw.copy(), raw, mask, pose=pose, now=0)
        quad = next(p for p in r.last_parts if p['name'] == 'torso')['endpoints']
        heights.append(float(np.linalg.norm((quad[2] + quad[3]) / 2 - (quad[0] + quad[1]) / 2)))
    assert heights[0] == pytest.approx(heights[1])


def test_fabric_output_ignores_lost_or_jumping_arm_joints(monkeypatch):
    _fabric(monkeypatch)
    raw = np.full((200, 160, 3), 80, np.uint8); mask = np.full((200, 160), 255, np.uint8)
    steady, broken = sample_pose(), sample_pose()
    broken.confidence[[13, 15]] = 0                          # left elbow and wrist lost
    broken.points[16, :2] = (10, 190)                        # right wrist jumps away
    a = SuitRenderer().render(raw.copy(), raw, mask, pose=steady, now=0)
    b = SuitRenderer().render(raw.copy(), raw, mask, pose=broken, now=0)
    assert np.array_equal(a, b)


# -- #131: suit switched off -- only the helmet, the real clothes stay visible ---------
def test_helmet_only_keeps_body_and_hands_and_draws_only_the_helmet():
    raw=np.full((240,320,3),(75,130,190),np.uint8)
    frame=raw.copy()
    mask=np.full(raw.shape[:2],255,np.uint8)
    face=(130,30,60,80)
    r=SuitRenderer()
    out=r.render(frame.copy(),raw,mask,pose=sample_pose(),face=face,now=0,helmet_only=True)
    assert r.last_parts==[]                              # no torso, sleeves or gloves
    assert np.array_equal(out[160:,:],frame[160:,:])     # body below the helmet untouched
    assert not np.array_equal(out[:160],frame[:160])     # the helmet is drawn
    full=SuitRenderer().render(frame.copy(),raw,mask,pose=sample_pose(),face=face,now=0)
    assert not np.array_equal(full[160:,:],frame[160:,:])  # with the suit the body changes


def test_helmet_only_restores_the_pen():
    raw=np.full((200,160,3),90,np.uint8)
    keep=np.zeros((200,160),np.uint8);keep[80:100,75:85]=255
    raw[keep>0]=(180,0,255)
    mask=np.full((200,160),255,np.uint8);mask[keep>0]=0
    out=SuitRenderer().render(np.zeros_like(raw),raw,mask,pose=sample_pose(),keep=keep,
                              face=(60,15,40,45),now=0,helmet_only=True)
    assert np.array_equal(out[keep>0],raw[keep>0])


# -- #163: hand or pen in front of the face: the helmet holds its last place ---------
def _hand_at(pose, xy):
    hand = pose.copy()
    hand.points[[15, 17, 19, 21], :2] = xy            # right wrist, pinky, index, thumb
    return hand


def _render(renderer, pose, face, now, keep=None):
    raw = np.full((200, 160, 3), 90, np.uint8)
    mask = np.full((200, 160), 255, np.uint8)
    renderer.render(raw.copy(), raw, mask, pose=pose, face=face, now=now, keep=keep)
    return renderer.head[0] if renderer.head is not None else None


def test_hand_in_front_of_the_face_keeps_the_helmet_in_place():
    renderer = SuitRenderer()
    before = _render(renderer, sample_pose(), (60, 15, 40, 45), 0)
    pose = _hand_at(sample_pose(), (80, 35))           # hand over the face
    for i in range(1, 6):                              # detections jump while hidden
        held = _render(renderer, pose, (60 + 12 * i, 30, 30, 50), i / 30)
        assert np.allclose(held, before)


def test_pen_in_front_of_the_face_keeps_the_helmet_in_place():
    renderer = SuitRenderer()
    before = _render(renderer, sample_pose(), (60, 15, 40, 45), 0)
    pen = np.zeros((200, 160), np.uint8)
    cv2.circle(pen, (80, 38), 6, 255, -1)              # pen tip over the face
    held = _render(renderer, sample_pose(), (90, 40, 30, 50), 1 / 30, keep=pen)
    assert np.allclose(held, before)


def test_helmet_follows_the_face_again_after_the_hold_time(monkeypatch):
    monkeypatch.setattr(config, "HEAD_OCCLUSION_HOLD", 0.3)
    renderer = SuitRenderer()
    before = _render(renderer, sample_pose(), (60, 15, 40, 45), 0)
    pose = _hand_at(sample_pose(), (80, 35))
    _render(renderer, pose, (90, 40, 30, 50), 0.1)
    later = _render(renderer, pose, (90, 40, 30, 50), 0.5)   # still hidden, but too long
    assert not np.allclose(later, before)


def test_hand_beside_the_head_does_not_hold_the_helmet():
    renderer = SuitRenderer()
    before = _render(renderer, sample_pose(), (60, 15, 40, 45), 0)
    pose = _hand_at(sample_pose(), (140, 30))         # raised hand, next to the head
    moved = _render(renderer, pose, (70, 20, 40, 45), 1 / 30)
    assert not np.allclose(moved, before)


def test_knight_helmet_also_holds_while_the_pen_covers_the_face():
    import outfits
    renderer = outfits.OutfitRenderer()
    raw = np.full((300, 400, 3), 90, np.uint8)
    renderer.draw_head(raw.copy(), raw, 'knight', (150, 80, 80, 100), None, now=0, source=0)
    before = renderer.tracker.head[0]
    pen = np.zeros((300, 400), np.uint8)
    cv2.circle(pen, (190, 130), 8, 255, -1)
    renderer.draw_head(raw.copy(), raw, 'knight', (200, 120, 60, 80), None, now=1 / 30,
                       source=0, keep=pen)
    assert np.allclose(renderer.tracker.head[0], before)
