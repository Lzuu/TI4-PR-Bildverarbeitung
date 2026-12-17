"""Time-stabilized visual laser sword with a material grip and cyan light.

The drawn tip damps small jitter within a 3px*scale error bound; fast movement
passes through. The grip follows the current pose glove with a short outlier
gate and sticky hand assignment. Skin search is a fallback after a brief pose
grace period. Short marker dropouts fade visually; no held point enters gameplay.
Real frame timestamps and source identity prevent frame-rate-dependent holds
or carrying a weapon across camera/mode changes. Current hand pixels overlap the
grip; an analytic halo avoids stretching the generated image's coloured wash.
"""

import logging
import math
from collections import namedtuple

import cv2
import numpy as np

import config
import saber_art

logger = logging.getLogger(__name__)

Saber = namedtuple("Saber", "tip hilt_top hilt_bottom")


def glove_grips(parts, along=None):
    """Grip points of the gloves the suit drew: {side: (x, y)}, e.g. {"l": ..., "r": ...}.

    ``parts`` is ``SuitRenderer.last_parts`` of the current frame; a glove's
    endpoints run from the wrist to the fingertips, the grip is the palm centre
    ``along`` (config.SABER_GLOVE_GRIP) of the way.
    """
    along = config.SABER_GLOVE_GRIP if along is None else along
    grips = {}
    for part in parts or ():
        name = part.get("name", "")
        if name.startswith("glove_"):
            a, b = np.asarray(part["endpoints"], np.float32)[:2]
            grip = a + along * (b - a)
            grips[name[len("glove_"):]] = (float(grip[0]), float(grip[1]))
    return grips


_POSE_HANDS = {"l": (13, 15, 17, 19), "r": (14, 16, 18, 20)}   # elbow, wrist, pinky, index


def pose_grips(pose, along=None):
    """Palm centres from the body pose: {side: (x, y)} -- the grip without a glove (#133).

    Like MediaPipe Holistic's hand box: the middle knuckle is ``(2*index + pinky)/3``,
    the palm runs from the wrist towards it. The pose's hand points are coarse, so
    wrist -> knuckle is clamped to a fraction of the forearm; without knuckles the
    palm continues the forearm. A wrist optical flow lost (``pose.stale``) still sits
    at its old place and gives no grip -- the tracker then carries the hilt briefly.
    """
    along = config.SABER_POSE_GRIP if along is None else along
    grips = {}
    if pose is None:
        return grips
    stale = getattr(pose, "stale", None)
    for side, (e, w, p, i) in _POSE_HANDS.items():
        if not pose.valid(w) or (stale is not None and stale[w]):
            continue
        wrist = pose.points[w, :2].astype(np.float64)
        knuckles = [pose.points[j, :2].astype(np.float64) for j in (i, i, p) if pose.valid(j)]
        palm = np.mean(knuckles, axis=0) - wrist if knuckles else None
        forearm = None
        if pose.valid(e):
            forearm = wrist - pose.points[e, :2].astype(np.float64)
            length = float(np.linalg.norm(forearm))
            if length < 1:
                forearm = None
        if palm is not None and float(np.linalg.norm(palm)) >= 3:
            if forearm is not None:
                size = float(np.linalg.norm(palm))
                wanted = min(max(size, config.SABER_PALM_MIN * length),
                             config.SABER_PALM_MAX * length)
                palm = palm / size * wanted
        elif forearm is not None:
            palm = forearm * config.SABER_PALM_FALLBACK
        else:
            continue
        grip = wrist + along * palm
        grips[side] = (float(grip[0]), float(grip[1]))
    return grips


_SKIN_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))


