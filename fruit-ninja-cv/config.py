"""Central configuration for the Fruit-Ninja-CV game.

All tunable constants live here so gameplay, camera and hand-tracking can be
tweaked without touching the logic modules.
"""

import os

# Files the game writes (settings, highscores, logs) live in the program folder, wherever it is
# started from -- like faces/, models/ and assets/ (#68).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Camera / window
# ---------------------------------------------------------------------------
CAMERA_INDEX = 1          # Default only -- the camera chosen in the menu wins (SETTINGS_FILE).
                          # Mac: 1 = FaceTime HD (0 = iPhone Continuity). Windows laptop: the
                          # ELP USB camera is index 2 (MSMF backend, see cameras.py).
CAMERA_MAX_INDEX = 5      # Camera indices 0..4 are searched for the camera selection
CAMERA_THREAD = True      # Read the camera in its own thread, newest picture only (#60, PERF-13)
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")   # Local settings (chosen camera), not in git
# WIDTH/HEIGHT are the render canvas size. They default to 960x540 but are set to
# the actual screen resolution at startup (fullscreen, responsive layout). SCALE is
# derived from HEIGHT so physics and UI scale with the resolution.
WIDTH = 960               # Render/display width  (overridden by screen size at runtime)
HEIGHT = 540              # Render/display height (overridden by screen size at runtime)
REF_HEIGHT = 540          # Reference height the gameplay constants were tuned for
SCALE = 1.0               # = HEIGHT / REF_HEIGHT, set at runtime
# Laptop screens (MacBook) expose a ~16:10 usable fullscreen area. We render to
# this aspect and crop the 16:9 webcam to it, so the window fills the screen
# (no grey bar) without distorting the video.
ASPECT = 16 / 10          # macOS only; Windows uses the screen's own aspect (CR-08)
MAX_CANVAS_HEIGHT = 540   # Windows: cap the render height; the suit costs ~ the pixel count (#97, was 720)
FULLSCREEN = True         # Open the window in fullscreen
ZOOM_GREEN_AUTO = True           # Greenscreen zoom (#144) at start; key z turns it off/on (#153)
ZOOM_GREEN_COLUMN = 0.3          # Greenscreen zoom (#144): a column with this share of green is screen
ZOOM_GREEN_MIN_WIDTH = 0.2       # The screen must be at least this share of the picture wide
ZOOM_GREEN_INTERVAL = 1.0        # Seconds between measurements (never during play)
ZOOM_GREEN_TOLERANCE = 0.02      # Edges must move by this share of the width to change the zoom
MIRROR = True             # Flip horizontally so moving right moves the hand right
WINDOW_NAME = "Fruit Ninja CV"
MAX_FRAME_FAILURES = 60   # Abort only after this many *consecutive* failed reads
CAMERA_REOPEN_INTERVAL = 1.0   # Without any camera (failed switch): seconds between two attempts to open one
CAMERA_LOST_TIMEOUT = 30.0     # ... and the game ends after this many seconds without a camera
PERF_LOG_INTERVAL = 10.0  # Seconds per frame-time summary in the log (perf.py; key 'p' shows it)
PERF_CSV = os.path.join(BASE_DIR, "logs", "perf.csv")  # Summaries are also appended here (None = no CSV)

# ---------------------------------------------------------------------------
# Marker tracking (fixed colour ranges -- no self-calibration; see colors.py)
# ---------------------------------------------------------------------------
BALL_MIN_AREA = 80               # Ball pen tip (#139): area in px at REF_HEIGHT (scaled squared) ...
BALL_MAX_AREA = 6000             # ... a lamp or a white wall is far larger
BALL_MIN_CIRCULARITY = 0.65      # 4*pi*area/perimeter^2; a circle is 1, a stick far less
MIN_MARKER_AREA = 300            # Ignore contours smaller than this (noise/false blobs), full-res px
MORPH_KERNEL = 5                 # Kernel size for open/close morphology (full resolution)
TRACK_SCALE = 0.5                # Tracking runs on a frame scaled by this (1.0 = full size); #42, PERF-04

