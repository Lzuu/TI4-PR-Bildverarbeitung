"""Local 33-joint BlazePose ONNX inference and bounded temporal tracking.

Uses the existing person mask to select the player and a cached BlazePose
initializer for hip/rotation/scale. No torch, MediaPipe Python package
or network request in the frame loop.
Model layout: OpenCV Zoo pose_estimation_mediapipe (Apache-2.0).
"""

from dataclasses import dataclass
import logging
import math
from pathlib import Path
import time

import cv2
import numpy as np

import config
from frame_pace import FramePace
import model_download
from smoothing import OneEuroFilter

logger = logging.getLogger(__name__)
MODEL_NAME = "pose_estimation_mediapipe_2023mar.onnx"
MODEL_SHA256 = "9d89c599319a18fb7d2e28451a883476164543182bafca5f09eb2cf767ed2f3f"
MODEL_URL = (
    "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/"
    "models/pose_estimation_mediapipe/" + MODEL_NAME
)
MODEL_DIR = Path(__file__).resolve().parent / "models"
DETECTOR_NAME = "person_detection_mediapipe_2023mar.onnx"
DETECTOR_SHA256 = "47fd5599d6fa17608f03e0eb0ae230baa6e597d7e8a2c8199fe00abea55a701f"
DETECTOR_URL = (
    "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/"
    "models/person_detection_mediapipe/" + DETECTOR_NAME
)


def ensure_model(model_dir=MODEL_DIR, download=True, kind="landmarks"):
    """Bounded, verified, atomic first-use installation, never from update()."""
    name, expected, url = (
        (DETECTOR_NAME, DETECTOR_SHA256, DETECTOR_URL)
        if kind == "detector"
        else (MODEL_NAME, MODEL_SHA256, MODEL_URL)
    )
    return model_download.ensure_file(
        str(Path(model_dir) / name),
        url,
        expected,
        download=download,
        max_bytes=16 * 1024 * 1024,
        missing_hint="; run python tools/prepare_suit.py",
    )


@dataclass
class Pose:
    """33 image-space xyz points; confidence combines visibility and presence.

    ``shown``: set by ``PoseTracker`` -- which joints count as visible after the
    hysteresis (#101). Without it a joint is valid from a confidence of 0.5.
    """

    points: np.ndarray
    confidence: np.ndarray
    shown: np.ndarray = None
    stale: np.ndarray = None     # joints optical flow lost: shown at their old place (#133)

    def valid(self, index, threshold=None):
        if threshold is None and self.shown is not None:
            ok = bool(self.shown[index])
        else:
            ok = self.confidence[index] >= (0.5 if threshold is None else threshold)
        return ok and bool(np.isfinite(self.points[index]).all())

    def segment(self, start, end):
        if not self.valid(start) or not self.valid(end):
            return None
        return self.points[[start, end], :2].copy()

    def copy(self):
        shown = None if self.shown is None else self.shown.copy()
        stale = None if self.stale is None else self.stale.copy()
        return Pose(self.points.copy(), self.confidence.copy(), shown, stale)


def crop_transform(bbox, size=256, margin=1.15):
    """Image -> padded square ROI, preserving aspect even beyond frame edges."""
    x, y, w, h = bbox
    side = max(4.0, max(w, h) * margin)
    scale = size / side
    cx, cy = x + w / 2, y + h / 2
    return np.array(
        [[scale, 0, size / 2 - scale * cx], [0, scale, size / 2 - scale * cy]], np.float32
    )


def detector_anchors():
    # SSD feature grids of the OpenCV-Zoo BlazePose person detector, no large table.
    return np.asarray(
        [
            ((x + 0.5) / size, (y + 0.5) / size)
            for size, repeats in [(28, 2), (14, 2), (7, 6)]
            for y in range(size)
            for x in range(size)
            for _ in range(repeats)
        ],
        np.float32,
    )


def oriented_crop(hips, full_body_point):
    center = np.asarray(hips, np.float32)
    delta = np.asarray(full_body_point, np.float32) - center
    radius = max(4.0, float(np.linalg.norm(delta)))
    angle = np.degrees(np.pi / 2 - np.arctan2(-delta[1], delta[0]))
    matrix = cv2.getRotationMatrix2D(tuple(map(float, center)), float(angle), 256 / (radius * 2))
    matrix[:, 2] += (128 - center[0], 128 - center[1])
    return matrix.astype(np.float32)


