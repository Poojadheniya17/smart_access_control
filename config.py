"""
config.py — Central configuration for Smart Access Control System.
Loads all settings from .env with typed defaults.
Import this module everywhere; never hardcode values.
"""

import os
import re
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent / ".env")

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR        = Path(__file__).parent
DB_PATH         = Path(os.getenv("DB_PATH", "./data/access_control.db"))
MODEL_PATH      = Path(os.getenv("MODEL_PATH", "./models/plate_detector.pt"))
REPORT_DIR      = Path(os.getenv("REPORT_OUTPUT_DIR", "./data/reports"))

DB_PATH.parent.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

# ── Database mode — sqlite (default) or postgresql ────────────────────────────
DB_MODE         = os.getenv("DB_MODE", "sqlite").lower()   # "sqlite" | "postgresql"
DATABASE_URL    = os.getenv("DATABASE_URL", "")            # used when DB_MODE=postgresql

# ── Camera ────────────────────────────────────────────────────────────────────
_cam = os.getenv("CAMERA_SOURCE", "0")
CAMERA_SOURCE   = int(_cam) if _cam.isdigit() else _cam

# ── OCR Engine — tesseract (default) or easyocr ───────────────────────────────
OCR_ENGINE      = os.getenv("OCR_ENGINE", "tesseract").lower()  # "tesseract" | "easyocr"
TESSERACT_PATH  = os.getenv("TESSERACT_PATH", "")

# ── YOLO ──────────────────────────────────────────────────────────────────────
YOLO_CONF_THRESHOLD = float(os.getenv("YOLO_CONF", "0.40"))
YOLO_IMG_SIZE       = int(os.getenv("YOLO_IMG_SIZE", "640"))

# ── Access Logic ──────────────────────────────────────────────────────────────
COOLDOWN_SECONDS    = int(os.getenv("COOLDOWN_SECONDS", "60"))
EXIT_WINDOW_HOURS   = int(os.getenv("EXIT_WINDOW_HOURS", "4"))

# ── Plate Validation ──────────────────────────────────────────────────────────
PLATE_REGEX_STR = os.getenv("PLATE_REGEX", r"^[A-Z]{2}[0-9]{2}[A-Z]{1,2}[0-9]{4}$")
PLATE_REGEX     = re.compile(PLATE_REGEX_STR)

# ── UI Colors (BGR for OpenCV) ────────────────────────────────────────────────
COLOR_RESIDENT  = (0, 200, 80)
COLOR_VISITOR   = (0, 200, 255)
COLOR_BLACKLIST = (0, 0, 220)
COLOR_NEUTRAL   = (200, 200, 200)

# ── API ───────────────────────────────────────────────────────────────────────
API_HOST        = os.getenv("API_HOST", "0.0.0.0")
API_PORT        = int(os.getenv("API_PORT", "8000"))

# ── Dashboard ─────────────────────────────────────────────────────────────────
DASHBOARD_REFRESH_MS = int(os.getenv("DASHBOARD_REFRESH_MS", "1000"))
