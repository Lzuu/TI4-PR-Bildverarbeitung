"""Pose contracts: coordinates, confidence, source identity and short dropouts."""
import cv2
import numpy as np

import config
import pose_tracking
from pose_tracking import Pose, PoseTracker, find_player, crop_transform, decode_landmarks, detector_anchors, oriented_crop


def sample_pose(dx=0):
    points = np.zeros((33, 3), np.float32)
    points[:, :2] = (80 + dx, 70)
    for index, xy in {0:(80,30), 11:(55,65), 12:(105,65), 13:(40,95),
                      14:(120,95), 15:(35,125), 16:(125,125),
                      23:(65,125), 24:(95,125), 25:(65,155), 26:(95,155),
                      27:(65,185), 28:(95,185)}.items():
        points[index,:2] = (xy[0]+dx,xy[1])
    return Pose(points, np.ones(33,np.float32))


def test_crop_transform_preserves_aspect_and_inverse_at_image_edge():
    matrix = crop_transform((-20, 10, 120, 180), 256)
    points = np.array([[0,0],[99,79],[50,40]],np.float32)
    mapped = cv2.transform(points[None],matrix)[0]
    restored = cv2.transform(mapped[None],cv2.invertAffineTransform(matrix))[0]
    assert np.allclose(restored,points,atol=1e-4)
    assert matrix[0,0] == matrix[1,1]


def test_person_detector_anchor_layout_has_expected_order_and_count():
    anchors=detector_anchors()
    assert anchors.shape==(2254,2)
    assert np.allclose(anchors[0],(.5/28,.5/28))
    assert np.array_equal(anchors[0],anchors[1])
    assert np.allclose(anchors[1568],(.5/14,.5/14))


def test_oriented_crop_centres_hips_and_maps_rotated_up_vector_upwards():
    hips=np.float32([100,150]);up=np.float32([140,70])
    matrix=oriented_crop(hips,up)
    projected=cv2.transform(np.array([[hips,up]],np.float32),matrix)[0]
    assert np.allclose(projected[0],(128,128),atol=1e-4)
    assert abs(projected[1,0]-128)<1e-4
    assert projected[1,1]<128


def test_decoder_uses_visibility_and_presence_and_recovers_original_coordinates():
    raw=np.zeros((39,5),np.float32)
    raw[:,:3]=(128,128,0)
    raw[:,3:]=10
    raw[15,4]=-10
    pose=decode_landmarks(raw.reshape(1,-1),np.array([[2,0,-10],[0,2,-20]],np.float32))
    assert np.allclose(pose.points[0,:2],(69,74))
    assert pose.confidence[15]<.01
    assert pose.confidence[11]>.99


def test_sync_path_follows_a_fast_move_without_strong_lag():
    answers=iter([sample_pose(),sample_pose(1),sample_pose(35),sample_pose(35)])
    tracker=PoseTracker(lambda f,m,p:next(answers),interval=0)
    frame=np.zeros((200,160,3),np.uint8)
    mask=np.full((200,160),255,np.uint8)
    first=tracker.update(frame,mask,now=0,source=0)
    near=tracker.update(frame,mask,now=1/30,source=0)
    fast=tracker.update(frame,mask,now=2/30,source=0)
    after=tracker.update(frame,mask,now=3/30,source=0)
    assert first.points[0,0]==80
    assert 80<=near.points[0,0]<81                 # 1 px jitter is damped
    assert fast.points[0,0]>100                    # a 35 px jump in one frame mostly passes
    assert after.points[0,0]>112                   # ... and is caught up one frame later


def test_missing_body_immediately_hides_parts_and_resets_tracking():
    tracker=PoseTracker(lambda frame,mask,player:sample_pose(),interval=.1)
    frame=np.zeros((200,160,3),np.uint8)
    mask=np.full((200,160),255,np.uint8)
    assert tracker.update(frame,mask,now=0,source=0) is not None
    assert tracker.update(frame,np.zeros_like(mask),now=.03,source=0) is None
    assert tracker.current is None


