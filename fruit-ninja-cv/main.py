"""Fruit Ninja CV -- entry point and game loop.

The window opens in fullscreen and the whole layout + physics scale to the
screen resolution (responsive). You start by holding the pen on the "Start"
circle (VR-style dwell). Pen colour (white ball), background (greenscreen) and
suit (helmet only) are fixed in config.py, there is no menu tile for them (#153);
only the outfit tile is clickable.

States:
  FACE_SCAN  First screen: face into the circle -> known player is greeted,
             a new face is recorded (only if face identification is available).
  NAME_ENTRY A new player types their name with the pen (on-screen keyboard).
  MENU       Start / Quit / Spieler wechseln / Outfit (pen dwell).
  DIFFICULTY Pick the difficulty (Einfach / Mittel / Schwer) by dwelling.
  PLAY       Slice thrown fruits with the pen (touch is enough), avoid bombs.
  GAME_OVER  Score + Top-3 leaderboard; dwell on Neustart / Startmenue / Quit.

Keys: q quit | d debug view (camera + pen) | k next camera | z greenscreen zoom on/off
      | b (re)capture the empty background for space mode
"""

import logging
import os
import re
import subprocess
import sys
import time

import cv2
import numpy as np

import config
import background
import suit
import lightsaber
import outfits
import yolo_seg
from contextlib import nullcontext
from inference_worker import LatestWorker
from async_perception import AsyncSegmenter, AsyncPoseInfer
import pose_tracking
from suit_rig import SuitRenderer
from marker_tracker import MarkerTracker
from blade import Blade
from challenge import ChallengeGame
from game import Game
from motion import StrokeTracker
from pen_filter import PenFilter
from utils import draw_text
from logging_config import setup_logging
from difficulty import LEVELS
from colors import COLORS
from dwell import DwellTracker
from sound import SoundPlayer
import cameras
import face_id
import highscore
import perf
import keyboard

logger = logging.getLogger(__name__)

STATE_FACE_SCAN = "face_scan"
STATE_NAME_ENTRY = "name_entry"
STATE_MENU = "menu"
STATE_DIFFICULTY = "difficulty"
STATE_PLAY = "play"
STATE_GAME_OVER = "game_over"


DEFAULT_SCREEN = (1280, 720)


def _windows_user32():
    import ctypes
    return ctypes.windll.user32


def detect_screen_size(platform=None):
    """Logical screen size of the primary display -- no GUI toolkit.

    Windows: ``GetSystemMetrics`` (logical pixels, i.e. after display scaling,
    the same units the OpenCV window uses; #41, CR-08). macOS: system_profiler
    (tkinter aborts with 'Tcl_FindHashEntry on deleted table' when mixed with
    OpenCV's Cocoa window). Anything else or any failure: ``DEFAULT_SCREEN``.
    """
    platform = platform or sys.platform
    try:
        if platform == "win32":
            user32 = _windows_user32()
            w, h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
            if w > 0 and h > 0:
                return w, h
        elif platform == "darwin":
            out = subprocess.run(["system_profiler", "SPDisplaysDataType"],
                                 capture_output=True, text=True, timeout=6).stdout
            m = re.search(r"UI Looks like:\s*(\d+)\s*x\s*(\d+)", out)
            if m:
                return int(m.group(1)), int(m.group(2))
            m = re.search(r"Resolution:\s*(\d+)\s*x\s*(\d+)", out)
            if m:
                w, h = int(m.group(1)), int(m.group(2))
                if w >= 2560:                 # Retina physical -> approximate points
                    w, h = w // 2, h // 2
                return w, h
    except Exception:
        logger.warning("Screen-size detection failed; using default", exc_info=True)
        return DEFAULT_SCREEN
    logger.warning("Screen size unknown on %s; using default %dx%d", platform, *DEFAULT_SCREEN)
    return DEFAULT_SCREEN


def canvas_size(sw, sh, platform=None):
    """Render size ``(width, height)`` for a screen of ``sw`` x ``sh``.

    macOS: full screen height at the 16:10 usable fullscreen area (``ASPECT``).
    Elsewhere the canvas takes the screen's own aspect, so the fullscreen
    stretch does not distort (#41, CR-08), and its height is capped at
    ``MAX_CANVAS_HEIGHT`` because the frame time grows with the pixel count.
    """
    platform = platform or sys.platform
    if platform == "darwin":
        return int(round(sh * config.ASPECT)), sh
    h = min(sh, config.MAX_CANVAS_HEIGHT)
    return int(round(h * sw / sh)), h


def open_camera():
    """Find all cameras, then open the saved one (else the configured one, else any).

    Returns ``(camera, previews)`` with a thumbnail per found camera index.
    """
    t0 = time.time()
    previews = cameras.probe(range(config.CAMERA_MAX_INDEX))
    logger.info("Found cameras %s in %.1f s", sorted(previews), time.time() - t0)
    saved = cameras.load_camera_index(config.SETTINGS_FILE)
    first = cameras.choose_index(saved, config.CAMERA_INDEX, list(previews))
    camera = cameras.Camera(threaded=config.CAMERA_THREAD)
    if not camera.open_first(cameras.candidate_order(first, config.CAMERA_INDEX)):
        logger.error("Could not open any camera (tried indices 0-%d)",
                     config.CAMERA_MAX_INDEX - 1)
        print("ERROR: Could not open any camera.", file=sys.stderr)
        sys.exit(1)
    return camera, previews


# --------------------------------------------------------------------------- #
# Scaling + layout helpers
# --------------------------------------------------------------------------- #
def _s(px):
    return int(round(px * config.SCALE))


def crop_to_aspect(img, aspect):
    """Centre-crop an image to the given width/height aspect (no distortion)."""
    h, w = img.shape[:2]
    if w / h > aspect:                       # too wide -> crop the sides
        nw = int(round(h * aspect))
        x0 = (w - nw) // 2
        return img[:, x0:x0 + nw]
    nh = int(round(w / aspect))              # too tall -> crop top/bottom
    y0 = (h - nh) // 2
    return img[y0:y0 + nh, :]