class PersonDetector:
    """224px BlazePose initializer, including hip/scale/rotation keypoints."""

    def __init__(self, net):
        self.net = net
        self.anchors = detector_anchors()

    def __call__(self, frame, mask, player=None):
        h, w = frame.shape[:2]
        scale = 224 / max(h, w)
        nw, nh = int(w * scale), int(h * scale)
        px, py = (224 - nw) // 2, (224 - nh) // 2
        canvas = np.zeros((224, 224, 3), np.float32)
        resized = cv2.cvtColor(cv2.resize(frame, (nw, nh)), cv2.COLOR_BGR2RGB)
        canvas[py : py + nh, px : px + nw] = resized.astype(np.float32) / 127.5 - 1
        self.net.setInput(canvas.transpose(2, 0, 1)[None])
        outputs = self.net.forward(self.net.getUnconnectedOutLayersNames())
        boxes = next(x for x in outputs if x.shape[-1] == 12).reshape(-1, 12)
        logits = next(x for x in outputs if x.shape[-1] == 1).ravel()
        scores = 1 / (1 + np.exp(-np.clip(logits, -60, 60)))
        candidates = np.flatnonzero(scores >= 0.5)
        if not len(candidates):
            return None
        # Select a detection whose estimated body circle overlaps our active mask.
        player = find_player(mask) if player is None else player
        if player is None:
            return None
        bbox = player.box
        center = np.asarray(bbox[:2]) + np.asarray(bbox[2:]) / 2
        best = None
        quality = -np.inf
        for index in candidates:
            keypoints = (boxes[index, 4:].reshape(4, 2) / 224 + self.anchors[index]) * max(
                h, w
            ) - np.array((px / scale, py / scale))
            hip, up = keypoints[:2]
            radius = np.linalg.norm(up - hip)
            if radius < 10:
                continue
            value = float(scores[index]) - float(np.linalg.norm(hip - center) / radius) * 0.15
            if value > quality:
                best, quality = (hip, up), value
        return best


def decode_landmarks(raw, matrix):
    landmarks = np.asarray(raw, np.float32).reshape(-1, 5)[:33]
    points = landmarks[:, :3].copy()
    points[:, :2] = cv2.transform(points[None, :, :2], cv2.invertAffineTransform(matrix))[0]
    points[:, 2] /= max(float(np.linalg.norm(matrix[0, :2])), 1e-6)
    scores = 1 / (1 + np.exp(-np.clip(landmarks[:, 3:], -60, 60)))
    return Pose(points, np.minimum(scores[:, 0], scores[:, 1]))


@dataclass(frozen=True)
class Player:
    """Outer contour and bounding box of the largest blob in the person mask."""

    contour: np.ndarray
    box: tuple


