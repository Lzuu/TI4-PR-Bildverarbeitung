"""One local garment profile: body-relative widths and material seam calibration.

No pose inference, retained tracking or asset generation. Helm and torso fitting
remain in suit_rig/body_fit. Width references describe material, not PNG canvases.
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class PartSizing:
    fraction: float = 0.0
    reference: str = 'maximum'
    sleeve_profile: tuple = None
    match: tuple = None


# Widths in units of the common garment shoulder width from #108. Cuffs inherit
# their adjoining material width instead of another independently chosen factor.
PARTS = {
    'upper_arm': PartSizing(.30, sleeve_profile=(.94, .90)),
    'forearm': PartSizing(.28, sleeve_profile=(.94, .86)),
    'glove': PartSizing(reference='proximal', match=('forearm', 'distal_width')),
    'thigh': PartSizing(.36),
    'shin': PartSizing(.30),
    'boot': PartSizing(reference='proximal', match=('shin', 'distal_width')),
}
MATERIAL_ALPHA = 32


def material_metrics(image, anchors, reference):
    """Normalized opaque widths; measured once after local sleeve preparation.

    A three-row median at each anchor avoids single antialiased edge pixels.
    Empty material is an asset error, never a zero divisor in live transforms.
    """
    alpha = image[:, :, 3] > MATERIAL_ALPHA
    h, w = alpha.shape
    columns = np.flatnonzero(alpha.any(axis=0))
    if not len(columns):
        raise ValueError('Suit asset has no visible material')
    maximum = float(columns[-1] - columns[0] + 1)
    widths = []
    for _, y in anchors:
        row = round(y * h)
        values = []
        for i in range(max(0, row-1), min(h, row+2)):
            cols = np.flatnonzero(alpha[i])
            if len(cols):
                values.append(float(cols[-1] - cols[0] + 1))
        if not values:
            raise ValueError('Suit asset anchor misses visible material')
        widths.append(float(np.median(values)))
    selected = {'maximum': maximum, 'proximal': widths[0], 'distal': widths[1]}[reference]
    return dict(width=selected / w, maximum_width=maximum / w,
                proximal_width=widths[0] / w, distal_width=widths[1] / w)


@dataclass(frozen=True)
class SuitProportions:
    hand_min: float = .32
    hand_max: float = .46
    hand_back: float = .055
    hand_direction_min: float = .12
    hand_landmark_scale: float = .9
    sleeve_overlap: float = .22
    other_overlap: float = .10
    boot_direction_min: float = .17
    boot_min: float = .25

    def widths(self, body_width, metadata):
        widths = {name: body_width * spec.fraction for name, spec in PARTS.items()
                  if spec.match is None}
        for name, spec in PARTS.items():
            if spec.match is not None:
                other, station = spec.match
                widths[name] = widths[other] * metadata[other][station] / metadata[other]['width']
        return widths

    def hand_segment(self, pose, elbow, wrist, finger, body_width):
        hand = pose.segment(wrist, finger)
        arm = pose.segment(elbow, wrist)
        if hand is None and arm is None:
            return None
        if hand is None:
            direction = arm[1] - arm[0]
            distance = 0.0
            start = arm[1]
        else:
            direction = hand[1] - hand[0]
            distance = float(np.linalg.norm(direction))
            start = hand[0]
            if distance < body_width * self.hand_direction_min and arm is not None:
                direction = arm[1] - arm[0]
        norm = float(np.linalg.norm(direction))
        if norm < 1e-6:
            return None
        direction = direction / norm
        length = np.clip(distance * self.hand_landmark_scale,
                         body_width * self.hand_min, body_width * self.hand_max)
        return np.array((start - direction * body_width * self.hand_back,
                         start + direction * length))


PROPORTIONS = SuitProportions()
