# AlphaBuild final project - settings.
# Change values here if something does not work on your computer.

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(os.path.dirname(BASE_DIR), "web")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
MODEL_DIR = os.path.join(BASE_DIR, "models")
SETTINGS_FILE = os.path.join(BASE_DIR, "local_settings.json")   # calibration values are saved here
TEMPLATES_FILE = os.path.join(BASE_DIR, "templates.json")       # recorded gestures

# ----- MySQL database (the one created by database/alphabuild.sql) -----
DB_HOST = "localhost"
DB_PORT = 3306
DB_USER = "root"
DB_PASSWORD = os.environ.get("ALPHABUILD_DB_PASSWORD", "Mk2005$#")      # <- put your MySQL password here (inside the quotes)
DB_NAME = "alphabuild"

# ----- Web server -----
WEB_HOST = "127.0.0.1"
WEB_PORT = 8000

# ----- Markers (reacTIVision sends TUIO messages to this port) -----
TUIO_PORT = 3333
STABLE_FRAMES = 3             # a new word must stay the same for this many frames
FLIP_LETTER_ORDER = False     # True if words come out backwards (TAC instead of CAT)
TABLE_FLIP_X = False          # True to mirror the virtual table left-right
TABLE_FLIP_Y = False          # True to mirror the virtual table top-bottom

# ----- Rotation of the markers (one full turn = 3 sections of 120 degrees) -----
ROTATION_CLOCKWISE = True     # False if turning the letter clockwise lowers the angle
SECTION_MARGIN_DEGREES = 10   # extra degrees needed to leave a section (stops flicker)
ANGLE_SMOOTHING = 0.35        # 0 to 1, lower = smoother but slower
MARKER_SEND_HZ = 15           # how often marker positions are sent to the web page

# ----- Webcam (gestures, face, expression, gaze) -----
CAMERA_INDEX = 1              # run check_cameras.py to find the right number
TRACK_LANDMARK = 9            # hand point that is followed (9 = middle of the palm)
FACE_EVERY_N_FRAMES = 3       # the face is analysed on every 3rd frame (saves computer power)
EXPRESSION_EVERY_SECONDS = 1.5
PREVIEW_WIDTH = 360           # width of the small camera preview in the web page

# ----- Gestures -----
GESTURE_NAMES = ["submit", "next", "switch", "login", "logout"]
GESTURE_HELP = {
    "submit": "Swipe your hand from left to right in a straight line",
    "next": "Draw a circle in the air with your hand",
    "switch": "Draw a big Z (a zigzag) in the air with your hand",
    "login": "Draw a square in the air with your hand",
    "logout": "Draw a triangle in the air with your hand",
}
SAMPLES_PER_GESTURE = 5
MIN_SCORE = 0.35              # lowest dollarpy match score (0 to 1) that is accepted
START_SPEED = 0.010           # hand speed that starts a gesture
STOP_SPEED = 0.006            # hand speed below which the hand counts as still
STILL_FRAMES = 5
LOST_FRAMES = 6
MIN_POINTS = 8
MIN_SIZE = 0.12
MAX_POINTS = 120              # square and triangle are longer than the old gestures
COOLDOWN = 1.5

# ----- Face identification -----
FACE_THRESHOLD = 0.40         # similarity (0 to 1) needed to accept a face
FACE_MARGIN = 0.05            # the best match must beat the second best by this much
LOGIN_SAMPLES = 5             # face pictures collected during a login
LOGIN_TIMEOUT_SECONDS = 10