def skin_mask(frame):
    """Skin-coloured pixels (YCrCb range), used to find the hand holding the pen.

    Computed at half resolution (4x fewer pixels, the mask is coarse anyway) on
    the raw camera image -- so the hand is found even when the suit shows it as
    a glove. Clothes in skin tones count as skin too (known limitation).
    """
    h, w = frame.shape[:2]
    small = cv2.resize(frame, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    skin = cv2.inRange(cv2.cvtColor(small, cv2.COLOR_BGR2YCrCb), (0, 133, 77), (255, 173, 127))
    skin = cv2.morphologyEx(skin, cv2.MORPH_OPEN, _SKIN_KERNEL)
    return cv2.resize(cv2.dilate(skin, _SKIN_KERNEL), (w, h), interpolation=cv2.INTER_NEAREST)


def hand_skin_patch(frame, saber, radius=None):
    """Skin mask only around the hilt centre: ``(x0, y0, mask)`` for ``draw_saber``'s
    ``occlusion`` -- real fingers over the hilt without a glove and without a
    full-frame skin search (#133). None if the region lies outside the frame."""
    radius = round(40 * config.SCALE) if radius is None else radius
    cx, cy = (np.asarray(saber.hilt_top, float) + saber.hilt_bottom) / 2
    h, w = frame.shape[:2]
    x0, y0 = max(0, int(cx) - radius), max(0, int(cy) - radius)
    x1, y1 = min(w, int(cx) + radius + 1), min(h, int(cy) + radius + 1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    return x0, y0, skin_mask(frame[y0:y1, x0:x1])


def find_band(frame, tip, radius=None):
    """Centre of the blue band on the pen, or None (#133).

    The band marks where the player's hand begins: the blade ends there and the
    hilt starts. The nearest blue blob of band size within ``radius`` of ``tip``
    counts; a big blue area (pullover) is too large, a blob at the tip leaves no blade.
    """
    s2 = config.SCALE ** 2
    radius = config.SABER_BAND_RADIUS * config.SCALE if radius is None else radius
    h, w = frame.shape[:2]
    x0, y0 = max(int(tip[0] - radius), 0), max(int(tip[1] - radius), 0)
    x1, y1 = min(int(tip[0] + radius) + 1, w), min(int(tip[1] + radius) + 1, h)
    if x1 - x0 < 3 or y1 - y0 < 3:
        return None
    hsv = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    blue = cv2.inRange(hsv, config.SABER_BAND_LOWER, config.SABER_BAND_UPPER)
    n, _labels, stats, centroids = cv2.connectedComponentsWithStats(blue, connectivity=8)
    best, best_dist = None, None
    for i in range(1, n):
        area = stats[i, cv2.CC_STAT_AREA]
        if not config.SABER_BAND_MIN_AREA * s2 <= area <= config.SABER_BAND_MAX_AREA * s2:
            continue
        cx, cy = centroids[i][0] + x0, centroids[i][1] + y0
        dist = math.hypot(cx - tip[0], cy - tip[1])
        if dist < 15 * config.SCALE or dist > radius:
            continue
        if best_dist is None or dist < best_dist:
            best, best_dist = (float(cx), float(cy)), dist
    return best


def hand_length(frame, band, direction, max_length=None, gap=None):
    """How far the hand reaches from ``band`` along ``direction`` (unit, away from the
    tip): the hilt length that covers the whole fist, or None without skin (#133).

    Walks along the pen axis on a local skin mask (a 9 px wide strip); the band itself
    and short gaps between fingers are bridged, the first longer gap ends the hand.
    """
    max_length = config.SABER_HILT_MAX * config.SCALE if max_length is None else max_length
    gap = 8 * config.SCALE if gap is None else gap
    band = np.asarray(band, float)
    u = np.asarray(direction, float)
    u = u / max(float(np.linalg.norm(u)), 1e-6)
    end = band + u * max_length
    pad = int(6 * config.SCALE) + 4
    h, w = frame.shape[:2]
    x0, y0 = max(0, int(min(band[0], end[0])) - pad), max(0, int(min(band[1], end[1])) - pad)
    x1, y1 = min(w, int(max(band[0], end[0])) + pad + 1), min(h, int(max(band[1], end[1])) + pad + 1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    skin = skin_mask(frame[y0:y1, x0:x1])
    normal = np.array((-u[1], u[0]))
    steps = np.arange(0, int(max_length) + 1, dtype=float)
    hit = np.zeros(len(steps), bool)
    for offset in (-4, 0, 4):
        pts = band + np.outer(steps, u) + normal * offset * config.SCALE
        xs, ys = np.rint(pts[:, 0]).astype(int) - x0, np.rint(pts[:, 1]).astype(int) - y0
        inside = (xs >= 0) & (xs < x1 - x0) & (ys >= 0) & (ys < y1 - y0)
        hit[inside] |= skin[ys[inside], xs[inside]] > 0
    last = None
    for step, on in zip(steps, hit):
        if on:
            last = step
        elif last is not None and step - last > gap:
            break
        elif last is None and step > 2 * gap:          # band thickness, then the hand must start
            break
    if last is None:
        return None
    return float(min(last + 6 * config.SCALE, max_length))


def measure_band(frame, tip):
    """Band position and the hilt length through the hand: ``(band, hilt)``, each may be None."""
    if tip is None:
        return None, None
    band = find_band(frame, tip)
    if band is None:
        return None, None
    axis = np.subtract(band, tip)
    return band, hand_length(frame, band, axis / max(float(np.linalg.norm(axis)), 1e-6))


def find_hand(skin, tip, radius, exclude=None, min_area=None, hand_size=None):
    """Where the hand holding the pen is, or None.

    The nearest skin blob (by its closest pixel) within ``radius`` of ``tip``;
    blobs centred in ``exclude`` (the face box x, y, w, h) are ignored. The
    result is the centre of the part of that blob next to the pen (within
    ``hand_size`` of its closest pixel) -- a hand touching a bare arm or a
    skin-coloured object must not drift into the middle of it all.
    """
    if skin is None:
        return None
    if min_area is None:
        min_area = 400 * config.SCALE ** 2
    if hand_size is None:
        hand_size = 80 * config.SCALE
    h, w = skin.shape[:2]
    x0, y0 = max(int(tip[0] - radius), 0), max(int(tip[1] - radius), 0)
    x1, y1 = min(int(tip[0] + radius) + 1, w), min(int(tip[1] + radius) + 1, h)
    if x0 >= x1 or y0 >= y1:
        return None
    window = cv2.threshold(skin[y0:y1, x0:x1], 127, 255, cv2.THRESH_BINARY)[1]
    n, labels, stats, centroids = cv2.connectedComponentsWithStats(window, connectivity=8)
    if n <= 1:
        return None
    # distances only for the skin pixels (far fewer than the whole window)
    ys, xs = np.nonzero(labels)
    lab = labels[ys, xs]
    xs = xs.astype(np.float32) + x0
    ys = ys.astype(np.float32) + y0
    dist = np.hypot(xs - tip[0], ys - tip[1])
    nearest = np.full(n, np.inf, np.float32)
    np.minimum.at(nearest, lab, dist)                # closest pixel of every blob
    best, best_dist = None, None
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < min_area or nearest[i] > radius:
            continue
        if exclude is not None:
            cx, cy = centroids[i][0] + x0, centroids[i][1] + y0
            ex, ey, ew, eh = exclude
            if ex - 0.3 * ew <= cx <= ex + 1.3 * ew and ey - 0.3 * eh <= cy <= ey + 1.3 * eh:
                continue
        if best_dist is None or nearest[i] < best_dist:
            best, best_dist = i, nearest[i]
    if best is None:
        return None
    part = (lab == best) & (dist <= best_dist + hand_size)
    return float(xs[part].mean()), float(ys[part].mean())


def saber_toward(tip, direction, blade_length=None, hilt_length=None):
    """Saber of fixed length from ``tip`` along ``direction`` (unit vector, blade then hilt)."""
    if blade_length is None:
        blade_length = config.SABER_LENGTH * config.SCALE
    if hilt_length is None:
        hilt_length = config.SABER_HILT_LENGTH * config.SCALE
    dx, dy = direction
    as_int = lambda q: (int(round(q[0])), int(round(q[1])))
    top = (tip[0] + dx * blade_length, tip[1] + dy * blade_length)
    bottom = (top[0] + dx * hilt_length, top[1] + dy * hilt_length)
    return Saber((int(tip[0]), int(tip[1])), as_int(top), as_int(bottom))


MAX_TILT = math.radians(75)      # largest tilt from straight down


class SaberTracker:
    """Stable visual weapon; gameplay continues using unfiltered live pen samples.

    Explicit timestamps are used in the game. Timestamp-free callers advance at
    REF_FPS for deterministic standalone use. Only a short visual dropout is held.
    """
    def __init__(self, smoothing=0.6, blade_length=None, hilt_length=None, radius=None,
                 confirm_frames=4, jump_angle=45, keep_frames=None,
                 adapt_rate=0.05, min_blade=None, max_blade=None):
        self.smoothing = smoothing
        self.blade_length, self.hilt_length, self.radius = blade_length, hilt_length, radius
        self.confirm_frames, self.jump = confirm_frames, math.radians(jump_angle)
        self.grip_hold = config.SABER_GRIP_HOLD if keep_frames is None else keep_frames/config.REF_FPS
        self.adapt_rate, self.min_blade, self.max_blade = adapt_rate, min_blade, max_blade
        self._source = None
        self._streak = 0
        self._reset()

    def _reset(self):
        self.angle, self.length = 0., None
        self._pending = 0.
        self._side = self._switch = None
        self._tracking_source = None
        self._last_time = self._tip_time = self._grip_time = None
        self._tip = self._saved = self._offset = self._grip_tip = None
        self._candidate = None
        self._angle_candidate = None
        self._easing = False             # hilt glides to a new hand instead of snapping (#133)
        self._band = None                # damped band position (#133)
        self._hand_hilt = None           # smoothed hilt length measured through the hand
        self.visibility = 0.

    @property
    def hand_side(self):
        return self._side

    def _radius(self):
        return self.radius if self.radius is not None else config.SABER_HAND_RADIUS*config.SCALE

    def _min_blade(self):
        return self.min_blade if self.min_blade is not None else 60*config.SCALE

    def _max_blade(self):
        return self.max_blade if self.max_blade is not None else 320*config.SCALE

    def _adapt_length(self, distance, hilt):
        wanted = min(max(distance-hilt/2, self._min_blade()), self._max_blade())
        alpha = 1-(1-self.adapt_rate)**(self._dt*config.REF_FPS)
        self.length += (wanted-self.length)*alpha

    def _target(self, tip, skin, face):
        hand = find_hand(skin, tip, self._radius(), face)
        if hand is None:
            return None
        dx, dy = hand[0]-tip[0], hand[1]-tip[1]
        if dy <= 0:
            return None
        angle = math.atan2(dx, dy)
        return (angle, math.hypot(dx, dy)) if abs(angle)<=MAX_TILT else None

    def _glove(self, tip, hands):
        reach = {side:math.dist(tip,grip) for side,grip in (hands or {}).items()
                 if np.isfinite(grip).all() and math.dist(tip,grip)<=self._radius()}
        if not reach:
            self._switch = None
            return None
        best = min(reach,key=reach.get)
        if self._side is None:
            self._side = best
        elif best != self._side:
            clearly_closer = self._side not in reach or reach[best]<config.SABER_HAND_SWITCH*reach[self._side]
            if clearly_closer:
                if self._switch is None or self._switch[0]!=best:
                    self._switch = (best,self._now)
                if self._now-self._switch[1]>=config.SABER_HAND_SWITCH_SECONDS:
                    self._side,self._switch,self._offset = best,None,None
            else:
                self._switch = None
        else:
            self._switch = None
        return hands[self._side] if self._side in reach else None

    @staticmethod
    def _translate(saber, tip):
        delta=np.asarray(tip)-saber.tip
        point=lambda value:tuple(np.rint(np.asarray(value)+delta).astype(int))
        return Saber(tuple(np.rint(tip).astype(int)),point(saber.hilt_top),point(saber.hilt_bottom))

    def _on_glove(self, tip, grip, hilt):
        tip=np.asarray(tip,float);desired=np.asarray(grip,float)-tip
        if self._offset is not None and self._grip_time is not None and self._now-self._grip_time>.35:
            self._offset=None
        if self._offset is None and self._saved is not None:
            # New hand or back from the skin fallback: start where the hilt is drawn (#133)
            self._offset=(np.asarray(self._saved.hilt_top,float)+self._saved.hilt_bottom)/2-tip
            self._easing=True
        if self._offset is not None and self._easing:
            self._offset=self._offset+(desired-self._offset)*(1-math.exp(-self._dt/.055))
            if np.linalg.norm(desired-self._offset)<=5*config.SCALE:
                self._easing=False
        elif self._offset is not None:
            difference=float(np.linalg.norm(desired-self._offset))
            translation=0. if self._grip_tip is None else float(np.linalg.norm(tip-self._grip_tip))
            if difference>70*config.SCALE+2*translation:
                if self._candidate is None or np.linalg.norm(desired-self._candidate[0])>30*config.SCALE:
                    self._candidate=(desired.copy(),self._now)
                if self._now-self._candidate[1]<.05:
                    return self._translate(self._saved,tip)
            else:
                self._candidate=None
            alpha=1-math.exp(-self._dt/.055)
            fitted=self._offset+(desired-self._offset)*alpha
            error=desired-fitted;distance=float(np.linalg.norm(error))
            if distance>5*config.SCALE:
                fitted=desired-error/distance*5*config.SCALE
            self._offset=fitted
        else:
            self._offset=desired
        self._candidate=None
        self._grip_time,self._grip_tip=self._now,tip.copy()
        grip=tip+self._offset
        dx,dy=grip-tip;distance=math.hypot(dx,dy)
        # An end-on pen provides no reliable axis; retain the previous one.
        if distance>=max(12*config.SCALE,hilt*.4):
            self.angle=math.atan2(dx,dy)
        self.length=min(max(distance-hilt/2,self._min_blade()),self._max_blade())
        self._pending=0.
        direction=np.array((math.sin(self.angle),math.cos(self.angle)))
        point=lambda value:tuple(np.rint(value).astype(int))
        return Saber(point(tip),point(grip-direction*hilt/2),point(grip+direction*hilt/2))

    def _note(self, source):
        if source==self._source:
            self._streak=0.
            return
        self._streak+=self._dt*config.REF_FPS
        if self._streak+1e-6>=self.confirm_frames:
            self._source,self._streak=source,0.
            logger.info('Saber hilt %s',{'glove':'on the tracked hand (glove or pose)',
                                         'band':'at the blue band on the pen'}.get(source,'on the skin hand'))

    @staticmethod
    def _damp(previous, value, dt):
        """Small jitter is damped within a 3px*scale error bound; large moves pass through."""
        if previous is None:
            return value
        delta=value-previous;distance=float(np.linalg.norm(delta))
        if distance>=12*config.SCALE:
            return value
        fitted=previous+delta*(1-math.exp(-dt/.055))
        error=value-fitted;length=float(np.linalg.norm(error))
        return fitted if length<=3*config.SCALE else value-error/length*3*config.SCALE

    def _on_band(self, tip, band, measured):
        """Blade from the tip to the band, hilt from the band through the hand (#133)."""
        self._band=self._damp(self._band,np.asarray(band,float),self._dt)
        tip=np.asarray(tip,float)
        axis=self._band-tip;distance=float(np.linalg.norm(axis))
        if distance<15*config.SCALE:
            return None
        if measured is not None and math.isfinite(measured):
            alpha=1-math.exp(-self._dt/.15)
            self._hand_hilt=measured if self._hand_hilt is None else self._hand_hilt+(measured-self._hand_hilt)*alpha
        hilt=self._hand_hilt if self._hand_hilt is not None else (
            self.hilt_length if self.hilt_length is not None else config.SABER_HILT_LENGTH*config.SCALE)
        u=axis/distance
        self.angle,self.length=math.atan2(u[0],u[1]),distance
        self._offset,self._easing,self._candidate,self._pending=None,False,None,0.
        self._grip_time,self._grip_tip=self._now,tip.copy()
        point=lambda value:tuple(np.rint(value).astype(int))
        return Saber(point(tip),point(self._band),point(self._band+u*hilt))

    def update(self, tip, skin, face=None, hands=None, now=None, source=None, band=None, hilt=None):
        """``band``: blue band on the pen (blade ends, hilt begins); ``hilt``: hilt length
        measured through the hand -- both from ``measure_band``, optional (#133)."""
        now=(0. if self._last_time is None else self._last_time+1/config.REF_FPS) if now is None else float(now)
        if not math.isfinite(now):
            self._reset()
            return None
        if source!=self._tracking_source or (self._last_time is not None and now<self._last_time):
            self._reset()
        self._tracking_source=source
        self._dt=1/config.REF_FPS if self._last_time is None else max(0.,min(.1,now-self._last_time))
        self._now=self._last_time=now
        if tip is None or not np.isfinite(tip).all():
            age=float('inf') if self._tip_time is None else now-self._tip_time
            self.visibility=max(0.,1-age/config.SABER_MARKER_HOLD)
            if self._saved is not None and age<config.SABER_MARKER_HOLD:
                return self._saved
            self._reset()
            self._tracking_source=source;self._last_time=now
            return None
        tip=np.asarray(tip,float)
        if self._tip is not None:
            delta=tip-self._tip;distance=float(np.linalg.norm(delta))
            if distance<12*config.SCALE:
                fitted=self._tip+delta*(1-math.exp(-self._dt/.055))
                error=tip-fitted;length=float(np.linalg.norm(error))
                self._tip=fitted if length<=3*config.SCALE else tip-error/length*3*config.SCALE
            else:self._tip=tip
        else:self._tip=tip
        tip=tuple(np.rint(self._tip).astype(int))
        self._tip_time,self.visibility=now,1.
        if band is not None and np.isfinite(band).all():
            saber=self._on_band(tip,band,hilt)
            if saber is not None:
                self._note('band')
                self._saved=saber
                return saber
        else:
            self._band=None
        hilt=self.hilt_length if self.hilt_length is not None else config.SABER_HILT_LENGTH*config.SCALE
        if self._hand_hilt is not None:
            hilt=self._hand_hilt         # the hand measured at the band keeps its size
        if self.length is None:
            self.length=self.blade_length if self.blade_length is not None else config.SABER_LENGTH*config.SCALE
        grip=self._glove(tip,hands)
        if grip is not None:
            self._note('glove')
            self._saved=self._on_glove(tip,grip,hilt)
            return self._saved
        if self._saved is not None and self._grip_time is not None and now-self._grip_time<=self.grip_hold:
            self._saved=self._translate(self._saved,tip)
            return self._saved
        self._note('skin')
        if callable(skin):skin=skin()
        found=self._target(tip,skin,face)
        if found is not None:
            difference=(found[0]-self.angle+math.pi)%(2*math.pi)-math.pi
            if abs(difference)>self.jump:
                if self._angle_candidate is None or abs((found[0]-self._angle_candidate+math.pi)%(2*math.pi)-math.pi)>math.radians(15):
                    self._pending=0.
                    self._angle_candidate=found[0]
                self._pending+=self._dt*config.REF_FPS
                if self._pending+1e-6>=self.confirm_frames:
                    self.angle,self._pending=found[0],0.
                    self._angle_candidate=None
                    self._adapt_length(found[1],hilt)
            else:
                self._pending=0.
                self._angle_candidate=None
                self.angle+=difference*(1-self.smoothing**(self._dt*config.REF_FPS))
                self._adapt_length(found[1],hilt)
        else:
            self._pending=0.  # Missing hand must not make the weapon rotate by itself.
            self._angle_candidate=None
        self._saved=saber_toward(tip,(math.sin(self.angle),math.cos(self.angle)),self.length,hilt)
        return self._saved


GLOW_QUARTER_SIGMA = 20.0        # from this blur on, the glow is drawn at quarter size (#61)


def _add_glow(frame, a, b, color, thickness, sigma):
    """Add a blurred, coloured line from ``a`` to ``b`` (additive light) in place."""
    h, w = frame.shape[:2]
    margin = int(thickness + 3 * sigma)
    x0 = max(min(a[0], b[0]) - margin, 0)
    y0 = max(min(a[1], b[1]) - margin, 0)
    x1 = min(max(a[0], b[0]) + margin, w)
    y1 = min(max(a[1], b[1]) + margin, h)
    if x0 >= x1 or y0 >= y1:
        return
    # the glow is soft anyway: draw and blur at half resolution, then scale up. A wide
    # blur (sigma >= 20, the outer glow at full-screen scale) goes to quarter size:
    # 2.1 -> 0.4 ms, the blur on the canvas stays >= 5 px, light within 2 % (#61)
    k = 4 if sigma >= GLOW_QUARTER_SIGMA else 2
    hw, hh = max(1, (x1 - x0) // k), max(1, (y1 - y0) // k)
    canvas = np.zeros((hh, hw, 3), np.uint8)
    cv2.line(canvas, ((a[0] - x0) // k, (a[1] - y0) // k), ((b[0] - x0) // k, (b[1] - y0) // k),
             color, max(1, thickness // k), cv2.LINE_AA)
    canvas = cv2.GaussianBlur(canvas, (0, 0), max(0.5, sigma / k))
    canvas = cv2.resize(canvas, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
    roi = frame[y0:y1, x0:x1]
    cv2.add(roi, canvas, dst=roi)


def _draw_weapon(frame, saber, color):
    """Material grip and a single controlled emissive halo, no marker-colour wash."""
    if saber is None:
        return frame
    s = config.SCALE
    tip, emitter, pommel = saber
    # When the pen points at the camera its tip can be inside the handle.
    visible=np.dot(np.subtract(tip,emitter),np.subtract(emitter,pommel))>0
    if visible:
        _add_glow(frame, tip, emitter, color, max(4,int(18*s)), max(1.,5*s))
        cv2.line(frame, tip, emitter, color, max(4,int(14*s)),cv2.LINE_AA)
        cv2.line(frame, tip, emitter, (255,255,255), max(3,int(8*s)),cv2.LINE_AA)
    if saber_art.draw(frame,saber,s):
        return frame

    # hilt along the saber axis: dark metal grip with ridges, bright emitter ring
    # at the blade end, lighter pommel cap at the other end
    width = max(6, int(18 * s))
    length = math.dist(emitter, pommel) or 1.0
    d = ((pommel[0] - emitter[0]) / length, (pommel[1] - emitter[1]) / length)
    perp = (-d[1], d[0])

    def across(t, half, color, thickness):
        cx, cy = emitter[0] + d[0] * length * t, emitter[1] + d[1] * length * t
        cv2.line(frame, (int(round(cx - perp[0] * half)), int(round(cy - perp[1] * half))),
                 (int(round(cx + perp[0] * half)), int(round(cy + perp[1] * half))),
                 color, thickness, cv2.LINE_AA)

    cv2.line(frame, emitter, pommel, (60, 60, 65), width)
    for t in (0.35, 0.5, 0.65, 0.8):
        across(t, width / 2, (25, 25, 30), max(1, int(3 * s)))
    across(0.04, width / 2 + max(1, int(3 * s)), (190, 190, 195), max(2, int(6 * s)))
    across(0.96, width / 2, (120, 120, 125), max(2, int(5 * s)))
    return frame


def glove_occlusion(parts, side, sprite, shape, saber):
    """Only the current drawn glove may overlap the grip; no stale hand mask."""
    if saber is None or sprite is None or side is None:return None
    from suit_rig import _warp_roi
    for part in parts or ():
        if part.get('name')!='glove_'+side:continue
        grip=glove_grips([part]).get(side)
        centre=(np.asarray(saber.hilt_top)+saber.hilt_bottom)/2
        if grip is None or math.dist(centre,grip)>12*config.SCALE:return None
        if part.get('matrix') is None:return None
        result=_warp_roi(sprite.image[:,:,3],part['matrix'],shape,sprite.bounds)
        if result is not None:
            x,y,_,_,alpha=result
            return x,y,alpha
    return None


def _grip_patch(frame,saber,occlusion):
    """Save a narrow, rounded finger band from the already rendered real hand.

    This is a conservative visual overlap, not a reconstruction of finger pose.
    The alpha comes from the CURRENT glove/skin; background pixels never cover it.
    """
    if occlusion is None:return None
    ox,oy,mask=occlusion
    grip=(np.asarray(saber.hilt_top,float)+saber.hilt_bottom)/2
    radius=max(3,round(18*config.SCALE))
    x0,y0=max(0,ox,round(grip[0])-radius),max(0,oy,round(grip[1])-radius)
    x1,y1=min(frame.shape[1],ox+mask.shape[1],round(grip[0])+radius+1),min(frame.shape[0],oy+mask.shape[0],round(grip[1])+radius+1)
    if x1<=x0 or y1<=y0:return None
    direction=np.subtract(saber.hilt_bottom,saber.hilt_top).astype(float)
    length=float(np.linalg.norm(direction))
    if length<1:return None
    direction/=length
    yy,xx=np.mgrid[y0:y1,x0:x1]
    dx,dy=xx-grip[0],yy-grip[1]
    along=dx*direction[0]+dy*direction[1]
    across=dx*direction[1]-dy*direction[0]
    support=mask[y0-oy:y1-oy,x0-ox:x1-ox].astype(np.float32)/255
    curve=.8*config.SCALE*(across/(11*config.SCALE))**2
    band=np.zeros_like(along)
    for offset in (-4,0,4):
        band=np.maximum(band,np.clip((2.1*config.SCALE-np.abs(along-offset*config.SCALE-curve))/(.7*config.SCALE),0,1))
    band*=np.clip((12*config.SCALE-np.abs(across))/(2*config.SCALE),0,1)
    alpha=(support*band)[:,:,None]
    raw=frame[y0:y1,x0:x1].copy()
    # Small contact shadow behind the grip, restricted to current hand pixels.
    shadow=support*np.exp(-((across/(12*config.SCALE))**4+(along/(12*config.SCALE))**4))*.10
    frame[y0:y1,x0:x1]=(raw*(1-shadow[:,:,None])).astype(np.uint8)
    return x0,y0,raw,alpha


def draw_saber(frame, saber, color=None, *, occlusion=None, opacity=1., artwork=None):
    """Draw a grounded weapon, optionally fading through a short visual dropout."""
    if saber is None or opacity<=0:return frame
    color=config.SABER_COLOR if color is None else color
    snapshot=None
    if opacity<1:
        points=np.asarray(saber);margin=max(8,round(40*config.SCALE))
        x0,y0=np.maximum(points.min(axis=0)-margin,0)
        x1,y1=np.minimum(points.max(axis=0)+margin+1,(frame.shape[1],frame.shape[0]))
        if x1>x0 and y1>y0:snapshot=(x0,y0,x1,y1,frame[y0:y1,x0:x1].copy())
    patch=_grip_patch(frame,saber,occlusion)
    if artwork is None:
        _draw_weapon(frame,saber,color)
    else:
        artwork(frame,saber)
    if patch is not None:
        x,y,raw,alpha=patch;h,w=raw.shape[:2];roi=frame[y:y+h,x:x+w]
        roi[:]=np.rint(raw*alpha+roi*(1-alpha)).astype(np.uint8)
    if snapshot is not None:
        x0,y0,x1,y1,raw=snapshot;roi=frame[y0:y1,x0:x1]
        roi[:]=np.rint(roi*opacity+raw*(1-opacity)).astype(np.uint8)
    return frame