def find_player(mask):
    """Search the player's contour once per frame; pose and suit reuse it."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    if cv2.contourArea(contour) < 0.01 * mask.size:
        return None
    return Player(contour, cv2.boundingRect(contour))


class PoseEstimator:
    def __init__(self, net, detector=None):
        self.net = net
        self.detector = detector
        self.failed = False
        self.reset()

    def reset(self):
        self._roi = None
        self._calls = 0
        self._last_box = None

    def __call__(self, frame, mask, player=None):
        player = find_player(mask) if player is None else player
        if player is None or self.failed:
            self.reset()
            return None
        bbox = player.box
        try:
            if self.detector is not None:
                # The crop from the previous result's hip/scale aids is a feedback loop:
                # on upper-body pictures it crept upwards until the pose was lost (#123).
                # The detector re-anchors it every POSE_DETECT_EVERY inferences.
                every = config.POSE_DETECT_EVERY
                if self._roi is None or (every and self._calls % every == 0):
                    detected = self.detector(frame, mask, player)
                    if detected is not None:
                        self._roi = detected
                if self._roi is None:
                    return None
                if self._last_box is not None:
                    delta = (
                        np.asarray(bbox[:2])
                        + np.asarray(bbox[2:]) / 2
                        - np.asarray(self._last_box[:2])
                        - np.asarray(self._last_box[2:]) / 2
                    )
                    self._roi = tuple(point + delta for point in self._roi)
                matrix = oriented_crop(*self._roi)
            else:
                matrix = crop_transform(bbox)
            self._last_box = bbox
            self._calls += 1
            image = cv2.warpAffine(
                frame, matrix, (256, 256), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT
            )
            blob = cv2.cvtColor(image, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
            self.net.setInput(blob[None])  # this model uses NHWC, not blobFromImage/NCHW
            outputs = self.net.forward(self.net.getUnconnectedOutLayersNames())
            landmarks = next(x for x in outputs if x.size == 195)
            confidence = float(next(x for x in outputs if x.size == 1).ravel()[0])
            if confidence < config.POSE_CONFIDENCE:
                self._roi = None
                return None
            pose = decode_landmarks(landmarks, matrix)
            h, w = frame.shape[:2]
            outside = (
                (pose.points[:, 0] < 0)
                | (pose.points[:, 0] >= w)
                | (pose.points[:, 1] < 0)
                | (pose.points[:, 1] >= h)
            )
            pose.confidence[outside] = 0
            # Zoo's auxiliary hip/scale landmarks update the oriented crop.
            auxiliary = np.asarray(landmarks, np.float32).reshape(-1, 5)
            if self.detector is not None:
                points = cv2.transform(
                    auxiliary[None, 33:35, :2], cv2.invertAffineTransform(matrix)
                )[0]
                self._roi = (
                    tuple(points)
                    if np.isfinite(points).all() and np.linalg.norm(points[1] - points[0]) > 4
                    else None
                )
            return pose
        except (cv2.error, ValueError, StopIteration):
            self.failed = True
            logger.warning("Pose inference disabled; using limited suit fallback", exc_info=True)
            return None


class PoseTracker:
    """Optical flow between inferences, One Euro filter on the output, bounded by real time.

    Only a verified network result refreshes age. A joint the optical flow loses
    stays at its last place for at most ``POSE_JOINT_HOLD`` seconds; visibility is
    low-pass filtered and switched with hysteresis (#101). Source/body loss resets
    immediately. No bbox-made limbs.
    ``current`` stays unfiltered (the optical flow continues from the measured
    points); only the returned pose is filtered, on both paths (#100).
    """

    def __init__(self, infer, interval=None, max_age=None):
        self.infer = infer
        self.interval = config.POSE_INTERVAL if interval is None else interval
        self.max_age = config.POSE_MAX_AGE if max_age is None else max_age
        self.pace = FramePace()          # survives resets: it describes the game, not the player
        self.filter = OneEuroFilter()
        self.reset()

    def reset(self):
        self.current = None
        self._last_verified = None
        self._last_inference = None
        self._gray = None
        self._source = None
        self._box = None
        self._clear_output()
        if hasattr(self.infer, "reset"):
            self.infer.reset()

    def _clear_output(self):
        self._shown = None               # joints shown in the last returned pose
        self._visibility = None          # low-pass filtered confidence (#101)
        self._lost = None                # per joint: time LK lost it, NaN while tracked
        self._out_time = None
        self.filter.reset()

    def _measured(self, pose):
        """A verified network result replaces the tracked pose."""
        self.current = pose.copy()
        self._lost = np.full(len(pose.confidence), np.nan)

    def _visible(self, now):
        """Smoothed visibility and the joints shown, with hysteresis (#101).

        A joint appears from ``POSE_SHOW_ABOVE`` and disappears only below
        ``POSE_HIDE_BELOW``; one that LK lost longer than ``POSE_JOINT_HOLD`` ago
        disappears at once.
        """
        confidence = self.current.confidence
        expired = np.isfinite(self._lost) & (now - self._lost > config.POSE_JOINT_HOLD)
        confidence[expired] = 0               # LK no longer follows it either
        if self._visibility is None or self._out_time is None:
            visibility = confidence.astype(np.float64)
        else:
            dt = max(0.0, now - self._out_time)
            alpha = 1 - math.exp(-dt / config.POSE_VISIBILITY_TAU)
            visibility = self._visibility + alpha * (confidence - self._visibility)
        visibility[expired] = 0
        if self._shown is None:
            shown = visibility >= config.POSE_SHOW_ABOVE
        else:
            shown = np.where(self._shown, visibility >= config.POSE_HIDE_BELOW,
                             visibility >= config.POSE_SHOW_ABOVE)
        shown &= np.isfinite(self.current.points).all(axis=1)
        return visibility, shown

    def _filtered(self, now, box):
        """``current`` with smoothed visibility and joints filtered over time (#100).

        A joint that was not shown in the last returned pose starts afresh, so it
        never glides in from where it was lost.
        """
        visibility, valid = self._visible(now)
        pose = self.current.copy()
        if valid.sum() >= 2:
            xy = pose.points[valid, :2]
            scale = float((xy.max(axis=0) - xy.min(axis=0)).mean())
        else:
            scale = (box[2] + box[3]) / 2
        restart = None if self._shown is None else ~self._shown
        pose.points = self.filter(pose.points, now, scale, restart).astype(np.float32)
        pose.confidence = visibility.astype(np.float32)
        pose.shown = valid
        pose.stale = None if self._lost is None else np.isfinite(self._lost)
        self._shown, self._visibility, self._out_time = valid, visibility, now
        return pose

    def _flow(self, gray, now):
        if self.current is None or self._gray is None:
            return
        ids = np.flatnonzero(self.current.confidence >= 0.5)
        if not len(ids):
            return
        points = self.current.points[ids, :2].astype(np.float32).reshape(-1, 1, 2)
        moved, ok, error = cv2.calcOpticalFlowPyrLK(
            self._gray,
            gray,
            points,
            None,
            winSize=(21, 21),
            maxLevel=3,
            criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, 0.03),
        )
        good = (
            np.zeros(len(ids), bool) if moved is None
            else ok.ravel().astype(bool) & (error.ravel() < 35)
        )
        if moved is not None:
            self.current.points[ids[good], :2] = moved.reshape(-1, 2)[good]
        # A lost joint keeps its last place; _visible hides it after POSE_JOINT_HOLD.
        lost = ids[~good]
        self._lost[lost] = np.where(np.isnan(self._lost[lost]), now, self._lost[lost])

    def update(self, frame, mask, now=None, source=None, captured_at=None, player=None):
        now = time.monotonic() if now is None else now
        # At a low frame rate a result is always older than max_age when it arrives; the
        # budget grows with the typical frame interval instead of dropping every pose (#88)
        self.pace.tick(now)
        # A new result comes only every interval plus a few frames (latency, frame grid);
        # a budget below that dropped the whole pose right before the next result (#116).
        cadence = min(self.interval + config.AGE_BUDGET_FRAMES * (self.pace.interval or 0.0),
                      config.AGE_BUDGET_CAP)
        budget = self.pace.budget(max(self.max_age, cadence), config.AGE_BUDGET_FRAMES,
                                  config.AGE_BUDGET_CAP)
        player = find_player(mask) if player is None else player
        if player is None:
            self.reset()
            return None
        box = player.box
        changed = source != self._source or (
            self._gray is not None and self._gray.shape != mask.shape
        )
        if self._box is not None:
            old_center = np.array(self._box[:2]) + np.array(self._box[2:]) / 2
            center = np.array(box[:2]) + np.array(box[2:]) / 2
            changed |= np.linalg.norm(center - old_center) > max(box[2:]) * 0.65
        if changed:
            self.reset()
        self._source, self._box = source, box
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if hasattr(self.infer, "poll"):
            result = self.infer.poll(frame, mask, now, source, captured_at)
            if (
                result is not None
                and result.value is not None
                and now - result.captured_at <= budget
            ):
                self._measured(result.value)
                self._last_verified = result.captured_at
                self._gray = cv2.cvtColor(result.frame, cv2.COLOR_BGR2GRAY)
            self._flow(gray, now)
        elif self._last_inference is not None and now - self._last_inference < self.interval:
            self._flow(gray, now)
        else:
            self._last_inference = now
            measured = self.infer(frame, mask, player) if self.infer is not None else None
            if measured is not None:
                self._measured(measured)
                self._last_verified = now
        self._gray = gray
        if self._last_verified is None or now - self._last_verified > budget:
            self.current = None
        if self.current is None:
            self._clear_output()
            return None
        return self._filtered(now, box)


def create_tracker(download=True):
    if not config.POSE_ENABLED:
        return PoseTracker(None)
    try:
        detector = PersonDetector(
            cv2.dnn.readNetFromONNX(ensure_model(download=download, kind="detector"))
        )
        estimator = PoseEstimator(
            cv2.dnn.readNetFromONNX(ensure_model(download=download)), detector
        )
        logger.info(
            "Pose model ready: BlazePose 33 joints, 256px, interval %.3fs", config.POSE_INTERVAL
        )
        return PoseTracker(estimator)
    except (OSError, RuntimeError, cv2.error):
        logger.warning("Pose unavailable; segmented cloth + face helmet only", exc_info=True)
        return PoseTracker(None)