def zoom_view(img, zoom, w, h):
    """The camera picture (already in canvas aspect) zoomed onto a ``w`` x ``h`` canvas (#144).

    ``zoom`` < 1: the whole picture shrinks to the bottom centre (the player stands on
    the floor), the border stays black; > 1: the centre is cut out and enlarged.
    Returns ``(canvas, (x, y, width, height))`` -- the rectangle the picture covers.
    """
    if zoom >= 1.0:
        if zoom > 1.0:
            ih, iw = img.shape[:2]
            cw, ch = int(round(iw / zoom)), int(round(ih / zoom))
            x0, y0 = (iw - cw) // 2, (ih - ch) // 2
            img = img[y0:y0 + ch, x0:x0 + cw]
        return cv2.resize(img, (w, h)), (0, 0, w, h)
    nw, nh = max(1, int(round(w * zoom))), max(1, int(round(h * zoom)))
    x, y = (w - nw) // 2, h - nh
    canvas = np.zeros((h, w, 3), np.uint8)
    canvas[y:y + nh, x:x + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    return canvas, (x, y, nw, nh)


def fit_to_span(img, span, w, h):
    """Zoom so that the green screen's left and right edge are the picture edges (#144).

    ``span`` = ``(x0, x1, y0, y1)`` from ``background.green_span``. The crop keeps the
    canvas aspect, is centred on the screen and never leaves the camera picture.
    """
    ih, iw = img.shape[:2]
    x0, x1, y0, y1 = span
    cw = max(1.0, float(x1 - x0))
    ch = cw * h / w
    if ch > ih:                                   # screen too wide for the aspect
        ch, cw = float(ih), ih * w / h
    cw, ch = min(int(round(cw)), iw), min(int(round(ch)), ih)
    left = int(round((x0 + x1) / 2 - cw / 2))
    top = int(round((y0 + y1) / 2 - ch / 2))
    left, top = min(max(left, 0), iw - cw), min(max(top, 0), ih - ch)
    return cv2.resize(img[top:top + ch, left:left + cw], (w, h)), (0, 0, w, h)


def clip_to_view(mask, view):
    """Nothing outside the camera picture belongs to the player (zoomed out, #144)."""
    x, y, vw, vh = view
    h, w = mask.shape[:2]
    if (x, y, vw, vh) == (0, 0, w, h):
        return mask
    clipped = np.zeros_like(mask)
    clipped[y:y + vh, x:x + vw] = mask[y:y + vh, x:x + vw]
    return clipped


def row_targets(w, h, n, y_frac=0.46, r=None):
    """n evenly spread circles in a horizontal row: list of (cx, cy, r)."""
    r = _s(config.SELECT_RADIUS if r is None else r)
    y = int(h * y_frac)
    return [(int(w * (i + 1) / (n + 1)), y, r) for i in range(n)]


def quit_target(w, h):
    return (int(w * 0.5), int(h * 0.80), _s(40))


def menu_start_target(w, h):
    return (int(w * 0.5), int(h * 0.38), _s(config.CONFIRM_RADIUS))


DEBUG_WINDOW = "debug: Kamera + Stift (Taste d)"
NOT_SAVED_HINT = "Gesicht konnte nicht gespeichert werden"


def initial_state(identifier):
    """Start with the face scan -- unless face identification is unavailable."""
    return STATE_FACE_SCAN if identifier is not None else STATE_MENU


def player_target(w, h):
    """'Spieler wechseln' circle, right of the Start circle."""
    return (int(w * 0.82), int(h * 0.38), _s(55))


MODE_CLASSIC = "classic"
MODE_CHALLENGE = "challenge"
MENU_START, MENU_QUIT, MENU_CHALLENGE, MENU_PLAYER = 0, 1, 2, 3    # order of the dwell targets


def outfit_target(w, h):
    """'Outfit' circle bottom right, below 'Spieler wechseln' (#153); opens the outfit choice."""
    return (int(w * 0.82), int(h * 0.80), _s(55))


def challenge_target(w, h):
    """'Challenge' circle, left of the Start circle (the player circle is on the right)."""
    return (int(w * 0.18), int(h * 0.38), _s(80))


def menu_targets(w, h, with_player):
    """The dwell targets of the start menu, in the order of the MENU_* indices."""
    targets = [menu_start_target(w, h), quit_target(w, h), challenge_target(w, h)]
    if with_player:
        targets.append(player_target(w, h))
    return targets


def new_game(mode, difficulty, sounds):
    """The game for the chosen mode (the start menu chooses it, #33)."""
    if mode == MODE_CHALLENGE:
        return ChallengeGame(config.WIDTH, config.HEIGHT, difficulty, sounds)
    return Game(config.WIDTH, config.HEIGHT, difficulty, sounds)


def face_circle(w, h):
    return (w // 2, int(h * 0.48), _s(config.FACE_SCAN_RADIUS))


def guest_target(w, h):
    """'Als Gast spielen' circle on the face-scan screen (bottom left)."""
    return (int(w * 0.12), int(h * 0.80), _s(45))


def next_camera(available, current):
    """Key k (#153): the next of the cameras found at startup, or None without a second."""
    if len(available) < 2:
        return None
    if current not in available:
        return available[0]
    return available[(available.index(current) + 1) % len(available)]


def fixed_pen():
    """The pen colour named in ``config.PEN_COLOR`` (#153); pink if the name is unknown."""
    return next((c for c in COLORS if c.name == config.PEN_COLOR), COLORS[0])


def reference_still_valid(reference_camera, camera_index):
    """The empty-background reference only fits the camera it was taken with."""
    return reference_camera == camera_index


def _hit(point, target):
    px, py = point
    cx, cy, r = target
    return (px - cx) ** 2 + (py - cy) ** 2 <= r * r


def _in_rect(point, rect):
    x, y, bw, bh = rect
    return x <= point[0] <= x + bw and y <= point[1] <= y + bh


# --------------------------------------------------------------------------- #
# Drawing helpers
# --------------------------------------------------------------------------- #
def _dim(frame, alpha=0.5):
    # same as blending a black overlay, without the full-frame copy (#61)
    cv2.convertScaleAbs(frame, frame, 1 - alpha)


def _draw_ring(frame, center, r, progress, color):
    if progress > 0:
        cv2.ellipse(frame, center, (r, r), -90, 0, int(360 * progress), color,
                    max(3, _s(8)), cv2.LINE_AA)


def _draw_circle_option(frame, target, color, label, active, progress):
    cx, cy, r = target
    cv2.circle(frame, (cx, cy), r, color, max(2, _s(3)), cv2.LINE_AA)
    if active:
        _draw_ring(frame, (cx, cy), r, progress, color)
    draw_text(frame, label, (cx, cy + r + _s(26)), scale=0.75, color=color,
              center=True)


def _draw_pen_marker(frame, point):
    if point is not None:
        cv2.circle(frame, point, _s(10), (255, 255, 255), max(1, _s(2)), cv2.LINE_AA)
        cv2.circle(frame, point, _s(3), (255, 255, 255), -1, cv2.LINE_AA)
    return point is not None


def debug_label(raw, point, bridged):
    """Status line of the debug window: what the tracker found in this frame."""
    if raw is not None:
        return f"Stift ({raw[0]}, {raw[1]}) -> gefiltert ({point[0]}, {point[1]})"
    if bridged and point is not None:
        return f"Aussetzer ueberbrueckt: halte ({point[0]}, {point[1]})"
    return "kein Stift"


def draw_debug_view(clean, mask, raw, point, bridged):
    """Debug window (#148): a copy of the camera picture with the pen position marked.

    Red cross: the tracker's raw measurement; green circle: the filtered point the game
    uses (#146). The colour mask sits small in the top-right corner. ``clean`` is never
    drawn on, it is the picture detection runs on.
    """
    view = clean.copy()
    h, w = view.shape[:2]
    if mask is not None:
        k = config.DEBUG_MASK_SHRINK
        mh, mw = h // k, w // k
        small = cv2.resize(mask, (mw, mh), interpolation=cv2.INTER_AREA)
        view[:mh, w - mw:] = cv2.cvtColor(small, cv2.COLOR_GRAY2BGR)
        cv2.rectangle(view, (w - mw, 0), (w - 1, mh), (200, 200, 200), 1)
    if point is not None:
        cv2.circle(view, point, _s(12), config.DEBUG_POINT_COLOR, 2)
    if raw is not None:
        cv2.drawMarker(view, raw, config.DEBUG_RAW_COLOR, cv2.MARKER_CROSS, _s(20), 2)
    draw_text(view, debug_label(raw, point, bridged), (_s(10), _s(30)), scale=0.6)
    return view

def draw_menu(frame, start_t, quit_t, pen_color, active, progress, point, player_t=None,
              player=None, challenge_t=None, outfit_t=None, outfit_label=None,
              outfit_color=(200, 200, 200), outfit_active=False):
    _dim(frame)
    h, w = frame.shape[:2]
    draw_text(frame, "FRUIT NINJA CV", (w // 2, int(h * 0.16)), scale=1.4,
              color=(180, 0, 255), thickness=3, center=True)
    _draw_circle_option(frame, start_t, pen_color.display, "Start", active == MENU_START,
                        progress)
    _draw_circle_option(frame, quit_t, (200, 200, 200), "Quit", active == MENU_QUIT,
                        progress)
    if challenge_t is not None:
        _draw_circle_option(frame, challenge_t, (0, 215, 255), "Challenge",
                            active == MENU_CHALLENGE, progress)
    if player_t is not None:
        _draw_circle_option(frame, player_t, (200, 200, 200), "Spieler wechseln",
                            active == MENU_PLAYER, progress)
        if player is not None:
            px, py, pr = player_t
            draw_text(frame, face_id.display_name(player), (px, py - pr - _s(22)),
                      scale=0.7, color=(0, 215, 255), center=True)
    if outfit_t is not None:
        _draw_circle_option(frame, outfit_t, outfit_color, f"Outfit: {outfit_label}",
                            outfit_active, progress)
    if not _draw_pen_marker(frame, point):
        qx, qy, qr = quit_t                       # just above the Quit circle, not across it
        draw_text(frame, "Stift nicht erkannt", (qx, qy - qr - _s(14)),
                  scale=0.6, color=(80, 80, 255), center=True)


SWIPE_HINT = "Fruechte mit einem schnellen Wisch zerschneiden"


def draw_difficulty_screen(frame, d_targets, q_target, active, progress, point,
                           color):
    _dim(frame)
    h, w = frame.shape[:2]
    draw_text(frame, "Schwierigkeit waehlen", (w // 2, int(h * 0.20)), scale=1.1,
              center=True)
    draw_text(frame, f"Stift {int(config.DWELL_SECONDS)}s in einen Kreis halten",
              (w // 2, int(h * 0.28)), scale=0.65, center=True)
    for i, t in enumerate(d_targets):
        _draw_circle_option(frame, t, color, LEVELS[i].name, active == i, progress)
    _draw_circle_option(frame, q_target, (200, 200, 200), "Quit",
                        active == len(d_targets), progress)
    draw_text(frame, SWIPE_HINT, (w // 2, int(h * 0.70)), scale=0.65, center=True)
    _draw_pen_marker(frame, point)


def draw_face_scan(frame, circle, box, inside, progress, greeting, guest_t,
                   guest_active, guest_progress, point):
    """Face-scan screen: circle with progress ring, face box, greeting at the end."""
    h, w = frame.shape[:2]
    cx, cy, r = circle
    _dim(frame, 0.35)
    color = (80, 220, 80) if inside else (230, 230, 230)
    cv2.circle(frame, (cx, cy), r, color, max(2, _s(4)), cv2.LINE_AA)
    _draw_ring(frame, (cx, cy), r + _s(10), progress, (0, 215, 255))
    if box is not None:
        x, y, bw, bh = box
        cv2.rectangle(frame, (x, y), (x + bw, y + bh), color, max(1, _s(2)), cv2.LINE_AA)
    if greeting is not None:
        draw_text(frame, f"Hallo, {face_id.display_name(greeting)}!", (w // 2, int(h * 0.12)),
                  scale=1.4, color=(0, 215, 255), thickness=3, center=True)
        return
    draw_text(frame, "Gesicht in den Kreis halten", (w // 2, int(h * 0.10)), scale=1.1,
              center=True)
    hint = "Stillhalten ..." if inside else "Naeher ran und mittig in den Kreis"
    draw_text(frame, hint, (w // 2, int(h * 0.17)), scale=0.65, center=True)
    _draw_circle_option(frame, guest_t, (200, 200, 200), "Als Gast", guest_active,
                        guest_progress)
    _draw_pen_marker(frame, point)


def draw_name_entry(frame, targets, entry, active, progress, point, color, message=None):
    """On-screen keyboard: dwell on a key to type, OK to confirm. ``message``: why the
    typed name was refused (shown in red)."""
    _dim(frame, 0.6)
    h, w = frame.shape[:2]
    draw_text(frame, "Neuer Spieler - Name eingeben", (w // 2, int(h * 0.08)), scale=1.0,
              center=True)
    draw_text(frame, f"{entry.text}_", (w // 2, int(h * 0.19)), scale=1.3,
              color=(0, 215, 255), thickness=3, center=True)
    draw_text(frame, f"Stift {config.KEYBOARD_DWELL_SECONDS:g}s auf eine Taste halten  -  "
              f"leer lassen = Spieler-Nummer", (w // 2, int(h * 0.27)), scale=0.55, center=True)
    if message:
        draw_text(frame, message, (w // 2, int(h * 0.32)), scale=0.7, color=(80, 80, 255),
                  center=True)
    for i, (cx, cy, r) in enumerate(targets):
        key = keyboard.KEYS[i]
        on = i == active
        cv2.circle(frame, (cx, cy), r, color if on else (200, 200, 200),
                   max(1, _s(2)), cv2.LINE_AA)
        if on:
            _draw_ring(frame, (cx, cy), r, progress, color)
        label = face_id.display_name(key) if len(key) == 1 else key
        draw_text(frame, label, (cx, cy), scale=0.6 if len(key) == 1 else 0.45,
                  center=True)
    _draw_pen_marker(frame, point)


def draw_mask_inset(frame, mask):
    iw, ih = _s(192), _s(108)
    small = cv2.cvtColor(cv2.resize(mask, (iw, ih)), cv2.COLOR_GRAY2BGR)
    h, w = frame.shape[:2]
    x0, y0 = w - iw - _s(10), _s(10)
    frame[y0:y0 + ih, x0:x0 + iw] = small
    cv2.rectangle(frame, (x0, y0), (x0 + iw, y0 + ih), (255, 255, 255), 1)
    draw_text(frame, "Maske", (x0 + _s(4), y0 + ih - _s(8)), scale=0.5)


def draw_no_camera():
    """Black screen with a notice while no camera is left (#69)."""
    canvas = np.zeros((config.HEIGHT, config.WIDTH, 3), np.uint8)
    draw_text(canvas, "Kamera nicht verfuegbar - neuer Versuch ...",
              (config.WIDTH // 2, config.HEIGHT // 2), scale=0.9, center=True)
    draw_text(canvas, "Taste q: Beenden", (config.WIDTH // 2, int(config.HEIGHT * 0.58)),
              scale=0.6, color=(200, 200, 200), center=True)
    return canvas


GAME_OVER_LABELS = ["Neustart", "Startmenue", "Quit"]


def draw_game_over(frame, game, scores, rank, targets, active, progress, point,
                   color, player, saved=True):
    _dim(frame, 0.55)
    h, w = frame.shape[:2]
    draw_text(frame, game.title, (w // 2, int(h * 0.16)), scale=1.6,
              color=(80, 80, 255), thickness=3, center=True)
    draw_text(frame, f"{face_id.display_name(player)}:  {game.result_text()}",
              (w // 2, int(h * 0.26)), scale=1.0, center=True)
    if rank is not None:
        draw_text(frame, f"NEUER HIGHSCORE  (#{rank})!", (w // 2, int(h * 0.33)),
                  scale=0.75, color=(0, 215, 255), center=True)
    draw_text(frame, f"Leaderboard - {game.board_name}",
              (w // 2, int(h * 0.42)), scale=0.7, center=True)
    if not saved:                    # honest storage status (#41, CR-07)
        draw_text(frame, "Highscore konnte nicht gespeichert werden", (w // 2, int(h * 0.37)),
                  scale=0.55, color=(80, 80, 255), center=True)
    for i in range(3):
        if i < len(scores):
            line = f"{i + 1}.  {face_id.display_name(scores[i]['name'])}  {scores[i]['score']}"
        else:
            line = f"{i + 1}.  -"
        draw_text(frame, line, (w // 2, int(h * 0.47) + _s(26) * i),
                  scale=0.65, center=True)
    for i, t in enumerate(targets):
        _draw_circle_option(frame, t, color, GAME_OVER_LABELS[i], active == i,
                            progress)
    _draw_pen_marker(frame, point)


# --------------------------------------------------------------------------- #
# Main loop
# --------------------------------------------------------------------------- #
def main():
    log_path = setup_logging()
    logger.info("Starting Fruit Ninja CV (logfile: %s)", log_path)

    sw, sh = detect_screen_size()
    config.WIDTH, config.HEIGHT = canvas_size(sw, sh)
    config.SCALE = config.HEIGHT / config.REF_HEIGHT
    logger.info("Screen %dx%d -> canvas %dx%d, scale %.2f", sw, sh,
                config.WIDTH, config.HEIGHT, config.SCALE)

    cap = None
    try:
        cap, previews = open_camera()
        sounds = SoundPlayer()
        identifier = face_id.create_identifier()
        _run_game_loop(cap, sounds, previews, identifier)
    except SystemExit:
        raise
    except Exception:
        logger.exception("Unhandled error -- see the logfile for the traceback")
        raise
    finally:
        if cap is not None:
            cap.release()
        cv2.destroyAllWindows()
        logger.info("Shut down cleanly")


def draw_perf_overlay(frame, lines):
    """Frame-time statistics (key 'p') in the top-right corner (#42, PERF-06)."""
    if not lines:
        lines = ["Messung laeuft ..."]
    x = config.WIDTH - _s(330)
    for i, line in enumerate(lines[:12]):
        draw_text(frame, line, (x, _s(28) + i * _s(22)), scale=0.45)


class Frame:
    """What one pass of the loop knows about the current camera picture (#73, CR-23).

    ``frame`` is what is drawn on and finally shown; ``clean`` is the untouched camera
    picture -- detection always runs on ``clean``, never on ``frame``.
    """

    def __init__(self, dt, now):
        self.dt = dt                  # real seconds since the previous frame
        self.now = now                # time.monotonic() right after the frame was read
        self.frame = None
        self.clean = None
        self.point = None             # pen tip (smoothed, held over short dropouts), or None
        self.raw_point = None         # the tracker's own measurement in this frame
        self.pen_mask = None
        self.face_box = None
        self.face_checked = False     # a face detection already ran this frame (even if empty)
        self.scan_result = None       # (name, score, box, crop) on the face-scan screen
        self.saber_hands = {}         # gloves the suit draws in THIS frame, never older (#46)
        self.view = (0, 0, config.WIDTH, config.HEIGHT)   # camera picture on the canvas (#144)
        self.pose_hands = False       # saber_hands come from the pose, no glove drawn (#133)
        self.body_pose = None
        self.quit_requested = False


_RETRY, _STOP = object(), object()    # outcomes of reading a camera frame that failed


class GameLoop:
    """The game loop and everything it remembers between frames (#73, CR-23).

    ``run()`` does one pass per camera frame: read the picture, find the pen, cut the player
    out and dress them, let the current screen update and draw, then the lightsaber, the
    display and the keys. Each screen (face scan, name entry, menu, difficulty, play, game
    over) is one ``_<name>_screen`` method; ``self.state`` says which one is current.
    """

    SCREENS = {                          # state -> the method that updates and draws it
        STATE_FACE_SCAN: "_face_scan_screen",
        STATE_NAME_ENTRY: "_name_entry_screen",
        STATE_MENU: "_menu_screen",
        STATE_DIFFICULTY: "_difficulty_screen",
        STATE_PLAY: "_play_screen",
        STATE_GAME_OVER: "_game_over_screen",
    }

    def __init__(self, cap, sounds, previews=None, identifier=None, worker=None):
        self.cap = cap
        self.worker = worker                 # latest-only inference worker, or None
        self.sounds = sounds
        self.identifier = identifier
        self.tracker = MarkerTracker(point_mode=config.PEN_POINT)   # tip = lightsaber tip, cuts
        self.pen_filter = PenFilter(config.WIDTH)   # smooths the point, bridges dropouts (#146)
        self.blade = Blade()
        self.motion = StrokeTracker(config.WIDTH)    # timestamped pen track for direction cuts
        self.play_mode = MODE_CLASSIC                # chosen in the start menu
        self.dwell = DwellTracker(config.DWELL_SECONDS)
        self.game = None
        self.difficulty = None
        self.pen_color = fixed_pen()     # no colour choice in the menu (#153)
        self.tracker.set_color(self.pen_color)
        self.hint_text, self.hint_until = None, 0.0   # short on-screen notice
        self.scores, self.rank = [], None
        self.score_saved = True
        self.player = face_id.GUEST
        self.faces_dir = os.path.join(face_id.BASE_DIR, config.FACES_DIR)
        self.scanner = face_id.FaceScanner()
        self.greet_until = None          # set once the player is decided (greeting shown)
        self.new_crops = []              # face crops of a new player until the name is typed
        self.entry = keyboard.NameEntry()
        self.key_dwell = DwellTracker(config.KEYBOARD_DWELL_SECONDS)
        self.typed_key = None            # key from the physical keyboard (name entry)
        self.show_mask = False
        self.cameras = sorted(previews or {}) or [cap.index]   # found at startup; key k (#153)
        self.frame_failures = 0
        self.next_reopen, self.no_camera_since = 0.0, None   # while no camera is left (#69)
        self.name_message, self.name_message_until = None, 0.0   # why a name was refused (#70)
        self.click = None                # last mouse click (x, y) not handled yet
        self.stats = perf.FrameStats(interval=config.PERF_LOG_INTERVAL, csv_path=config.PERF_CSV)
        self.show_perf = False

        self.state = initial_state(identifier)
        self._open_window()

        # Space background: load the backdrop. The reference is NOT captured
        # automatically -- the player stands in frame to use the menu, so an auto
        # capture would bake their silhouette into the background. They press 'b'
        # (then step out during the countdown) to grab a clean empty background.
        self.space_img = background.load_space((config.WIDTH, config.HEIGHT))
        self.suit_renderer = SuitRenderer() if config.SUIT_ENABLED else None
        self.face_skips = 0
        self.face_source = None
        self.pose_tracker = ((pose_tracking.PoseTracker(AsyncPoseInfer(worker)) if worker else
                              pose_tracking.create_tracker()) if config.SUIT_ENABLED else None)
        self.saber = lightsaber.SaberTracker()
        self.reference = None
        self.reference_camera = None     # camera the reference was taken with
        self.bg_capture_at = None
        self.bg_mode = config.BG_MODE    # fixed, no menu choice (#153)
        logger.info("Background mode: %s", self.bg_mode)
        self.suit_on = not config.SUIT_HELMET_ONLY   # False: helmet only (#131, fixed #153)
        self.outfit_id = outfits.normalize(cameras.load_outfit(config.SETTINGS_FILE))
        self.outfit_open = False
        self.outfit_renderer = outfits.OutfitRenderer()
        self.matching_world,self.chef_extras=cameras.load_outfit_options(config.SETTINGS_FILE)
        logger.info("Suit: %s", "on" if self.suit_on else "helmet only")
        self.auto_zoom = config.ZOOM_GREEN_AUTO   # greenscreen edges set the zoom; key z (#153)
        self.green_span = None           # (camera, span): greenscreen edges set the zoom (#144)
        self.green_measured_at = None
        logger.info("Greenscreen zoom: %s", "on" if self.auto_zoom else "off")
        # YOLO loads on first use. In async mode the worker owns both loading and
        # inference; until a fresh result is ready the camera view stays usable.
        self.yolo = ((AsyncSegmenter(worker) if worker else yolo_seg.LazySegmenter())
                     if config.YOLO_ENABLED else None)
        self.mode_session = 0            # +1 on every background mode change (YOLO cache source)

        self.last_frame_t = time.monotonic()

    def _open_window(self):
        cv2.namedWindow(config.WINDOW_NAME, cv2.WINDOW_NORMAL)
        if config.FULLSCREEN:
            cv2.setWindowProperty(config.WINDOW_NAME, cv2.WND_PROP_FULLSCREEN,
                                  cv2.WINDOW_FULLSCREEN)
            try:
                cv2.setWindowProperty(config.WINDOW_NAME, cv2.WND_PROP_ASPECT_RATIO,
                                      cv2.WINDOW_FREERATIO)
            except Exception:
                logger.warning("WND_PROP_ASPECT_RATIO not supported", exc_info=True)
        cv2.setMouseCallback(config.WINDOW_NAME, self._on_mouse)

    def _on_mouse(self, event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            self.click = (x, y)

    # -- the loop ---------------------------------------------------------------------
    def run(self):
        while True:
            self.stats.start_frame()
            f = self._next_frame()
            if f is _STOP:
                break
            if f is _RETRY:
                continue
            f.outfit_id = self.outfit_id  # one consistent outfit for this whole frame
            self._find_pen_and_face(f)
            self._cut_out_player(f)
            self._draw_outfit_head(f)
            self._run_screen(f)
            self._draw_status_text(f)
            self._draw_debug_view(f)
            self._draw_saber(f)
            key = self._show(f)
            if self._handle_key(f, key):
                break

    def _next_frame(self):
        """The next camera picture as a ``Frame`` (cropped, scaled, mirrored), or
        ``_RETRY`` / ``_STOP`` when there is none."""
        with self.stats.stage("read"):
            ok, image = self.cap.read()
        if not ok:
            return self._read_failed()
        self.frame_failures = 0
        now = time.monotonic()
        dt, self.last_frame_t = now - self.last_frame_t, now   # real time since the last frame
        f = Frame(dt, now)
        with self.stats.stage("prep"):
            image = crop_to_aspect(image, config.WIDTH / config.HEIGHT)
            span = self._green_span(image, now)
            if span is not None:                 # greenscreen: its edges are the picture edges
                image, f.view = fit_to_span(image, span, config.WIDTH, config.HEIGHT)
            else:
                image, f.view = zoom_view(image, 1.0, config.WIDTH, config.HEIGHT)
            if config.MIRROR:
                image = cv2.flip(image, 1)       # the view is centred: mirroring keeps it
            f.frame = image
            f.clean = image.copy()
            if f.view != (0, 0, config.WIDTH, config.HEIGHT) and self.space_img is not None:
                f.frame = clip_to_view(np.full(image.shape[:2], 255, np.uint8), f.view)
                f.frame = np.where(f.frame[:, :, None] > 0, image, self.space_img)
        return f

    def _green_span(self, image, now):
        """The green screen's edges for the zoom, measured only outside play (#144).

        Measured every ``ZOOM_GREEN_INTERVAL`` s; a new span is taken only when an
        edge moved by ``ZOOM_GREEN_TOLERANCE`` of the width, so the picture stays still.
        """
        if self.bg_mode != background.MODE_GREENSCREEN or not self.auto_zoom:
            return None
        key = (self.cap.index, image.shape[:2])
        if self.green_span is not None and self.green_span[0] != key:
            self.green_span = None               # other camera: measure again
        due = (self.green_measured_at is None
               or now - self.green_measured_at >= config.ZOOM_GREEN_INTERVAL)
        if self.state != STATE_PLAY and (self.green_span is None or due):
            self.green_measured_at = now
            span = background.green_span(image)
            if span is not None:
                old = None if self.green_span is None else self.green_span[1]
                limit = config.ZOOM_GREEN_TOLERANCE * image.shape[1]
                if old is None or abs(span[0] - old[0]) > limit or abs(span[1] - old[1]) > limit:
                    self.green_span = (key, span)
                    self.mode_session += 1       # new geometry: pose/YOLO caches do not fit
                    logger.info("Greenscreen zoom: screen from x=%d to x=%d of %d",
                                span[0], span[1], image.shape[1])
        return None if self.green_span is None else self.green_span[1]

    def _read_failed(self):
        self.stats.count("read_fail")
        self.frame_failures += 1
        if not self.cap.is_open:
            # No camera at all (a switch and its rollback failed): try to open one again
            # at intervals instead of counting failed reads up to the abort (#69).
            now = time.monotonic()
            if self.no_camera_since is None:
                self.no_camera_since = now
                logger.warning("No camera -- trying to open one every %.1f s",
                               config.CAMERA_REOPEN_INTERVAL)
            if now >= self.next_reopen:
                self.next_reopen = now + config.CAMERA_REOPEN_INTERVAL
                if self.cap.reopen():
                    logger.info("Camera is back (index %s)", self.cap.index)
                    self.no_camera_since, self.frame_failures = None, 0
                    return _RETRY
            if now - self.no_camera_since >= config.CAMERA_LOST_TIMEOUT:
                logger.error("No camera for %.0f s -- aborting", now - self.no_camera_since)
                print("ERROR: Lost camera feed.", file=sys.stderr)
                return _STOP
            cv2.imshow(config.WINDOW_NAME, draw_no_camera())
            if cv2.waitKey(100) & 0xFF == ord("q"):
                return _STOP
            return _RETRY
        if self.frame_failures >= config.MAX_FRAME_FAILURES:
            logger.error("Lost camera after %d consecutive failed reads -- aborting",
                         self.frame_failures)
            print("ERROR: Lost camera feed.", file=sys.stderr)
            return _STOP
        cv2.waitKey(10)
        return _RETRY

    # -- perception ------------------------------------------------------------------------
    def _find_pen_and_face(self, f):
        # perception first: one pen measurement per frame, used by suit, game and
        # drawing alike -- no stale mask from the previous frame (#41, CR-06)
        with self.stats.stage("track"):
            f.raw_point = self.tracker.track(f.clean)
        f.point = self.pen_filter(f.raw_point, f.now)
        f.pen_mask = self.tracker.pen_mask   # only the pen, not other objects of its colour
        # One face detection per frame, shared by suit, saber and the player scan
        # (#42, PERF-05). In FACE_SCAN the scan's own detection (with recognition)
        # is the one; otherwise a cheap detection runs at most once, on demand.
        if self.state == STATE_FACE_SCAN and self.identifier is not None:
            with self.stats.stage("face"):
                f.scan_result = self.identifier.scan(f.clean)
            f.face_box, f.face_checked = f.scan_result[2], True

    def _cut_out_player(self, f):
        """Space background: capture the reference, then cut the player out and dress them."""
        if self.bg_capture_at is not None and time.monotonic() >= self.bg_capture_at:
            self.reference = f.clean.copy()
            self.reference_camera = self.cap.index
            self.bg_capture_at = None
            logger.info("Captured background reference for space compositing")
        if self.reference is not None and not reference_still_valid(self.reference_camera,
                                                                    self.cap.index):
            self.reference = None
            logger.info("Camera changed -- space background off until 'b' is pressed again")
        if (config.BG_ENABLED and self.space_img is not None
                and self.bg_mode != background.MODE_OFF):
            mask = self._player_mask(f)
            if mask is not None:
                with self.stats.stage("composite"):
                    world=(outfits.world_image(self.outfit_id,config.WIDTH,config.HEIGHT)
                           if self.matching_world else None)
                    f.frame = background.composite_space(
                        f.frame, mask, self.space_img if world is None else world,
                        feather=1.5 if config.SUIT_ENABLED else 0.)
                if config.SUIT_ENABLED:
                    self._dress_player(f, mask)
        if self.outfit_id != 'astronaut' and f.pen_mask is not None:
            cv2.copyTo(f.clean,f.pen_mask,f.frame)

    def _player_mask(self, f):
        t_stage = time.perf_counter()
        mask = None
        if self.bg_mode == background.MODE_GREENSCREEN:
            mask = background.greenscreen_mask(f.clean, scale=config.GREEN_SCALE)
        elif self.bg_mode == background.MODE_YOLO and self.yolo is not None:
            self.yolo.request()                       # first use: start loading
            segmenter = self.yolo if self.worker else self.yolo.get()
            if segmenter is not None:
                # person mask, no green screen needed; the cache is bound to the
                # current camera and mode session (#41, CR-10)
                if self.worker:
                    mask = segmenter.segment(f.clean, source=(self.cap.index, self.mode_session),
                                             captured_at=f.now)
                else:
                    mask = segmenter.segment(f.clean, source=(self.cap.index, self.mode_session))
                if segmenter.last_inference_seconds is not None:
                    self.stats.add("yolo_infer", segmenter.last_inference_seconds)
                self.stats.maximum("mask_age_ms", segmenter.mask_age * 1000.0)
                if segmenter.failed:
                    self.yolo.mark_failed()           # off until chosen again (CR-09)
        elif self.bg_mode == background.MODE_NORMAL and self.reference is not None:
            mask = background.foreground_mask(f.clean, self.reference)
        if mask is not None:
            mask = clip_to_view(mask, f.view)
        self.stats.add("segment", time.perf_counter() - t_stage)
        return mask

    def _dress_player(self, f, mask):
        if self.outfit_id == 'none':
            return
        # the whole body becomes the suit; only the pen stays visible
        now_s = time.monotonic()
        source = (self.cap.index, self.mode_session)
        with self.stats.stage("pose"):
            # contour searched once; pose and suit reuse it (#57)
            body = pose_tracking.find_player(mask)
            body_pose = self.pose_tracker.update(f.clean, mask, now=now_s, source=source,
                                                 captured_at=f.now, player=body)
            if self.pose_tracker._last_verified is not None:
                self.stats.maximum("pose_age_ms",
                                   max(0.0, now_s - self.pose_tracker._last_verified) * 1000.0)
            cost = getattr(self.pose_tracker.infer, "last_inference_seconds", None)
            if cost is not None:
                self.stats.add("pose_infer", cost)
        self._detect_face_for_suit(f, body_pose)
        f.body_pose = body_pose
        if self.outfit_id != 'astronaut':
            self.suit_renderer.last_parts = []
        if self.outfit_id == 'astronaut':
            with self.stats.stage("suit"):
                f.frame = suit.dress(f.frame, mask, f.face_box, f.pen_mask, now_s,
                                    original=f.clean, pose=body_pose,
                                    renderer=self.suit_renderer, source=source, player=body,
                                    stats=self.stats, helmet_only=not self.suit_on)
        if f.face_box is None and self.suit_renderer.head is not None:
            f.face_box = self.suit_renderer.head[0]   # keeps the face out of the hand search
        # the saber hilt attaches to these gloves (pose socket, no extra inference)
        # without a drawn glove (helmet only) the palm comes from the pose (#133)
        f.saber_hands = lightsaber.glove_grips(self.suit_renderer.last_parts)
        if not f.saber_hands:
            f.saber_hands = lightsaber.pose_grips(body_pose)
            f.pose_hands = bool(f.saber_hands)

    def _draw_outfit_head(self, f):
        if self.outfit_id not in ('knight','chef'):
            return
        self._detect_face_for_suit(f, f.body_pose)
        with self.stats.stage('outfit'):
            self.outfit_renderer.draw_head(f.frame,f.clean,self.outfit_id,f.face_box,
                f.body_pose,now=f.now,source=(self.cap.index,self.mode_session),keep=f.pen_mask,
                extras=self.chef_extras)
        if self.outfit_renderer.tracker is not None and self.outfit_renderer.tracker.head is not None:
            f.face_box = self.outfit_renderer.tracker.head[0]
        if self.outfit_renderer.missing:
            draw_text(f.frame,'Outfit-Grafik fehlt',(20,180),scale=.6,color=(80,80,255))

    def _detect_face_for_suit(self, f, pose):
        """Bound YuNet calls even when eyes/head disappear (#115).

        Fresh pose points move the helmet between detections. No cached image or
        old detection is submitted as a new measurement. Missing tracking must not
        turn an expensive fallback into an unbounded per-frame search.
        """
        every = max(1, int(config.FACE_DETECT_EVERY))
        source = (self.cap.index, self.mode_session, f.clean.shape)
        changed = source != self.face_source
        if changed:
            self.face_source = source
            self.face_skips = every - 1  # acquire immediately from a new source
        if f.face_checked or self.identifier is None:
            if f.face_checked:
                self.face_skips = 0
                self.stats.count("face_suit_shared")
            return
        self.stats.count("face_suit_frames")
        eyes = pose is not None and pose.valid(2) and pose.valid(5)
        head = not changed and self.suit_renderer is not None and self.suit_renderer.head is not None
        if not eyes:
            self.stats.count("face_eyes_invalid")
        if not head:
            self.stats.count("face_head_missing")
        if self.face_skips < every - 1:
            self.face_skips += 1
            self.stats.count("face_suit_skipped")
        else:
            reason = "no_head" if not head else "eyes_invalid" if not eyes else "periodic"
            self.stats.count("face_due_" + reason)
            with self.stats.stage("face"):
                f.face_box = self.identifier.largest_face_box(f.clean,
                                                              config.SUIT_FACE_DETECT_WIDTH)
            self.face_skips = 0
        f.face_checked = True

    # -- screens ---------------------------------------------------------------------------
    def _run_screen(self, f):
        t_stage = time.perf_counter()
        name = self.SCREENS.get(self.state)
        if name is not None:
            getattr(self, name)(f)
        self.stats.add("screen", time.perf_counter() - t_stage)

    def _menu_screen(self, f):
        w, h = config.WIDTH, config.HEIGHT
        start_t, quit_t = menu_start_target(w, h), quit_target(w, h)
        if self.outfit_open:
            self._outfit_screen(f)
            return
        self._menu_clicks()
        if self.outfit_open:
            self._outfit_screen(f)
            return

        player_t = player_target(w, h) if self.identifier else None
        challenge_t = challenge_target(w, h)
        targets = menu_targets(w, h, self.identifier is not None)
        outfit_t = outfit_target(w, h)
        targets.append(outfit_t)                  # always the last target
        active, progress, confirmed = self.dwell.update(f.point, targets)
        outfit = outfits.CATALOG[self.outfit_id]
        draw_menu(f.frame, start_t, quit_t, self.pen_color,
                  None if active == len(targets) - 1 else active, progress, f.point,
                  player_t, self.player if self.identifier else None, challenge_t=challenge_t,
                  outfit_t=outfit_t, outfit_label=outfit.label, outfit_color=outfit.color,
                  outfit_active=active == len(targets) - 1)
        if self.hint_text and time.time() < self.hint_until:
            draw_text(f.frame, self.hint_text, (config.WIDTH // 2, int(config.HEIGHT * 0.68)),
                      scale=0.6, color=(80, 80, 255), center=True)
        if confirmed == len(targets)-1:
            self.outfit_open = True
            self.dwell.reset(require_exit=True)
        else:
            self._menu_confirmed(f, confirmed)

    def _outfit_screen(self, f):
        h,w=f.frame.shape[:2]
        targets=outfits.targets(w,h)
        active,progress,confirmed=self.dwell.update(f.point,targets)
        if self.click is not None:
            confirmed=next((i for i,t in enumerate(targets) if _hit(self.click,t)),None)
            self.click=None
        if confirmed is not None:
            if confirmed == 4:
                self.outfit_open=False
            elif confirmed in (5,6):
                if confirmed==5:self.matching_world=not self.matching_world
                else:self.chef_extras=not self.chef_extras
                cameras.save_outfit_options(config.SETTINGS_FILE,self.matching_world,self.chef_extras)
                logger.info('Outfit world=%s chef extras=%s',self.matching_world,self.chef_extras)
            else:
                self._set_outfit(tuple(outfits.CATALOG)[confirmed])
            self.dwell.reset(require_exit=True)
        outfits.draw_panel(f.frame,self.outfit_id,active,progress,
                           matching_world=self.matching_world,extras=self.chef_extras)
        if self.matching_world and (self.bg_mode==background.MODE_OFF or
                (self.bg_mode==background.MODE_NORMAL and self.reference is None)):
            draw_text(f.frame,'Welt im Livebild: Hintergrund auf Greenscreen oder YOLO stellen',
                      (w//2,round(h*.37)),scale=.48,center=True)

    def _set_outfit(self, kind):
        self.outfit_id=outfits.normalize(kind)
        self.outfit_renderer.reset()
        if self.suit_renderer is not None:
            self.suit_renderer.reset()
        self.saber._reset()
        cameras.save_outfit(config.SETTINGS_FILE,self.outfit_id)
        logger.info('Outfit selected: %s',self.outfit_id)

    def _menu_clicks(self):
        """A mouse click in the menu: only the outfit circle is clickable (#152, #153)."""
        w, h = config.WIDTH, config.HEIGHT
        if self.click is not None and _hit(self.click, outfit_target(w, h)):
            self.outfit_open = True
            self.dwell.reset(require_exit=True)
        self.click = None

    def _switch_camera(self):
        """Key k (#153): the next camera found at startup, remembered for the next start."""
        index = next_camera(self.cameras, self.cap.index)
        if index is None:
            return
        if self.cap.switch(index):
            cameras.save_camera_index(config.SETTINGS_FILE, index)
            self.scanner.reset()                  # a running face scan starts again
            logger.info("Camera switched to %d (key k)", index)
        else:
            logger.warning("Camera %d could not be opened (key k)", index)

    def _menu_confirmed(self, f, confirmed):
        if confirmed == MENU_START:
            self.play_mode = MODE_CLASSIC
            logger.info("Start (colour %s, player %s)", self.pen_color.name, self.player)
            self.dwell.reset(require_exit=True)
            self.state = STATE_DIFFICULTY
        elif confirmed == MENU_CHALLENGE:
            self.play_mode = MODE_CHALLENGE
            logger.info("Start challenge (colour %s, player %s)", self.pen_color.name,
                        self.player)
            self.dwell.reset(require_exit=True)
            self.state = STATE_DIFFICULTY
        elif confirmed == MENU_QUIT:
            f.quit_requested = True
        elif confirmed == MENU_PLAYER:            # Spieler wechseln
            logger.info("Switch player")
            self.dwell.reset(require_exit=True)
            self.scanner.reset()
            self.greet_until = None
            self.state = STATE_FACE_SCAN

    def _face_scan_screen(self, f):
        w, h = config.WIDTH, config.HEIGHT
        circle = face_circle(w, h)
        guest_t = guest_target(w, h)
        self.click = None                         # nothing to click here (#153)
        name, score, box, crop = f.scan_result    # detected once at the top of the frame
        inside = face_id.face_in_circle(box, circle)
        g_active, g_progress, g_confirmed = self.dwell.update(f.point, [guest_t])
        if self.greet_until is None:
            self._face_scan_result(inside, name, crop, g_confirmed)
        if self.state == STATE_FACE_SCAN:
            draw_face_scan(f.frame, circle, box, inside, self.scanner.progress,
                           self.player if self.greet_until is not None else None, guest_t,
                           g_active == 0, g_progress, f.point)
            if self.greet_until is not None and time.time() >= self.greet_until:
                self.dwell.reset(require_exit=True)
                self.state = STATE_MENU

    def _face_scan_result(self, inside, name, crop, g_confirmed):
        result = self.scanner.update(inside, name, crop)
        if g_confirmed is not None:
            result = ("known", face_id.GUEST)
        if result is not None and result[0] == "known":
            self.player = result[1]
            self.greet_until = time.time() + config.FACE_GREETING_SECONDS
            logger.info("Player recognised: %s", self.player)
        elif result is not None:
            self.new_crops = result[1]
            self.entry = keyboard.NameEntry()
            self.name_message, self.name_message_until = None, 0.0
            self.key_dwell.reset(require_exit=True)
            self.typed_key = None
            logger.info("New face recorded (%d crops) -- asking for the name",
                        len(self.new_crops))
            self.state = STATE_NAME_ENTRY

    def _name_entry_screen(self, f):
        k_targets = keyboard.layout(config.WIDTH, config.HEIGHT)
        active, progress, confirmed = self.key_dwell.update(f.point, k_targets)
        pressed = self.typed_key
        self.typed_key = None
        if confirmed is not None:
            pressed = keyboard.KEYS[confirmed]
            self.key_dwell.reset()                # hold again to repeat the same key
        name_confirmed = pressed is not None and self.entry.press(pressed)
        if name_confirmed:
            problem = face_id.name_problem(self.entry.result(), self.identifier.persons)
            if problem:                           # "Gast" or taken: stay here and say why (#70)
                logger.info("Name %r refused: %s", self.entry.result(), problem)
                self.name_message, self.name_message_until = problem, time.time() + 3.0
                name_confirmed = False
        if name_confirmed:
            self._enroll_player()
        else:
            draw_name_entry(f.frame, k_targets, self.entry, active, progress, f.point,
                            self.pen_color.display,
                            self.name_message if time.time() < self.name_message_until else None)

    def _enroll_player(self):
        self.player = self.entry.result() or face_id.default_player_name(self.identifier.persons)
        enrolled = self.identifier.enroll(self.faces_dir, self.player, self.new_crops)
        if enrolled.saved < enrolled.added:       # e.g. folder not writable (#65)
            self.hint_text, self.hint_until = NOT_SAVED_HINT, time.time() + 4.0
        self.new_crops = []
        self.scanner.reset()
        self.greet_until = time.time() + config.FACE_GREETING_SECONDS
        self.state = STATE_FACE_SCAN              # shows the greeting, then the menu

    def _difficulty_screen(self, f):
        d_targets = row_targets(config.WIDTH, config.HEIGHT, len(LEVELS))
        q_target = quit_target(config.WIDTH, config.HEIGHT)
        active, progress, confirmed = self.dwell.update(f.point, d_targets + [q_target])
        draw_difficulty_screen(f.frame, d_targets, q_target, active, progress, f.point,
                               self.pen_color.display)
        if confirmed is None:
            return
        if confirmed == len(d_targets):
            f.quit_requested = True
            return
        self.difficulty = LEVELS[confirmed]
        self.game = new_game(self.play_mode, self.difficulty, self.sounds)
        self.sounds.play("combo")
        logger.info("Difficulty selected: %s (%s)", self.difficulty.name, self.play_mode)
        self.blade.reset()
        self.motion.reset()
        self.dwell.reset(require_exit=True)
        self.state = STATE_PLAY

    def _play_screen(self, f):
        game = self.game
        self.blade.add(f.point)
        self.motion.add(f.point, f.now)           # f.now: time right after the frame was read
        game.tick_powerups(f.now)
        game.update(self.blade, f.dt, self.motion)    # seconds, not frames (#42, PERF-01)
        game.draw(f.frame)
        trail = (outfits.CATALOG[self.outfit_id].color if self.outfit_id in ('knight','chef')
                 else config.SABER_COLOR)
        self.blade.draw(f.frame, trail if config.SABER_ENABLED and self.outfit_id!='none' else None)
        game.draw_hud(f.frame)
        game.draw_combo(f.frame)
        game.draw_feedback(f.frame)
        if game.game_over:
            result = highscore.add_entry(config.HIGHSCORE_FILE, game.board_name,
                                         game.score, self.player)
            self.scores, self.rank, self.score_saved = result.board, result.rank, result.saved
            self.sounds.play("over")
            logger.info("Game over -- %s, %s scored %d (rank: %s)",
                        game.board_name, self.player, game.score, self.rank)
            self.dwell.reset(require_exit=True)
            self.state = STATE_GAME_OVER

    def _game_over_screen(self, f):
        game = self.game
        targets = row_targets(config.WIDTH, config.HEIGHT, 3, y_frac=0.80, r=50)
        active, progress, confirmed = self.dwell.update(f.point, targets)
        game.draw(f.frame)
        game.draw_hud(f.frame)
        draw_game_over(f.frame, game, self.scores, self.rank, targets, active, progress,
                       f.point, self.pen_color.display, self.player, self.score_saved)
        if confirmed == 0:                        # Neustart
            logger.info("Restart requested (%s)", game.board_name)
            game.reset()
            self.blade.reset()
            self.motion.reset()
            self.rank = None
            self.dwell.reset(require_exit=True)
            self.state = STATE_PLAY
        elif confirmed == 1:                      # Startmenue
            logger.info("Back to start menu")
            self.rank = None
            self.dwell.reset(require_exit=True)
            self.state = STATE_MENU
        elif confirmed == 2:                      # Quit
            f.quit_requested = True

    # -- on top of every screen -------------------------------------------------------------
    def _draw_status_text(self, f):
        w, h = config.WIDTH, config.HEIGHT
        if self.bg_capture_at is not None:
            secs = max(0, int(self.bg_capture_at - time.monotonic()) + 1)
            draw_text(f.frame, f"Aus dem Bild gehen: {secs}", (w // 2, int(h * 0.12)),
                      scale=1.0, center=True)
        elif (config.BG_ENABLED and self.space_img is not None and self.reference is None
              and self.bg_mode == background.MODE_NORMAL    # greenscreen needs no reference
              and self.state != STATE_NAME_ENTRY):          # there 'b' types a letter
            draw_text(f.frame, "Taste b: Weltall-Hintergrund", (w // 2, int(h * 0.96)),
                      scale=0.5, center=True)
        elif self.bg_mode == background.MODE_YOLO and (self.yolo is None
                                                       or self.yolo.get() is None):
            loading = self.yolo is not None and self.yolo.state in (self.yolo.IDLE,
                                                                    self.yolo.LOADING)
            draw_text(f.frame, "YOLO-Modell wird geladen ..." if loading
                      else "YOLO-Modell nicht verfuegbar", (w // 2, int(h * 0.96)), scale=0.5,
                      color=(200, 200, 200) if loading else (80, 80, 255), center=True)

    def _draw_debug_view(self, f):
        if self.show_mask:
            cv2.imshow(DEBUG_WINDOW, draw_debug_view(f.clean, self.tracker.last_mask, f.raw_point,
                                                     f.point, self.pen_filter.bridged))

    def _draw_saber(self, f):
        """The pen as a lightsaber, on every screen (drawn last, like a cursor)."""
        kind = getattr(f,'outfit_id',self.outfit_id)
        if not config.SABER_ENABLED or kind == 'none':
            return
        # tip = pen point (the only thing that cuts); the hilt sits on the glove the
        # suit drew from the pose (#46), otherwise on the hand found by skin colour --
        # the skin mask is then computed only when needed; the face is never the hand
        if not f.face_checked and self.identifier is not None and f.point is not None:
            with self.stats.stage("face"):
                f.face_box = self.identifier.largest_face_box(f.clean,
                                                              config.SUIT_FACE_DETECT_WIDTH)
            f.face_checked = True
        with self.stats.stage("saber"):
            cached_skin=[]
            def skin():
                if not cached_skin:cached_skin.append(lightsaber.skin_mask(f.clean))
                return cached_skin[0]
            source=(self.cap.index,self.mode_session,self.bg_mode,f.frame.shape,self.pen_color.name,
                    self.suit_on,kind)
            band,hilt=lightsaber.measure_band(f.clean,f.point)     # blue band on the pen (#133)
            weapon=self.saber.update(f.point,skin if f.point is not None else None,f.face_box,
                                     hands=f.saber_hands,now=f.now,source=source,
                                     band=band,hilt=hilt)
            occlusion=None
            if f.saber_hands and weapon is not None:
                occlusion=lightsaber.glove_occlusion(
                    self.suit_renderer.last_parts,self.saber.hand_side,
                    self.suit_renderer.assets.get('glove'),f.frame.shape,weapon)
            if occlusion is None and cached_skin:
                occlusion=(0,0,cached_skin[0])
            elif occlusion is None and (f.pose_hands or band is not None) and weapon is not None:
                occlusion=lightsaber.hand_skin_patch(f.clean,weapon)   # pose hand (#133)
            kwargs={}
            if kind in ('knight','chef'):
                kwargs['artwork']=lambda frame,pose: self.outfit_renderer.draw_weapon(frame,pose,kind)
            lightsaber.draw_saber(f.frame,weapon,config.SABER_COLOR,
                                  occlusion=occlusion,opacity=self.saber.visibility,**kwargs)

    def _show(self, f):
        """Show the picture and return the pressed key (the stage timer closes the frame)."""
        if self.show_perf:
            draw_perf_overlay(f.frame, self.stats.overlay_lines())
        with self.stats.stage("show"):
            cv2.imshow(config.WINDOW_NAME, f.frame)
            key = cv2.waitKey(1) & 0xFF
        self.stats.end_frame()
        return key

    def _handle_key(self, f, key):
        """Returns True when the game should end."""
        if self.state == STATE_NAME_ENTRY and keyboard.from_keycode(key) is not None:
            self.typed_key = keyboard.from_keycode(key)   # letters type here instead of q/d
        elif f.quit_requested or key == ord("q"):
            logger.info("Quit requested")
            return True
        elif key == ord("p"):
            self.show_perf = not self.show_perf
            logger.info("Perf overlay %s", "on" if self.show_perf else "off")
        elif key == ord("d"):
            self.show_mask = not self.show_mask
            logger.info("Debug view %s", "on" if self.show_mask else "off")
            if not self.show_mask:
                cv2.destroyWindow(DEBUG_WINDOW)
        elif key == ord("k"):
            self._switch_camera()
        elif key == ord("z"):
            self.auto_zoom = not self.auto_zoom
            self.green_span = None                # off: full picture; on: measure again
            self.mode_session += 1                # new geometry: pose/YOLO caches do not fit
            logger.info("Greenscreen zoom %s (key z)", "on" if self.auto_zoom else "off")
        elif key == ord("b") and self.space_img is not None:
            self.bg_capture_at = time.monotonic() + config.BG_COUNTDOWN_SECONDS
            logger.info("Background (re)capture armed -- %.1fs countdown",
                        config.BG_COUNTDOWN_SECONDS)
        return False


def _run_game_loop(cap, sounds, previews=None, identifier=None):
    if config.ASYNC_INFERENCE:
        cv2.setNumThreads(max(1, config.INFERENCE_CV_THREADS))
    with LatestWorker() if config.ASYNC_INFERENCE else nullcontext() as worker:
        return _game_loop(cap, sounds, previews, identifier, worker)


def _game_loop(cap, sounds, previews=None, identifier=None, worker=None):
    GameLoop(cap, sounds, previews, identifier, worker).run()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suit", choices=("fabric", "rig"), default=config.SUIT_STYLE,
                        help="fabric: suit painted on the player mask; rig: limb sprites (#121)")
    config.SUIT_STYLE = parser.parse_args().suit
    main()
