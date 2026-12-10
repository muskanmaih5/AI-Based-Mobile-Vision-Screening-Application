"""
config.py
---------
All fixed values and default settings of the project live here.
"""
from pathlib import Path

APP_TITLE = "AI-Based Mobile Vision Screening"
APP_VERSION = "3.0"

# ---------- Folders / files ----------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"          # settings.json, screening.db
MODEL_DIR = BASE_DIR / "models"       # face_landmarker.task (downloaded automatically on first run)
REPORT_DIR = BASE_DIR / "reports"     # exported TXT reports

MODEL_PATH = MODEL_DIR / "face_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/1/face_landmarker.task"
)
SETTINGS_FILE = DATA_DIR / "settings.json"
DB_FILE = DATA_DIR / "screening.db"

# ---------- Average human / card sizes ----------
EYE_OUTER_WIDTH_MM = 90.0      # distance between the outer corners of both eyes (average)
CREDIT_CARD_WIDTH_MM = 85.6    # ISO bank/ID card width (used for screen calibration)

# MediaPipe face landmarks: outer corners of the eyes
LM_RIGHT_EYE_OUTER = 33
LM_LEFT_EYE_OUTER = 263

# ---------- Test parameters ----------
NEAR_TARGET_VA = 0.5           # near symbol angular size (decimal acuity, 0.5 = 6/12)
FAR_TARGET_VA = 0.8            # distance symbol angular size (decimal acuity, 0.8 = 6/7.5)
MIN_E_UNIT_PX = 2              # thinnest stroke of the "E" in pixels (E is 5 units, so >= 10 px)
FAR_MAX_CM = 150.0             # farthest distance the user must reach in the distance test
START_CM = {"near": 50, "distance": 40}                     # where each test starts
START_ZONE = {"near": (40.0, 65.0), "distance": (30.0, 55.0)}  # accepted start range (cm)
MIN_AGE, MAX_AGE = 5, 90

# ---------- Default user settings (saved in data/settings.json) ----------
DEFAULT_SETTINGS = {
    "camera_index": 0,
    "frame_width": 1280,
    "frame_height": 720,
    "mirror_view": True,
    "voice_enabled": True,
    "voice_rate": 165,
    "px_per_mm": None,     # set by screen calibration (card); None => use OS DPI
    "focal_px": None,      # set by camera distance calibration; None => rough guess
}