def test_source_switch_forces_inference_even_with_same_canvas():
    calls=[]
    def infer(frame,mask,player):
        calls.append(1)
        return sample_pose()
    tracker=PoseTracker(infer,interval=1)
    frame=np.zeros((200,160,3),np.uint8)
    mask=np.full((200,160),255,np.uint8)
    tracker.update(frame,mask,now=0,source=(0,0))
    tracker.update(frame,mask,now=.03,source=(1,0))
    assert len(calls)==2


def test_failed_pose_expires_instead_of_leaving_floating_limbs():
    calls=[sample_pose(),None,None]
    tracker=PoseTracker(lambda f,m,p:calls.pop(0),interval=0,max_age=.15)
    frame=np.zeros((200,160,3),np.uint8)
    mask=np.full((200,160),255,np.uint8)
    assert tracker.update(frame,mask,now=0) is not None
    assert tracker.update(frame,mask,now=.05) is not None
    assert tracker.update(frame,mask,now=.2) is None


def test_bad_joint_is_not_fabricated_from_a_bbox():
    pose=sample_pose()
    pose.confidence[15]=0
    assert pose.segment(13,15) is None
    assert pose.segment(11,13) is not None


def test_tracker_reuses_the_player_found_once_per_frame(monkeypatch):
    mask=np.zeros((200,160),np.uint8);mask[20:190,30:130]=255
    player=find_player(mask)
    assert player.box==(30,20,100,170)
    seen=[]
    tracker=PoseTracker(lambda f,m,p:seen.append(p) or sample_pose(),interval=0)
    def no_second_search(mask):
        raise AssertionError('contour searched again')
    monkeypatch.setattr(pose_tracking,'find_player',no_second_search)
    assert tracker.update(np.zeros((200,160,3),np.uint8),mask,now=0,player=player) is not None
    assert len(seen)==1 and seen[0] is player


def test_tiny_blob_is_not_a_player():
    mask=np.zeros((200,160),np.uint8);mask[10:14,10:14]=255
    assert find_player(mask) is None
    assert find_player(np.zeros_like(mask)) is None


# -- #88: the suit must not flicker when the game runs at a low frame rate -----------------
from inference_worker import Result

_RNG = np.random.default_rng(88)
TEXTURE = _RNG.integers(0, 255, (200, 160, 3), dtype=np.uint8)   # LK needs texture to track
FULL_MASK = np.full((200, 160), 255, np.uint8)


class _PollingInfer:
    """Async-style source: the result of frame N is polled at frame N+1."""

    def __init__(self):
        self.result = None

    def reset(self):
        pass

    def poll(self, *args):
        return self.result


def _slow_async_run(interval, frames=14):
    infer = _PollingInfer()
    tracker = PoseTracker(infer, max_age=.2)
    poses = []
    for i in range(frames):
        now = 10.0 + interval * i
        infer.result = (Result(sample_pose(), TEXTURE, now - interval, .04, i)
                        if i else None)                      # computed on the previous frame
        poses.append(tracker.update(TEXTURE, FULL_MASK, now=now, source=0))
    return poses


def test_steadily_slow_frames_keep_the_pose_through_the_async_path():
    # 3 frames per second: a result is always one frame (0.3 s) old when it arrives. With
    # the fixed 0.2 s budget the suit never got a pose and fell back to the helmet only.
    poses = _slow_async_run(0.3)
    assert all(pose is not None for pose in poses[5:]), [p is not None for p in poses]
    assert poses[-1].confidence[11] >= .5


def test_the_pose_is_not_kept_longer_than_the_capped_budget():
    # five seconds per frame: results are far too old, a pose must not be shown from them
    assert all(pose is None for pose in _slow_async_run(5.0, frames=12))


