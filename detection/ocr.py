"""
detection/ocr.py — Unified OCR interface supporting Tesseract and EasyOCR.
"""

import logging
import re
from typing import Optional

import numpy as np

import config

logger = logging.getLogger(__name__)

# ── Tesseract setup — hardcoded path for Windows reliability ──────────────────
import pytesseract

# Try config first, fall back to common Windows path
_tess_path = (str(config.TESSERACT_PATH) if config.TESSERACT_PATH
              else r"C:\Program Files\Tesseract-OCR\tesseract.exe")
pytesseract.pytesseract.tesseract_cmd = _tess_path

_TESS_CONFIG = (
    r"--oem 3 --psm 7 "
    r"-c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
)

# ── EasyOCR (lazy-loaded) ─────────────────────────────────────────────────────
_easyocr_reader = None

def _get_easyocr():
    global _easyocr_reader
    if _easyocr_reader is None:
        import easyocr
        _easyocr_reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        logger.info("EasyOCR reader initialised.")
    return _easyocr_reader

# ── Corrections ───────────────────────────────────────────────────────────────
_DIGIT_CORRECTIONS = {"O": "0", "I": "1", "S": "5", "B": "8", "G": "6", "Z": "2"}
_DIGIT_POSITIONS   = [2, 3, 6, 7, 8, 9]


# ── Public interface ──────────────────────────────────────────────────────────

def extract_plate(binary_image: np.ndarray) -> tuple[Optional[str], str]:
    if config.OCR_ENGINE == "easyocr":
        return _extract_easyocr(binary_image)
    return _extract_tesseract(binary_image)


def get_engine_name() -> str:
    return config.OCR_ENGINE.capitalize()


# ── Tesseract ─────────────────────────────────────────────────────────────────

def _extract_tesseract(binary_image: np.ndarray) -> tuple[Optional[str], str]:
    from PIL import Image
    pil_img = Image.fromarray(binary_image)
    try:
        raw: str = pytesseract.image_to_string(pil_img, config=_TESS_CONFIG)
    except Exception as exc:
        logger.error("Tesseract error: %s", exc)
        return None, ""
    raw = raw.strip().upper()
    return _process_raw(raw)


# ── EasyOCR ───────────────────────────────────────────────────────────────────

def _extract_easyocr(binary_image: np.ndarray) -> tuple[Optional[str], str]:
    try:
        results = _get_easyocr().readtext(binary_image, detail=1, paragraph=False)
    except Exception as exc:
        logger.error("EasyOCR error: %s", exc)
        return None, ""
    if not results:
        return None, ""
    raw = max(results, key=lambda r: r[2])[1].strip().upper()
    return _process_raw(raw)


# ── Shared ────────────────────────────────────────────────────────────────────

def _process_raw(raw: str) -> tuple[Optional[str], str]:
    cleaned = re.sub(r"[^A-Z0-9]", "", raw)
    validated = _validate(cleaned)
    if validated:
        logger.info("OCR ✓ raw='%s' → '%s'", raw, validated)
    else:
        logger.debug("OCR ✗ raw='%s' cleaned='%s'", raw, cleaned)
    return validated, raw


def _validate(text: str) -> Optional[str]:
    if config.PLATE_REGEX.match(text):
        return text
    corrected = _apply_corrections(text)
    if corrected != text and config.PLATE_REGEX.match(corrected):
        return corrected
    return None


def _apply_corrections(text: str) -> str:
    if len(text) < 10:
        return text
    chars = list(text)
    for pos in _DIGIT_POSITIONS:
        if pos < len(chars) and chars[pos] in _DIGIT_CORRECTIONS:
            chars[pos] = _DIGIT_CORRECTIONS[chars[pos]]
    return "".join(chars)
