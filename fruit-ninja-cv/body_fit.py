"""Conservative 2D garment measurements from the current pose and silhouette."""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class BodyMeasurements:
    shoulder_center: np.ndarray
    hip_center: np.ndarray
    across: np.ndarray
    shoulder_width: float  # garment widths include the same 8% ease
    hip_width: float
    torso_length: float
    quality: str          # mask / pose / estimated (missing or implausible hips)

    def quad(self):
        shoulder = self.across * self.shoulder_width / 2
        hip = self.across * self.hip_width / 2
        return np.float32([self.shoulder_center - shoulder, self.shoulder_center + shoulder,
                           self.hip_center - hip, self.hip_center + hip])


def _cross_section(mask, center, across, shoulder, pose):
    """Central connected run; reject clipped, saturated or arm-covered edges."""
    limit = max(2, int(np.ceil(shoulder * .85)))
    offsets = np.arange(-limit, limit + 1)
    xy = np.rint(center + offsets[:, None] * across).astype(int)
    h, w = mask.shape
    inside = (xy[:, 0] >= 0) & (xy[:, 0] < w) & (xy[:, 1] >= 0) & (xy[:, 1] < h)
    filled = np.zeros(len(xy), bool)
    filled[inside] = mask[xy[inside, 1], xy[inside, 0]] > 0
    if not filled[limit]:
        return None
    gaps = np.flatnonzero(~filled)
    left = gaps[gaps < limit]
    right = gaps[gaps > limit]
    if not len(left) or not len(right):
        return None
    lo, hi = left[-1], right[0]
    if not inside[[lo, hi]].all():
        return None
    width = float(hi - lo - 1)
    if not shoulder * .65 <= width <= shoulder * 1.45:
        return None
    # A connected arm can extend the silhouette. Its centre must be inside
    # the measured run to reject it; an arm outside the mask is no evidence.
    for a, b in ((11, 13), (13, 15), (12, 14), (14, 16)):
        segment = pose.segment(a, b)
        if segment is None:
            continue
        start, end = segment
        delta = end - start
        for offset in (lo - limit + 1, hi - limit - 1):
            edge = center + across * offset
            t = np.clip(np.dot(edge - start, delta) / max(np.dot(delta, delta), 1e-6), 0, 1)
            nearest = start + t * delta
            side = np.dot(nearest - center, across)
            if lo - limit < side < hi - limit and np.linalg.norm(edge - nearest) < shoulder * .20:
                return None
    return width


def measure_body(pose, mask, *, require_hip_support=False):
    """No bounding-box dimensions and no retained geometry or physical 3D claims.

    Mask widths outside 0.65–1.45 shoulder spans are untrusted. Torso length
    must be 0.65–2.4 spans; missing hips continue 1.35 spans perpendicular to
    the shoulders. These bounds cover front-facing upper bodies and mild lean.
    """
    if pose is None or pose.segment(11, 12) is None:
        return None
    shoulders = pose.points[[11, 12], :2]
    if not np.isfinite(shoulders).all():
        return None
    span = shoulders[1] - shoulders[0]
    shoulder = float(np.linalg.norm(span))
    if shoulder < 8 or shoulder > max(mask.shape) * 1.5:
        return None
    across = span / shoulder * (1 if span[0] >= 0 else -1)
    down = np.array((-across[1], across[0]))
    top = shoulders.mean(axis=0)
    bottom = top + down * shoulder * 1.35
    hip_joint_width = shoulder * .70
    hips_valid = False
    if pose.segment(23, 24) is not None:
        hips = pose.points[[23, 24], :2]
        candidate = hips.mean(axis=0)
        length = float(np.linalg.norm(candidate - top))
        hip_span = float(np.linalg.norm(hips[1] - hips[0]))
        supported = True
        if require_hip_support:
            # Fabric must not follow guessed hips outside the actual picture (#121).
            # A bounded, central silhouette run must exist near the lower torso.
            supported = all(_cross_section(mask, top * (1-f) + candidate * f,
                            across, shoulder, pose) is not None for f in (.75, .9))
        if (supported and np.isfinite(hips).all() and shoulder * .65 <= length <= shoulder * 2.4
                and shoulder * .25 <= hip_span <= shoulder * 1.5
                and np.dot(candidate - top, down) >= length * .7):
            bottom, hip_joint_width, hips_valid = candidate, hip_span, True
            axis = (bottom - top) / length
            across = np.array((axis[1], -axis[0]))
    samples = [[], []]
    # Start below the shoulder caps where upper arms naturally join the chest.
    for group, fractions in enumerate(((.35, .5, .65), (.7, .85, 1.0))):
        for fraction in fractions:
            center = top * (1 - fraction) + bottom * fraction
            width = _cross_section(mask, center, across, shoulder, pose)
            if width is not None:
                samples[group].append(width)
    upper, lower = samples
    measured = len(upper) >= 2 and len(lower) >= 2
    upper_width = max(shoulder, float(np.percentile(upper, 35))) if len(upper) >= 2 else shoulder
    hip_width = max(hip_joint_width, shoulder * .78)
    if len(lower) >= 2:
        hip_width = max(hip_joint_width, float(np.percentile(lower, 35)))
    # One ease factor for both ends, with the same anatomical upper bound.
    upper_width = min(upper_width, shoulder * 1.45) * 1.08
    hip_width = float(np.clip(hip_width, shoulder * .65, shoulder * 1.45)) * 1.08
    return BodyMeasurements(top, bottom, across, upper_width, hip_width,
                            float(np.linalg.norm(bottom - top)),
                            'estimated' if not hips_valid else 'mask' if measured else 'pose')