# ---------------------------------------------------------------------------
# Space background (cut the player out of the camera, show a space backdrop)
# ---------------------------------------------------------------------------
# A reference frame of the *empty* background is captured once (press 'b', or
# the startup countdown). Each live frame is diffed against it to segment the
# player; the rest is replaced by assets/space.png (generated if missing).
BG_ENABLED = True                # Master switch; mode "off" disables it per run
BG_MODE = "greenscreen"          # Fixed mode, no menu choice (#153): "greenscreen" | "normal"
                                 # (absdiff) | "yolo" | "off"
BG_DIFF_THRESHOLD = 30           # Per-pixel grey diff above which a pixel is "player"
BG_MORPH_KERNEL = 5              # Open/close kernel to clean the foreground mask
BG_MIN_BLOB_FRAC = 0.003         # Drop foreground blobs smaller than this frame fraction
BG_COUNTDOWN_SECONDS = 3.0       # "Step out of frame" countdown before capturing
# Green-screen chroma key. Two detectors are OR-ed so uneven lighting never
# leaves green showing: a generous HSV range AND a lighting-invariant
# "green-dominance" test (green channel exceeds both others by a margin).
GREEN_LOWER_HSV = (30, 35, 60)   # OpenCV HSV: H 0-179, S/V 0-255; V >= 60: darker pixels only by dominance (#162)
GREEN_UPPER_HSV = (95, 255, 255)
GREEN_DOMINANCE = 18             # G must beat max(B, R) by this to count as backdrop
GREEN_SCALE = 0.5                # Greenscreen on a scaled frame: 12.5 -> 4.3 ms at 1080x720, 0.1 % edge pixels differ (#42)
SUIT_ENABLED = True              # Dress the cut-out player in a space suit (suit.py)
SUIT_HELMET_ONLY = True          # Fixed, no menu choice (#153): only the helmet, not the full suit
PEN_COLOR = "Weiss"              # Fixed pen colour by name (colors.py), no menu choice (#153)
SUIT_STYLE = "fabric"            # "fabric": suit cloth painted on the player mask, only torso and
                                 # helmet follow the pose; "rig": limb sprites on the joints (#121)
SUIT_FACE_DETECT_WIDTH = 320     # Face detection for placing the suit runs at this width
SUIT_SIZE_TAU = 0.15             # Seconds, smoothing of suit size and waist width (#102)
SUIT_ARM_BEHIND_ABOVE = 0.12     # An arm goes behind the torso above this depth (x suit width) ...
SUIT_ARM_FRONT_BELOW = 0.04      # ... and comes back in front only below this one (#102)
FACE_DETECT_EVERY = 3            # Suit face detection every Nth frame, even without eyes/head (#115)
HEAD_OCCLUSION_HOLD = 1.0        # Hand or pen in front of the face: the helmet stays put this long (s, #163)
POSE_ENABLED = True             # OpenCV Zoo BlazePose ONNX, no extra Python dependency
ASYNC_INFERENCE = True          # Single latest-only worker; False for comparison runs
INFERENCE_CV_THREADS = 4        # Process-wide cap, set before worker startup (#56)
ASYNC_MAX_MASK_AGE = 0.30       # Capture-time budget includes native forward latency (grows with a slow frame rate, #88)
POSE_CONFIDENCE = 0.5            # Whole-person pose confidence
POSE_INTERVAL = 0.10             # Seconds between pose inferences; LK follows interim movement
POSE_DETECT_EVERY = 1            # Person detector re-anchors the pose crop every Nth inference; 0 = only
                                 # after a loss (PERF-09). 0 let the crop creep upwards (#123)
POSE_MAX_AGE = 0.40              # Maximum extrapolation after last verified pose (seconds); one empty
                                 # inference must not drop the pose (live pose age up to 0.32 s, #116)
