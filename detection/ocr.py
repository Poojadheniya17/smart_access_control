"""
detection/ocr.py — Unified OCR interface supporting Tesseract and EasyOCR.

Engine selection via .env:
    OCR_ENGINE=tesseract   (default — fast, no GPU needed)
    OCR_ENGINE=easyocr     (higher accuracy on angled/low-res plates, needs ~1GB RAM)

Both engines expose the same public function:
    extract_plate(binary_image) → (validated_plate | None, raw_ocr_string)
"""

import logging
import re
from typing import Optional

import numpy as np

import config

logger = logging.getLogger(__name__)

# ── Tesseract setup ───────────────────────────────────────────────────────────
if config.TESSERACT_PATH:
    import pytesseract
    pytesseract.pytesseract.tesseract_cmd = str(config.TESSERACT_PATH)

_TESS_CONFIG = (
    r"--oem 3 --psm 7 "
    r"-c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
)

# ── EasyOCR setup (lazy-loaded) ───────────────────────────────────────────────
_easyocr_reader = None

def _get_easyocr():
    global _easyocr_reader
    if _easyocr_reader is None:
        try:
            import easyocr
            _easyocr_reader = easyocr.Reader(["en"], gpu=False, verbose=False)
            logger.info("EasyOCR reader initialised (CPU mode).")
        except ImportError:
            raise RuntimeError("EasyOCR not installed. Run: pip install easyocr")
    return _easyocr_reader


# ── OCR corrections ───────────────────────────────────────────────────────────
_DIGIT_CORRECTIONS = {"O": "0", "I": "1", "S": "5", "B": "8", "G": "6", "Z": "2"}
_DIGIT_POSITIONS   = [2, 3, 6, 7, 8, 9]   # numeric zones in Indian plate format


# ── Public interface ──────────────────────────────────────────────────────────

def extract_plate(binary_image: np.ndarray) -> tuple[Optional[str], str]:
    """
    Run OCR on a preprocessed binary plate image.

    Returns:
        (validated_plate, raw_ocr_string)
        validated_plate is None if no regex match even after corrections.
    """
    if config.OCR_ENGINE == "easyocr":
        return _extract_easyocr(binary_image)
    return _extract_tesseract(binary_image)


def get_engine_name() -> str:
    return config.OCR_ENGINE.capitalize()


# ── Tesseract ─────────────────────────────────────────────────────────────────

def _extract_tesseract(binary_image: np.ndarray) -> tuple[Optional[str], str]:
    import pytesseract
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
    reader = _get_easyocr()
    try:
        results = reader.readtext(binary_image, detail=1, paragraph=False)
    except Exception as exc:
        logger.error("EasyOCR error: %s", exc)
        return None, ""

    if not results:
        return None, ""

    # Pick the result with highest confidence
    best = max(results, key=lambda r: r[2])
    raw = best[1].strip().upper()
    logger.debug("EasyOCR raw='%s' conf=%.2f", raw, best[2])
    return _process_raw(raw)


# ── Shared processing ─────────────────────────────────────────────────────────

def _process_raw(raw: str) -> tuple[Optional[str], str]:
    cleaned = re.sub(r"[^A-Z0-9]", "", raw)
    validated = _validate(cleaned)

    if validated:
        logger.info("OCR ✓ engine=%-10s raw='%s' → '%s'",
                    config.OCR_ENGINE, raw, validated)
    else:
        logger.debug("OCR ✗ engine=%-10s raw='%s' cleaned='%s'",
                     config.OCR_ENGINE, raw, cleaned)
    return validated, raw


def _validate(text: str) -> Optional[str]:
    if config.PLATE_REGEX.match(text):
        return text
    corrected = _apply_corrections(text)
    if corrected != text and config.PLATE_REGEX.match(corrected):
        logger.debug("OCR correction: '%s' → '%s'", text, corrected)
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
