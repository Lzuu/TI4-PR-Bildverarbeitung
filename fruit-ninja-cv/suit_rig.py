"""Articulated EVA sprites, clear camera-face helmet and ROI alpha compositing.

All perception uses the caller's pristine BGR image. The suit is a layered
2.5D rig, not a stretch of one astronaut picture. No face is stored in assets.
"""

from dataclasses import dataclass
from functools import lru_cache
import json
import logging
import math
from pathlib import Path
import time

import cv2
import numpy as np

import config
from pose_tracking import find_player
from smoothing import OneEuroFilter
from perf import StageAccumulator

logger = logging.getLogger(__name__)
ASSET_DIR = Path(__file__).resolve().parent / "suit_assets"
GLASS_UNIT = 2550.0  # uint8 glass value per unit of tint strength (255 = 0.1)
GLASS_TINT = (220, 225, 230)
HELMET_INTERIOR = (31, 34, 38)


@dataclass
class Sprite:
    image: np.ndarray
    premultiplied: np.ndarray  # uint8 BGRA, colour already multiplied by alpha
    bounds: tuple
    opening: np.ndarray = None
    glass_edge: np.ndarray = None  # helmet only: rim reflection in sprite pixels
    glass_x: np.ndarray = None  # helmet only: normalised x of each sprite column
    opening8: np.ndarray = None  # helmet only: the aperture as uint8 0/255
    opening_bounds: tuple = None  # helmet only: rectangle of the aperture

    @classmethod
    def prepare(cls, image):
        # uint8 lets alpha_over run in cv2.multiply/cv2.add instead of float NumPy;
        # rounding once here costs at most one grey level.
        alpha = image[:, :, 3]
        color = cv2.multiply(image[:, :, :3], cv2.merge([alpha] * 3), scale=1 / 255)
        return cls(image, cv2.merge([*cv2.split(color), alpha]), cv2.boundingRect(alpha))


def _premultiplied_float(image):
    alpha = image[:, :, 3:4].astype(np.float32) / 255.0
    return np.concatenate((image[:, :, :3].astype(np.float32) * alpha, alpha), axis=2)