def test_a_failed_inference_does_not_drop_the_pose_at_a_low_frame_rate():
    answers = iter([sample_pose() if i % 2 == 0 else None for i in range(20)])
    tracker = PoseTracker(lambda f, m, p: next(answers), interval=0, max_age=.2)
    poses = [tracker.update(TEXTURE, FULL_MASK, now=10.0 + .3 * i, source=0) for i in range(14)]
    assert all(pose is not None for pose in poses[5:]), [p is not None for p in poses]


def test_a_failed_inference_still_expires_the_pose_at_a_normal_frame_rate():
    answers = iter([sample_pose()] * 16 + [None] * 20)
    tracker = PoseTracker(lambda f, m, p: next(answers), interval=0, max_age=.2)
    seen = []
    for i in range(30):
        now = 10.0 + i / 30
        seen.append(tracker.update(TEXTURE, FULL_MASK, now=now, source=0) is not None)
    assert all(seen[:16])                                    # verified results
    assert seen[16 + 3]                                      # 0.1 s after the last one: kept
    assert not seen[16 + 8]                                  # 0.27 s after: gone (budget 0.2 s)


def test_a_new_player_is_not_shown_with_the_old_pose_after_a_source_change():
    answers = iter([sample_pose()] * 30)
    tracker = PoseTracker(lambda f, m, p: next(answers), interval=0, max_age=.2)
    for i in range(10):
        tracker.update(TEXTURE, FULL_MASK, now=10.0 + .3 * i, source=0)
    tracker.update(TEXTURE, np.zeros_like(FULL_MASK), now=13.0, source=0)   # body lost
    assert tracker.current is None


# -- #100: the joints are filtered over time, also on the asynchronous default path --------
def _noisy(rng, dx=0):
    pose = sample_pose(dx)
    pose.points[:, :2] += rng.normal(0, 3, (33, 2))
    return pose


def test_async_results_are_filtered_instead_of_taken_raw():
    rng = np.random.default_rng(100)
    infer = _PollingInfer()
    tracker = PoseTracker(infer, max_age=.2)
    raw, out = [], []
    for i in range(60):
        now = 10.0 + i / 30
        pose = _noisy(rng)
        raw.append(pose.points[11, :2].copy())
        infer.result = Result(pose, TEXTURE, now - .01, .01, i)
        out.append(tracker.update(TEXTURE, FULL_MASK, now=now, source=0).points[11, :2])
    raw, out = np.array(raw[20:]), np.array(out[20:])
    assert out.std(axis=0).max() < raw.std(axis=0).min() * 0.5


def test_a_new_source_starts_without_gliding_from_the_old_position():
    infer = _PollingInfer()
    tracker = PoseTracker(infer, max_age=.2)
    for i in range(10):
        now = 10.0 + i / 30
        infer.result = Result(sample_pose(), TEXTURE, now - .01, .01, i)
        tracker.update(TEXTURE, FULL_MASK, now=now, source=0)
    infer.result = Result(sample_pose(30), TEXTURE, 10.4 - .01, .01, 11)
    pose = tracker.update(TEXTURE, FULL_MASK, now=10.4, source=1)
    assert pose.points[0, 0] == 110


def test_a_joint_that_reappears_is_not_pulled_from_its_old_place():
    poses = [sample_pose() for _ in range(12)]
    for pose in poses[3:11]:
        pose.confidence[15] = 0                       # wrist lost long enough to be hidden
    poses[11].points[15, :2] = (10, 190)              # ... and found far away
    answers = iter(poses)
    tracker = PoseTracker(lambda f, m, p: next(answers), interval=0)
    frame = np.zeros((200, 160, 3), np.uint8)
    mask = np.full((200, 160), 255, np.uint8)
    shown = []
    for i in range(12):
        pose = tracker.update(frame, mask, now=i / 30, source=0)
        shown.append(pose.valid(15))
    assert not shown[10]
    assert np.allclose(pose.points[15, :2], (10, 190))


# -- #101: joints do not blink: smoothed visibility with hysteresis, short hold after LK loss --
def test_pose_valid_uses_the_shown_mask_when_the_tracker_set_one():
    pose = sample_pose()
    pose.confidence[15] = .4
    assert not pose.valid(15)
    pose.shown = np.ones(33, bool)
    assert pose.valid(15) and pose.copy().valid(15)
    pose.shown[11] = False
    assert not pose.valid(11)