POSE_FILTER_MIN_CUTOFF = 0.3     # One Euro filter on the joints (#100, smoothing.py): Hz at rest ...
POSE_FILTER_BETA = 10.0          # ... plus this per body size/s of speed (MediaPipe: 0.05/80, made
                                 # for 30 Hz inference; ours is 10 Hz and jitters in steps)
POSE_FILTER_D_CUTOFF = 1.0       # Hz, low-pass on the measured speed
HELMET_FILTER_MIN_CUTOFF = 0.5   # One Euro filter on helmet centre/size/roll (#117): calmer than
HELMET_FILTER_BETA = 1.0         # the joints; speed in head widths/s (roll: per 45 degrees)
POSE_SHOW_ABOVE = 0.5            # A joint appears from this smoothed confidence ...
POSE_HIDE_BELOW = 0.3            # ... and disappears only below this one (hysteresis, #101)
POSE_VISIBILITY_TAU = 0.1        # Seconds, low-pass on the joint confidence (MediaPipe: alpha 0.1 per frame)
POSE_JOINT_HOLD = 0.15           # A joint the optical flow lost stays this long at its last place
AGE_BUDGET_FRAMES = 3            # At a low frame rate the age limits above/below grow to this many
                                 # frames ...
AGE_BUDGET_CAP = 1.0             # ... but never beyond this many seconds (#88, frame_pace.py)

# Background mode "yolo": cut the player out with a YOLOv8-seg person mask
# (ONNX via cv2.dnn, no torch) so no green screen is needed. See yolo_seg.py.
YOLO_ENABLED = True              # Make the "yolo" background mode available
YOLO_INPUT = 320                 # Inference input size (letterboxed square); smaller = faster
YOLO_EVERY_N = 3                 # Infer every Nth frame, reuse the last mask in between (~15 ms/inference)
YOLO_CONF = 0.4                  # Minimum person confidence
YOLO_MASK_THRESH = 0.5           # Prototype-mask threshold
YOLO_MAX_MASK_AGE = 0.1          # A reused mask may be at most this old (s); older => infer early
MODEL_DOWNLOAD_TIMEOUT = 20      # Seconds a model download (face, pose) may stall before it fails
YOLO_DOWNLOAD_TIMEOUT = MODEL_DOWNLOAD_TIMEOUT   # same for the YOLO model

# ---------------------------------------------------------------------------
# Selection (VR-style dwell: hold the pen in a circle to confirm)
# ---------------------------------------------------------------------------
DWELL_SECONDS = 3.0              # How long to hold on a target to select it
SELECT_RADIUS = 72               # Radius of the difficulty-selection circles (px)
CONFIRM_RADIUS = 95              # Radius of the central "hold here to start" circle

# ---------------------------------------------------------------------------
# Blade / slicing
# ---------------------------------------------------------------------------
TRAIL_LENGTH = 12                # How many recent marker points form the blade
BLADE_COLOR = (255, 255, 255)    # BGR
BLADE_GLOW_COLOR = (255, 230, 120)
BLADE_MAX_THICKNESS = 10
PEN_POINT = "tip"                # Tracked pen point: "tip" (upper end) or "centroid"
SABER_ENABLED = True             # Draw the pen as a lightsaber (lightsaber.py)
SABER_COLOR = (255, 225, 55)      # Consistent cyan light, independent of marker colour
SABER_MARKER_HOLD = 0.12         # Visual fade only; missing pen never cuts fruit
SABER_GRIP_HOLD = 0.15           # Relative grip survives a short pose gap
SABER_HAND_SWITCH_SECONDS = 0.10 # Another hand must stay clearly closer
SABER_LENGTH = 110               # Blade length in px at REF_HEIGHT (scaled), down from the pen point
SABER_HILT_LENGTH = 45           # Hilt length in px at REF_HEIGHT (scaled), below the blade
SABER_HAND_RADIUS = 220          # Hand (skin blob) is searched within this distance of the pen tip
SABER_GLOVE_GRIP = 0.45          # With the suit the hilt sits on the drawn glove: palm centre, wrist (0) -> fingertips (1)
SABER_POSE_GRIP = 0.6           # Without a glove (#133): palm centre from the pose, wrist (0) -> middle knuckle (1)
SABER_PALM_MIN = 0.25            # Wrist -> knuckle is clamped to this ...
SABER_PALM_MAX = 0.55            # ... and this fraction of the forearm (pose hand points are coarse)
SABER_PALM_FALLBACK = 0.4        # No knuckle: the palm continues the forearm by this fraction
SABER_BAND_LOWER = (100, 120, 60)   # Blue band on the pen (#133): blade ends, hilt begins (HSV)
SABER_BAND_UPPER = (130, 255, 255)
SABER_BAND_RADIUS = 260          # Band is searched within this distance of the pen tip (px at REF_HEIGHT)
SABER_BAND_MIN_AREA = 20         # Band blob area in px at REF_HEIGHT (scaled squared) ...
SABER_BAND_MAX_AREA = 1500       # ... a blue pullover is far larger and is ignored
SABER_HILT_MAX = 160             # Hilt measured through the hand is at most this long (px at REF_HEIGHT)
SABER_HAND_SWITCH = 0.7          # The other glove takes the saber only when closer than this x the current one