def _fit_sleeve_artwork(image, anchors, proximal, distal):
    """Match actual fabric cross-sections, rather than transparent canvas widths.

    The upper-arm artwork has a very narrow cuff. A single affine scale cannot
    join it to the much wider forearm ring. Refit rows once at asset load, keeping
    the original texture, alpha edges and a mild taper along the sleeve.
    """
    h, w = image.shape[:2]
    bounds = cv2.boundingRect((image[:, :, 3] > 32).astype(np.uint8))
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    source_x = xx.copy()
    for y in range(h):
        columns = np.flatnonzero(image[y, :, 3] > 32)
        if len(columns) < 2:
            continue
        t = float(np.clip((y / h - anchors[0][1]) / (anchors[1][1] - anchors[0][1]), 0, 1))
        target = bounds[2] * (proximal * (1 - t) + distal * t + 0.035 * np.sin(np.pi * t))
        # Keep the authored rounded shoulder and cuff ends outside the bone
        # anchors; expanding those tiny end rows would create square shoulders.
        anchor_y = round(np.clip(y, anchors[0][1] * h, anchors[1][1] * h))
        reference = np.flatnonzero(image[anchor_y, :, 3] > 32)
        if len(reference) > 1 and (y < anchors[0][1] * h or y > anchors[1][1] * h):
            target *= min(1.0, len(columns) / len(reference))
        scale = min(3.5, target / (columns[-1] - columns[0] + 1))
        source_x[y] = (xx[y] - w * 0.5) / scale + (columns[0] + columns[-1]) * 0.5
    # Premultiplied resampling keeps the refitted alpha border free of dark edges.
    premult = _premultiplied_float(image)
    fitted = cv2.remap(premult, source_x, yy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    alpha = fitted[:, :, 3:4]
    color = np.divide(
        fitted[:, :, :3], alpha, out=np.zeros_like(fitted[:, :, :3]), where=alpha > 1e-6
    )
    return np.clip(np.concatenate((color, alpha * 255), axis=2), 0, 255).astype(np.uint8)


@lru_cache(maxsize=1)
def load_assets():
    """One bounded decoded set (8 × at most 384²), no growing scale cache."""
    meta = json.loads((ASSET_DIR / "anchors.json").read_text(encoding="utf-8"))["parts"]
    assets = {}
    for name in meta:
        image = cv2.imread(str(ASSET_DIR / (name + ".png")), cv2.IMREAD_UNCHANGED)
        if image is None or image.ndim != 3 or image.shape[2] != 4:
            raise RuntimeError("EVA sprite missing or without alpha: " + name)
        factor = min(1.0, 384 / max(image.shape[:2]))
        if factor < 1:
            image = cv2.resize(image, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)
        if name in ("upper_arm", "forearm"):
            profile = (0.94, 0.90) if name == "upper_arm" else (0.94, 0.86)
            image = _fit_sleeve_artwork(image, meta[name]["anchors"], *profile)
        assets[name] = Sprite.prepare(image)
        if "width" in meta[name]:
            # Generated artwork need not obey the requested margin exactly.
            # Fit actual opaque garment width, not transparent canvas padding.
            fit_bounds = (
                cv2.boundingRect((image[:, :, 3] > 32).astype(np.uint8))
                if name in ("upper_arm", "forearm")
                else assets[name].bounds
            )
            meta[name]["width"] = fit_bounds[2] / image.shape[1]
        if name == "helmet":
            transparent = (image[:, :, 3] < 20).astype(np.uint8)
            _, labels = cv2.connectedComponents(transparent)
            component = labels[image.shape[0] // 2, image.shape[1] // 2]
            if component == 0 or component == labels[0, 0]:
                raise RuntimeError("Helmet needs a genuinely transparent enclosed aperture")
            hole = (labels == component).astype(np.uint8)
            hole_dilated = cv2.dilate(hole, np.ones((3, 3), np.uint8))
            assets[name].opening = hole_dilated.astype(np.float32)
            x, y, bw, bh = cv2.boundingRect(hole)
            meta[name]["opening_center"] = [
                (x + bw / 2) / image.shape[1],
                (y + bh / 2) / image.shape[0],
            ]
            meta[name]["opening_axes"] = [bw / 2 / image.shape[1], bh / 2 / image.shape[0]]
            # Glass field in sprite coordinates: the helmet matrix maps the opening
            # ellipse onto the face, so warping this field equals evaluating it per
            # frame in camera pixels (no mgrid/exp per frame).
            h, w = image.shape[:2]
            center = np.asarray(meta[name]["opening_center"]) * (w, h)
            axes = np.asarray(meta[name]["opening_axes"]) * (w, h)
            nx = ((np.arange(w) - center[0]) / axes[0]).astype(np.float32)
            ny = ((np.arange(h) - center[1]) / axes[1]).astype(np.float32)
            edge = np.clip((nx[None, :] ** 2 + ny[:, None] ** 2 - 0.45) / 0.55, 0, 1)
            # Everything the helmet blends per frame is uint8 (cv2 SIMD, no float
            # temporaries): the opening as 0..255, the glass strength in 0.1 steps
            # (255 = strength 0.1; the largest strength is about 0.09).
            assets[name].glass_edge = np.rint(0.018 * edge * GLASS_UNIT).astype(np.uint8)
            assets[name].glass_x = nx
            assets[name].opening8 = (hole_dilated * 255).astype(np.uint8)
            assets[name].opening_bounds = cv2.boundingRect(hole_dilated)
    return assets, meta


def segment_transform(anchors, start, end, width, source_width):
    """Anisotropic affine map: garment axis follows bone, width is perpendicular."""
    a, b = np.asarray(anchors, np.float32)
    start, end = np.asarray(start, np.float32), np.asarray(end, np.float32)
    delta = end - start
    length = float(np.linalg.norm(delta))
    original_length = float(np.linalg.norm(b - a))
    if length < 1 or original_length < 1 or source_width < 1:
        return None
    direction = delta / length
    normal = np.array((direction[1], -direction[0]), np.float32)
    # The authoring convention has a vertical proximal-to-distal centre line.
    original_direction = (b - a) / original_length
    original_normal = np.array((original_direction[1], -original_direction[0]))
    linear = np.outer(direction, original_direction) * (length / original_length) + np.outer(
        normal, original_normal
    ) * (width / source_width)
    return np.column_stack((linear, start - linear @ a)).astype(np.float32)


def _warp_roi(data, matrix, shape, bounds=None):
    """Warp only the clipped destination rectangle, for affine or perspective."""
    if matrix is None or not np.isfinite(matrix).all():
        return None
    h, w = data.shape[:2]
    x, y, bw, bh = bounds or (0, 0, w, h)
    corners = np.float32([[[x, y], [x + bw, y], [x + bw, y + bh], [x, y + bh]]])
    if matrix.shape == (3, 3):
        dest = cv2.perspectiveTransform(corners, matrix)[0]
    else:
        dest = cv2.transform(corners, matrix)[0]
    x0, y0 = np.maximum(np.floor(dest.min(axis=0)) - 1, 0).astype(int)
    x1, y1 = np.minimum(np.ceil(dest.max(axis=0)) + 2, (shape[1], shape[0])).astype(int)
    if x1 <= x0 or y1 <= y0:
        return None
    offset = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], np.float32)
    if matrix.shape == (3, 3):
        local = offset @ matrix
        warped = cv2.warpPerspective(data, local, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    else:
        local = matrix.copy()
        local[:, 2] -= (x0, y0)
        warped = cv2.warpAffine(data, local, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    return x0, y0, x1, y1, warped


def alpha_over(frame, sprite, matrix, mask=None):
    """Premultiplied interpolation avoids black fringes; writes only a local ROI."""
    prepared = sprite if isinstance(sprite, Sprite) else Sprite.prepare(sprite)
    result = _warp_roi(prepared.premultiplied, matrix, frame.shape, prepared.bounds)
    if result is None:
        return frame
    x0, y0, x1, y1, warped = result
    if mask is not None:
        warped = cv2.multiply(warped, cv2.merge([mask[y0:y1, x0:x1]] * 4), scale=1 / 255)
    roi = frame[y0:y1, x0:x1]
    keep = cv2.merge([255 - warped[:, :, 3]] * 3)
    roi[:] = cv2.add(warped[:, :, :3], cv2.multiply(roi, keep, scale=1 / 255))
    return frame


def _lerp8(dst, src, alpha):
    """dst * (1 - alpha) + src * alpha for uint8 images; ``alpha`` is uint8 0..255."""
    a = cv2.merge([alpha] * 3)
    return cv2.add(cv2.multiply(src, a, scale=1 / 255),
                   cv2.multiply(dst, cv2.bitwise_not(a), scale=1 / 255))


def _ease(old, new, then, now):
    """Move ``old`` towards ``new`` with time constant ``SUIT_SIZE_TAU`` (#102).

    Without a previous value or a usable time the new value is taken as it is.
    """
    if old is None or then is None or now is None or not now > then:
        return new
    return old + (1 - math.exp(-(now - then) / config.SUIT_SIZE_TAU)) * (new - old)


PLAYER_PAD = 50  # > largest sleeve padding (48) and the fabric blur margin (16)


def _player_rect(bbox, shape):
    """Player box plus a background ring; even origin keeps paint_fabric's half grid."""
    x, y, w, h = bbox
    x0, y0 = max(x - PLAYER_PAD, 0) & ~1, max(y - PLAYER_PAD, 0) & ~1
    return x0, y0, min(x + w + PLAYER_PAD, shape[1]), min(y + h + PLAYER_PAD, shape[0])


def _soft_inner_clip(player, bbox):
    """Mask only inward to soften edges without painting the background."""
    x0, y0, x1, y1 = _player_rect(bbox, player.shape)
    clip = np.zeros_like(player)
    distance = cv2.distanceTransform(player[y0:y1, x0:x1], cv2.DIST_L2, 3)
    clip[y0:y1, x0:x1] = (np.minimum(distance / 1.4, 1) * 255).astype(np.uint8)
    return clip


def clip_masks(player, bbox, width):
    """Torso and sleeve clip masks: player plus outward padding, never into holes.

    Computed only in the player rectangle: its ring is pure background, so every
    path to the outside and every nearest player pixel lies inside it.
    """
    margin = max(2, min(18, round(width * 0.055)))
    # Only measured sleeve sprites get extra room for EVA padding.
    arm_margin = max(2, min(48, round(width * 0.16)))
    x0, y0, x1, y1 = _player_rect(bbox, player.shape)
    body = player[y0:y1, x0:x1]
    background = cv2.compare(body, 0, cv2.CMP_EQ)
    # One linear-time distance map for both padding radii, rather than
    # a large morphology kernel per sleeve on every moving frame.
    outside_distance = cv2.distanceTransform(background, cv2.DIST_L2, 3)
    # Flood exterior background from an explicit padded border; enclosed
    # background holes stay free.
    exterior = cv2.copyMakeBorder(background, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=255)
    cv2.floodFill(exterior, None, (0, 0), 128)
    outer = cv2.compare(exterior[1:-1, 1:-1], 128, cv2.CMP_EQ)
    inside = cv2.compare(body, 0, cv2.CMP_GT)
    masks = []
    for limit in (margin, arm_margin):
        near = cv2.compare(outside_distance, limit, cv2.CMP_LE)
        full = np.zeros_like(player)
        full[y0:y1, x0:x1] = cv2.bitwise_or(inside, cv2.bitwise_and(outer, near))
        masks.append(full)
    return tuple(masks)


def _component(mask, player=None):
    """Largest player, preserving real holes (no filling between crossed arms)."""
    player = find_player(mask) if player is None else player
    if player is None:
        return None, None
    selection = np.zeros_like(mask)
    cv2.drawContours(selection, [player.contour], -1, 255, -1)
    return cv2.bitwise_and(mask, selection), player.box


def face_from_pose(pose):
    if pose is None or not all(pose.valid(i) for i in (2, 5, 0)):
        return None
    eyes = pose.points[[2, 5], :2]
    distance = float(np.linalg.norm(eyes[1] - eyes[0]))
    if distance < 3:
        return None
    cx, cy = eyes.mean(axis=0)
    return (float(cx - distance * 1.3), float(cy - distance * 0.8), distance * 2.6, distance * 3.4)


def _head_filter():
    return OneEuroFilter(config.HELMET_FILTER_MIN_CUTOFF, config.HELMET_FILTER_BETA,
                         config.POSE_FILTER_D_CUTOFF)


def _roll(pose):
    if pose is None or not all(pose.valid(i) for i in (2, 5)):
        return 0.0
    a, b = sorted(pose.points[[2, 5], :2], key=lambda p: p[0])
    return float(np.clip(np.degrees(np.arctan2(*(b - a)[::-1])), -40, 40))


class SuitRenderer:
    def __init__(self):
        self.assets, self.meta = load_assets()
        self.head = None
        self._head_time = None
        self._head_filter = _head_filter()
        self._roll_filter = _head_filter()
        self._source = None
        self._shape = None
        self.last_parts = []
        self._widths = {}
        self._face_calibration = None
        self._clear_fit()

    def _clear_fit(self):
        self._body_size = None
        self._size_time = None
        self._waist = None               # smoothed garment width at the hips (#102)
        self._waist_time = None
        self._arm_behind = {}            # (asset, side) -> drawn behind the torso (#102)

    def reset(self):
        self.head = None
        self._head_time = None
        self._head_filter.reset()
        self._roll_filter.reset()
        self.last_parts = []
        self._widths = {}
        self._face_calibration = None
        self._clear_fit()

    def _head(self, face, pose, now):
        measured = face if face is not None else face_from_pose(pose)
        eye_points = (
            pose.points[[2, 5], :2]
            if pose is not None and all(pose.valid(i) for i in (2, 5))
            else None
        )
        if eye_points is not None:
            distance = float(np.linalg.norm(eye_points[1] - eye_points[0]))
            center = eye_points.mean(axis=0)
            if distance >= 3 and face is not None:
                x, y, w, h = face
                self._face_calibration = (
                    w / distance,
                    h / distance,
                    (np.array((x + w / 2, y + h / 2)) - center) / distance,
                )
            elif distance >= 3 and self._face_calibration is not None:
                wr, hr, offset = self._face_calibration
                w, h = distance * wr, distance * hr
                cx, cy = center + offset * distance
                measured = (cx - w / 2, cy - h / 2, w, h)
        if measured is not None:
            box = np.asarray(measured, np.float32)
            if np.isfinite(box).all() and min(box[2:]) >= 5:
                # Centre, size and roll are filtered over time (#117): the box alternates
                # between YuNet and the eye-derived estimate (#59) and jittered the helmet.
                if self.head is None:
                    self._head_filter.reset()
                    self._roll_filter.reset()
                center = box[:2] + box[2:] / 2
                values = np.array([[center[0], center[1], box[2], box[3]]], np.float64)
                cx, cy, w, h = self._head_filter(values, now, float(box[2]))[0]
                roll = float(self._roll_filter(np.array([[_roll(pose)]]), now, 45.0)[0, 0])
                self.head = ((cx - w / 2, cy - h / 2, w, h), roll)
                self._head_time = now
        elif self._head_time is not None and now - self._head_time > 0.12:
            self.head = None
        return self.head

    def body_scale(self, pose, mask, now=None):
        """One shared garment size from shoulders and robust torso cross-sections.

        These are image-space widths, not an inferred physical circumference.
        Keep a generous fit and never resize left/right limbs independently.
        With ``now`` the size follows the measurement smoothed over time (#102).
        """
        shoulder = float(np.linalg.norm(pose.points[11, :2] - pose.points[12, :2]))
        if shoulder < 8:
            return shoulder
        top = pose.points[[11, 12], :2].mean(axis=0)
        bottom = (
            pose.points[[23, 24], :2].mean(axis=0)
            if all(pose.valid(i) for i in (23, 24))
            else top + (0, shoulder * 1.4)
        )
        samples = []
        for t in (0.25, 0.4, 0.55, 0.7):
            cx, cy = np.rint(top * (1 - t) + bottom * t).astype(int)
            if not (0 <= cy < mask.shape[0] and 0 <= cx < mask.shape[1] and mask[cy, cx]):
                continue
            left = right = cx
            limit = int(shoulder * 0.85)
            while left > max(0, cx - limit) and mask[cy, left - 1]:
                left -= 1
            while right < min(mask.shape[1] - 1, cx + limit) and mask[cy, right + 1]:
                right += 1
            samples.append(right - left)
        measured = max(shoulder, float(np.percentile(samples, 35)) * 1.12 if samples else shoulder)
        measured = min(measured, shoulder * 1.65)
        measured = _ease(self._body_size, measured, self._size_time, now)
        self._body_size, self._size_time = measured, now
        return measured

    def _limb(self, asset, label, a, b, width, pose, mask=None, torso=None):
        endpoints = pose.segment(a, b)
        if endpoints is None or np.linalg.norm(endpoints[1] - endpoints[0]) < 3:
            return None
        # Sleeve overlap follows garment width, not projected bone length: an
        # elbow pointing at the camera still needs a full-size padded joint.
        delta = endpoints[1] - endpoints[0]
        if asset in ("upper_arm", "forearm"):
            extension = delta / np.linalg.norm(delta) * width * 0.22
        else:
            extension = delta * 0.10
        fitted = np.array((endpoints[0] - extension, endpoints[1] + extension))
        part = self._part(asset, label, fitted, width)
        part["fit_endpoints"] = fitted
        part["endpoints"] = endpoints
        return part

    def _part(self, asset, label, endpoints, width):
        sprite, meta = self.assets[asset], self.meta[asset]
        h, w = sprite.image.shape[:2]
        anchors = np.asarray(meta["anchors"], np.float32) * (w, h)
        matrix = segment_transform(anchors, *endpoints, width, meta["width"] * w)
        if matrix is not None and label.endswith("_l"):
            # Opposite-side thumb, pocket and connector orientation; reflect
            # around the authored bone axis without a second decoded bitmap.
            normal = matrix[:, 0].copy()
            matrix[:, 2] += normal * (2 * anchors[0, 0])
            matrix[:, 0] = -normal
        return dict(
            name=label,
            asset=asset,
            matrix=matrix,
            endpoints=np.asarray(endpoints).copy(),
            width=float(width),
        )

    def _torso(self, pose, bbox, face):
        if pose is not None and all(pose.valid(i) for i in (11, 12)):
            shoulders = pose.points[[11, 12], :2].copy()
            shoulders = shoulders[np.argsort(shoulders[:, 0])]
            # Fabric style: the hips are mostly outside the picture and only guessed by
            # the pose; the torso hangs on the shoulders alone so it cannot jump (#121).
            if config.SUIT_STYLE != "fabric" and all(pose.valid(i) for i in (23, 24)):
                hips = pose.points[[23, 24], :2].copy()
                hips = hips[np.argsort(hips[:, 0])]
            else:
                # Torso continuation only: a cropped waist is not an invented arm/leg.
                down = np.array((0, np.linalg.norm(shoulders[1] - shoulders[0]) * 1.45))
                hips = shoulders + down
            span = shoulders[1] - shoulders[0]
            shoulders[0] -= span * 0.10
            shoulders[1] += span * 0.10
            hips[0] -= span * 0.13
            hips[1] += span * 0.13
            return np.float32([shoulders[0], shoulders[1], hips[0], hips[1]])
        if face is not None:
            x, y, w, h = face
            cx = x + w / 2
            return np.float32(
                [
                    [cx - w * 1.65, y + h * 1.05],
                    [cx + w * 1.65, y + h * 1.05],
                    [cx - w * 1.2, y + h * 4.3],
                    [cx + w * 1.2, y + h * 4.3],
                ]
            )
        return None

    def _helmet(self, frame, original, head, phase, person_mask):
        (fx, fy, fw, fh), angle = head
        if fw < 5 or fh < 5:
            return
        sprite = self.assets["helmet"]
        h, w = sprite.image.shape[:2]
        # The locally generated shell's clear aperture surrounds the unwarped face.
        opening = self.meta["helmet"]
        center = np.asarray(opening["opening_center"]) * (w, h)
        axes = np.asarray(opening["opening_axes"]) * (w, h)
        sx, sy = fw * 0.66 / axes[0], fh * 0.48 / axes[1]
        radians = np.radians(angle)
        rotation = np.float32(
            [[np.cos(radians), -np.sin(radians)], [np.sin(radians), np.cos(radians)]]
        )
        linear = rotation @ np.diag((sx, sy))
        target = np.array((fx + fw / 2, fy + fh * 0.5))
        matrix = np.column_stack((linear, target - linear @ center)).astype(np.float32)
        # Glass is near-clear centrally; reflections stay at the lateral edge.
        glint = np.exp(-(((sprite.glass_x + 0.77 + 0.025 * np.sin(phase * 0.35)) / 0.065) ** 2))
        glint8 = np.rint(glint * (0.07 * GLASS_UNIT)).astype(np.uint8)
        glass = cv2.add(sprite.glass_edge, np.broadcast_to(glint8[None, :], sprite.glass_edge.shape))
        # Opening and glass field share one warp (uint8, only the aperture's rectangle).
        # Paint camera pixels into the bounded aperture BEFORE shell and glass.
        warped = _warp_roi(cv2.merge([sprite.opening8, glass]), matrix, frame.shape,
                           sprite.opening_bounds)
        if warped is not None:
            x0, y0, x1, y1, fields = warped
            coverage, glass = cv2.split(fields)
            roi, raw = frame[y0:y1, x0:x1], original[y0:y1, x0:x1]
            support = person_mask[y0:y1, x0:x1].copy()
            # Keep actual face pixels even if the coarse person model has a hole.
            face_support = np.zeros(support.shape, np.uint8)
            cv2.ellipse(
                face_support,
                (round(fx + fw / 2 - x0), round(fy + fh / 2 - y0)),
                (max(1, round(fw * 0.5)), max(1, round(fh * 0.53))),
                angle,
                0,
                360,
                255,
                -1,
                cv2.LINE_AA,
            )
            support = cv2.max(support, face_support)
            interior = np.empty_like(raw)
            interior[:] = HELMET_INTERIOR
            camera = _lerp8(interior, raw, support)
            roi[:] = _lerp8(roi, camera, coverage)
        alpha_over(frame, sprite, matrix)
        if warped is not None:
            # glass 255 = strength 0.1: tint alpha (0..255) = glass * coverage / GLASS_UNIT
            strength = cv2.multiply(glass, coverage, scale=1 / GLASS_UNIT)
            tint = np.empty_like(roi)
            tint[:] = GLASS_TINT
            roi[:] = _lerp8(roi, tint, strength)

    def _fit_waist(self, quad, mask, now=None):
        """Skeletal hips are internal joints; the garment fits the outer body."""
        center = (quad[2] + quad[3]) / 2
        y, x = round(float(center[1])), round(float(center[0]))
        if not (0 <= y < mask.shape[0] and 0 <= x < mask.shape[1] and mask[y, x]):
            return quad
        left = right = x
        while left > 0 and mask[y, left - 1]:
            left -= 1
        while right < mask.shape[1] - 1 and mask[y, right + 1]:
            right += 1
        shoulder = float(np.linalg.norm(quad[1] - quad[0]))
        hip = quad[3] - quad[2]
        length = float(np.linalg.norm(hip))
        if length < 2:
            return quad
        target = float(np.clip((right - left) * 0.85, length * 0.85, shoulder * 2.1))
        target = _ease(self._waist, target, self._waist_time, now)
        self._waist, self._waist_time = target, now
        fitted = quad.copy()
        fitted[2] = center - hip / length * target / 2
        fitted[3] = center + hip / length * target / 2
        return fitted

    def render(
        self, frame, original, mask, pose=None, face=None, keep=None, now=None, source=None,
        player=None, stats=None, helmet_only=False,
    ):
        """``helmet_only``: suit switched off (#131) -- only the helmet is drawn, the
        player's own clothes and hands stay as they are in ``frame``."""
        with StageAccumulator(stats) as timings:
            return self._render(frame, original, mask, pose, face, keep, now, source,
                                player, timings, helmet_only)

    def _render(
        self, frame, original, mask, pose=None, face=None, keep=None, now=None, source=None,
        player=None, timings=None, helmet_only=False,
    ):
        """``player`` is the frame's find_player(mask) result, if the caller has it."""
        now = time.monotonic() if now is None else now
        if np.shares_memory(frame, original):
            original = original.copy()
        if source != self._source or frame.shape != self._shape:
            self.reset()
        self._source, self._shape = source, frame.shape
        with timings.stage("suit_masks"):
            player, bbox = _component(mask, player)
        self.last_parts = []
        if bbox is None:
            self.reset()
            return frame
        with timings.stage("suit_rig"):
            head = self._head(face, pose, now)
            face_box = head[0] if head is not None else None
        if pose is None and head is None:
            # No measured geometry: show the real person, never white out a face
            # or leave a guessed helmet/limb at the old position.
            with timings.stage("suit_restore"):
                cv2.copyTo(original, player, frame)
                if keep is not None:
                    cv2.copyTo(original, keep, frame)
            return frame
        if helmet_only:
            if head is not None:
                with timings.stage("suit_helmet"):
                    self._helmet(frame, original, head, now, player)
            with timings.stage("suit_restore"):
                if keep is not None:
                    cv2.copyTo(original, keep, frame)
            return frame
        with timings.stage("suit_masks"):
            # Fabric works only in the player rectangle; outside it the region is empty.
            rx0, ry0, rx1, ry1 = _player_rect(bbox, frame.shape)
            region = player[ry0:ry1, rx0:rx1].copy()
            if face_box is not None:
                x, y, w, h = face_box
                cv2.ellipse(
                    region,
                    (round(x + w / 2) - rx0, round(y + h * 0.45) - ry0),
                    (max(1, round(w * 0.7)), max(1, round(h * 0.75))),
                    0,
                    0,
                    360,
                    0,
                    -1,
                )
            elif pose is not None and all(pose.valid(i) for i in (11, 12)):
                # A body pose alone is not permission to recolour an unlocated face.
                # Measured arm sprites can still render above this conservative line.
                shoulder_y = int(min(pose.points[11, 1], pose.points[12, 1]))
                region[: max(0, shoulder_y - ry0)] = 0
            if keep is not None:
                region[keep[ry0:ry1, rx0:rx1] > 0] = 0
        # Base fabric fills small joints between the articulated pieces, never the face.
        import suit

        with timings.stage("suit_fabric"):
            target = frame[ry0:ry1, rx0:rx1]
            base = target.copy()
            suit.paint_fabric(base, region)
            cv2.copyTo(base, region, target)
        with timings.stage("suit_rig"):
            width = 0
            if pose is not None and pose.segment(11, 12) is not None:
                width = self.body_scale(pose, player, now)
            commands = []
            quad = self._torso(pose, bbox, face_box)
            if quad is not None and pose is not None:
                quad = self._fit_waist(quad, player, now)
                span = quad[1] - quad[0]
                length = float(np.linalg.norm(span))
                if length > 2 and width >= 8:
                    center = (quad[0] + quad[1]) / 2
                    half = span / length * max(length, width * 1.1) / 2
                    quad[0], quad[1] = center - half, center + half
            if width >= 8 and config.SUIT_STYLE != "fabric":
                # Limb sprites only in the rig style; with fabric the body is the mask (#121).
                for side, indices in [
                    ("l", (11, 13, 15, 19, 23, 25, 27, 31)),
                    ("r", (12, 14, 16, 20, 24, 26, 28, 32)),
                ]:
                    sh, el, wr, fi, hip, knee, ankle, toe = indices
                    for asset, a, b, factor, layer in [
                        ("thigh", hip, knee, 0.53, 0),
                        ("shin", knee, ankle, 0.48, 1),
                        ("upper_arm", sh, el, 0.504, 8),
                        ("forearm", el, wr, 0.486, 40),
                    ]:
                        part = self._limb(
                            asset, asset + "_" + side, a, b, width * factor, pose, player, quad
                        )
                        if part is not None:
                            # Far arms go behind the torso; near forearms cross in front.
                            # Hysteresis: a noisy depth must not flip the layer (#102).
                            if "arm" in asset:
                                key = (asset, side)
                                limit = (config.SUIT_ARM_FRONT_BELOW if self._arm_behind.get(key)
                                         else config.SUIT_ARM_BEHIND_ABOVE)
                                behind = np.mean(pose.points[[a, b], 2]) > width * limit
                                self._arm_behind[key] = bool(behind)
                                if behind:
                                    layer = 5
                            commands.append((layer, part))
                    hand = pose.segment(wr, fi)
                    if hand is None and pose.segment(el, wr) is not None:
                        a, b = pose.segment(el, wr)
                        direction = (b - a) / max(np.linalg.norm(b - a), 1)
                        hand = np.array((b, b + direction * width * 0.27))
                    if hand is not None:
                        direction = hand[1] - hand[0]
                        length = float(np.linalg.norm(direction))
                        if length < width * 0.12 and pose.segment(el, wr) is not None:
                            a, b = pose.segment(el, wr)
                            direction = b - a
                            length = float(np.linalg.norm(direction))
                        direction = direction / max(length, 1)
                        wrist = hand[0].copy()
                        hand = np.array(
                            (
                                wrist - direction * width * 0.072,
                                wrist
                                + direction
                                * max(
                                    width * 0.36,
                                    min(np.linalg.norm(hand[1] - wrist) * 0.9, width * 0.558),
                                ),
                            )
                        )
                        commands.append((45, self._part("glove", "glove_" + side, hand, width * 0.495)))
                    foot = pose.segment(ankle, toe)
                    if foot is not None:
                        if np.linalg.norm(foot[1] - foot[0]) < width * 0.17:
                            foot[1] = foot[0] + (0, width * 0.25)
                        commands.append((2, self._part("boot", "boot_" + side, foot, width * 0.50)))
            if quad is not None:
                sprite = self.assets["torso"]
                source_quad = np.asarray(self.meta["torso"]["quad"], np.float32) * (
                    sprite.image.shape[1],
                    sprite.image.shape[0],
                )
                # getPerspectiveTransform wants perimeter order, not two rows.
                matrix = cv2.getPerspectiveTransform(
                    source_quad[[0, 1, 3, 2]].astype(np.float32), quad[[0, 1, 3, 2]]
                )
                commands.append((10, dict(name="torso", asset="torso", matrix=matrix, endpoints=quad)))
        with timings.stage("suit_masks"):
            if width >= 8:
                # Masks come from the current player only; never retain old arm masks.
                clip, arm_clip = clip_masks(player, bbox, width)
            else:
                clip = arm_clip = _soft_inner_clip(player, bbox)
        # Keep upper-arm/torso below the helmet, wrists/gloves can occlude it.
        with timings.stage("suit_sprites"):
            for layer, part in sorted(commands, key=lambda item: item[0]):
                if layer >= 40:
                    continue
                alpha_over(
                    frame,
                    self.assets[part["asset"]],
                    part["matrix"],
                    arm_clip if part["asset"] in ("upper_arm", "forearm", "glove") else clip,
                )
                self.last_parts.append(part)
        if head is not None:
            with timings.stage("suit_helmet"):
                self._helmet(frame, original, head, now, player)
        with timings.stage("suit_sprites"):
            for layer, part in sorted(commands, key=lambda item: item[0]):
                if layer < 40:
                    continue
                alpha_over(
                    frame,
                    self.assets[part["asset"]],
                    part["matrix"],
                    arm_clip if part["asset"] in ("upper_arm", "forearm", "glove") else clip,
                )
                self.last_parts.append(part)
        with timings.stage("suit_restore"):
            if keep is not None:
                cv2.copyTo(original, keep, frame)  # includes pen excluded by the person model
        return frame