def _sync_run(poses, rate=30):
    answers = iter(poses)
    tracker = PoseTracker(lambda f, m, p: next(answers), interval=0)
    return [tracker.update(TEXTURE, FULL_MASK, now=10.0 + i / rate, source=0)
            for i in range(len(poses))]


def test_a_joint_whose_confidence_wavers_around_the_threshold_does_not_blink():
    poses = [sample_pose() for _ in range(30)]
    for i, pose in enumerate(poses):
        pose.confidence[15] = .55 if i % 2 == 0 else .42
    shown = [pose.valid(15) for pose in _sync_run(poses)]
    assert all(shown), shown


def test_a_joint_that_stays_uncertain_is_never_drawn():
    poses = [sample_pose() for _ in range(30)]
    for pose in poses:
        pose.confidence[15] = .25
    assert not any(pose.valid(15) for pose in _sync_run(poses))


def test_a_joint_lost_by_the_optical_flow_is_held_briefly_then_hidden():
    rng = np.random.default_rng(7)
    infer = _PollingInfer()
    tracker = PoseTracker(infer, max_age=.3)
    infer.result = Result(sample_pose(), TEXTURE, 9.99, .01, 0)
    assert tracker.update(TEXTURE, FULL_MASK, now=10.0, source=0).valid(15)
    infer.result = None
    seen = []
    for i, now in enumerate((10.033, 10.067, 10.1, 10.2, 10.25, 10.28)):
        # from the second frame on every image is new noise: LK loses all joints at 10.067
        frame = TEXTURE if i == 0 else rng.integers(0, 255, TEXTURE.shape, dtype=np.uint8)
        pose = tracker.update(frame, FULL_MASK, now=now, source=0)
        seen.append(pose.valid(15))
        if i == 3:
            held = pose.points[15, :2].copy()
    assert seen[:4] == [True] * 4                          # held within POSE_JOINT_HOLD
    assert not seen[4] and not seen[5]                     # ... and hidden afterwards
    assert np.allclose(held, sample_pose().points[15, :2], atol=1)   # at its last place


# -- #116: the age budget must cover the time between two pose results ---------------------
def test_the_pose_survives_the_gap_between_two_async_results():
    # Live at 17 frames/s a result arrived only every 4th frame (POSE_INTERVAL + latency +
    # frame grid): with the 0.2 s budget the pose was dropped right before the next one.
    infer = _PollingInfer()
    tracker = PoseTracker(infer, max_age=.2)
    rate, poses = 17, []
    for i in range(40):
        now = 10.0 + i / rate
        infer.result = (Result(sample_pose(), TEXTURE, now - .03, .03, i) if i % 4 == 0
                        else None)
        poses.append(tracker.update(TEXTURE, FULL_MASK, now=now, source=0))
    # after FramePace's warm-up (4 intervals, once per game start) the rate is known
    assert all(pose is not None for pose in poses[5:]), [p is not None for p in poses]


def test_one_inference_without_a_pose_does_not_drop_it():
    # Live, a single inference sometimes finds no pose (low confidence); the next one
    # comes a whole interval later. That alone must not make the suit blink (#116).
    infer = _PollingInfer()
    tracker = PoseTracker(infer, max_age=config.POSE_MAX_AGE)
    rate, poses = 17, []
    for i in range(60):
        now = 10.0 + i / rate
        # a result every 3rd frame, every second of them empty: pose age up to ~0.32 s,
        # as measured live (max pose_age_ms 300-320)
        fresh = i % 3 == 0 and (i // 3) % 2 == 0
        infer.result = Result(sample_pose(), TEXTURE, now - .03, .03, i) if fresh else None
        poses.append(tracker.update(TEXTURE, FULL_MASK, now=now, source=0))
    assert all(pose is not None for pose in poses[5:]), [p is not None for p in poses]