# ---------------------------------------------------------------------------
# Gameplay / physics (pixels and seconds -- independent of the frame rate)
# ---------------------------------------------------------------------------
# The game advances by the real time between two frames (#42, PERF-01), so it
# plays equally fast at 10 or 30 camera frames per second. The values were
# originally tuned per frame at REF_FPS and converted 1:1.
REF_FPS = 30                     # Frame rate the gameplay was tuned at (default step)
MAX_FRAME_DT = 0.25              # Longer pauses (camera switch, hiccup) count as this much
# Fruits are thrown UP from below the bottom edge: they start with an upward
# velocity, gravity decelerates them, they peak and fall back down (projectile
# arc). An un-sliced fruit is only "missed" once it falls back below the bottom.
#
# Difficulty-dependent values (gravity, launch/drift velocity, spawn rate, bomb
# chance, lives) live in difficulty.py. The constants below are shared by all
# difficulty levels.
FRUIT_RADIUS = (34, 52)          # Radius range
SLICE_ANIM_SECONDS = 25 / 30     # How long the two halves fly before removal

# ---------------------------------------------------------------------------
# Combos (Fruit-Ninja-style: several fruits within one swipe / short window)
# ---------------------------------------------------------------------------
COMBO_WINDOW_SECONDS = 0.4      # Slices within this window belong to one combo (game time)
COMBO_MIN = 3                    # Minimum fruits for a combo bonus
COMBO_BONUS_PER_FRUIT = 1        # Extra points per fruit in a qualifying combo
COMBO_BANNER_SECONDS = 35 / 30   # How long the combo banner stays on screen (real time)

# ---------------------------------------------------------------------------
# Challenge mode: direction fruits (#33, see motion.py / challenge.py)
# ---------------------------------------------------------------------------
# A direction fruit only counts if it is cut fast enough, in the shown direction.
# Speed is measured in field widths per second (independent of the resolution). The
# thresholds are starting values: the practical test (tools/analyze_cuts.py) is what
# they are meant to be tuned with.
CHALLENGE_SECONDS = 60           # Length of a challenge (it also ends when all lives are lost)
CHALLENGE_DIRECTION_SHARE = 0.7  # Share of direction fruits among the non-bomb fruits
CHALLENGE_POINTS = 3             # Points for a valid direction cut (plain fruit: 1)
CHALLENGE_FEEDBACK_SECONDS = 0.7 # How long a "good" / "wrong" notice stays on screen
CHALLENGE_REPORT_COOLDOWN = 0.5  # A rejected cut is reported at most this often per fruit (s)
CUT_WINDOW = 0.12                # Seconds of pen movement that decide direction and speed
CUT_MAX_GAP = 0.3                # More time than this between two samples starts a new track
CUT_MAX_SPEED = 15.0             # Faster than this (field widths/s) is no pen movement: new track
PEN_FILTER_MIN_CUTOFF = 1.5      # One Euro filter on the pen point (#146, pen_filter.py): Hz at rest ...
PEN_FILTER_BETA = 15.0           # ... plus this per field width/s (a 2 fw/s swipe: ~30 Hz, little lag)
PEN_FILTER_D_CUTOFF = 1.0        # Hz, low-pass on the measured pen speed
PEN_BRIDGE_MAX_GAP = 0.1         # A pen missing this long (s) is held at its last point, not lost ...
PEN_BRIDGE_CAP = 0.25            # ... at a low frame rate up to 2 frames, but never beyond this (s)
CUT_MIN_SPEED = 1.0              # Minimum cut speed in field widths per second
SLICE_MIN_SPEED = 0.8            # Same unit: plain fruits and bombs are only cut by a swipe this fast
                                 # (Teilaufgabe 4; challenge log: slow touch 0.65, slowest real cut 1.35)
CUT_TOLERANCE_DEG = 30           # Maximum angle between the arrow and the stroke
CUT_HINT_FRACTION = 0.3          # A too-slow swipe above this share of CUT_MIN_SPEED gets a hint

# Power-ups (#34): real seconds.
POWERUP_SPAWN_SHARE = 0.12
POWERUP_SLOW_SECONDS = 3.0
POWERUP_DOUBLE_SECONDS = 5.0
POWERUP_SHIELD_SECONDS = 8.0
POWERUP_SLOW_SCALE = 0.5

# ---------------------------------------------------------------------------
# Highscore
# ---------------------------------------------------------------------------
HIGHSCORE_FILE = os.path.join(BASE_DIR, "highscores.json")

# ---------------------------------------------------------------------------
# Player identification by face (YuNet detection + SFace recognition, see face_id.py)
# ---------------------------------------------------------------------------
FACES_DIR = "faces"              # Reference images: faces/<Name>/*.jpg|png (python enroll.py)
FACE_DETECT_SCORE = 0.8          # Minimum YuNet confidence for a face
FACE_MATCH_THRESHOLD = 0.363     # Cosine similarity for "same person" (SFace recommendation)
FACE_INPUT_WIDTH = 640           # Frames are downscaled to this width before detection
FACE_VOTES_NEEDED = 5            # Frames recognising the same player needed to accept
FACE_SCAN_CROPS = 8              # Face crops recorded for a new player
FACE_SCAN_GAP = 0.5              # Face out of the circle longer than this: scan starts over
FACE_SCAN_INTERVAL = 0.3         # Seconds between two recorded crops (head may move a bit)
FACE_SCAN_RADIUS = 150           # Radius of the "face here" circle (scaled with SCALE)
FACE_GREETING_SECONDS = 1.5      # How long "Hallo, <Name>!" is shown
KEYBOARD_DWELL_SECONDS = 0.8     # Dwell per key on the on-screen keyboard (faster than menus)
NAME_MAX_LENGTH = 16             # Maximum length of a player name

# Fruit types: (name, BGR fill color)
FRUIT_TYPES = [
    ("apple",      (40, 40, 220)),
    ("orange",     (0, 140, 255)),
    ("lime",       (60, 210, 90)),
    ("blueberry",  (200, 90, 60)),
    ("lemon",      (40, 230, 230)),
]
BOMB_COLOR = (45, 45, 45)

# ---------------------------------------------------------------------------
# HUD
# ---------------------------------------------------------------------------
HUD_COLOR = (255, 255, 255)
HUD_SHADOW = (0, 0, 0)
DEBUG_RAW_COLOR = (0, 0, 255)    # Debug window (key d, #148): the tracker's raw measurement (BGR) ...
DEBUG_POINT_COLOR = (0, 255, 0)  # ... and the filtered point the game uses (#146)
DEBUG_MASK_SHRINK = 4            # The colour mask is shown at 1/4 size in the top-right corner
