"""
tests/test_ocr.py
Unit tests for OCR correction and plate validation logic.
Run: pytest tests/ -v
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import cv2
import pytest

from detection.ocr import _validate, _apply_corrections, _process_raw
from detection.preprocessor import preprocess


def make_plate_image(text: str) -> np.ndarray:
    """Generate a synthetic white plate image with black text."""
    img = np.ones((80, 400, 3), dtype=np.uint8) * 255
    cv2.putText(img, text, (20, 58),
                cv2.FONT_HERSHEY_DUPLEX, 1.6, (0, 0, 0), 3)
    return img


# ── Validation tests ──────────────────────────────────────────────────────────

def test_valid_plate_passes():
    assert _validate("MH12AB1234") == "MH12AB1234"

def test_valid_plate_single_alpha_series():
    assert _validate("KA05M3322") is None   # only 1 alpha in series — 9 chars, not matching

def test_invalid_plate_returns_none():
    assert _validate("GARBAGE") is None

def test_invalid_short_plate():
    assert _validate("MH12") is None

def test_all_valid_states():
    valid = ["MH12AB1234", "DL08XY3456", "KA05MN3322", "TN09ZZ8877"]
    for p in valid:
        assert _validate(p) == p, f"Failed for {p}"


# ── Correction tests ──────────────────────────────────────────────────────────

def test_o_to_zero_in_digit_zone():
    corrected = _apply_corrections("MHO2AB1234")  # O at position 2
    assert corrected[2] == "0"

def test_i_to_one_in_digit_zone():
    corrected = _apply_corrections("MH1IAB1234")  # I at position 3
    assert corrected[3] == "1"

def test_correction_not_applied_in_alpha_zone():
    # Position 0,1,4,5 are alpha — O should stay O there
    corrected = _apply_corrections("OH12OB1234")
    assert corrected[0] == "O"   # not corrected
    assert corrected[4] == "O"   # not corrected

def test_full_correction_pipeline():
    # DLO8XY3456 — O at position 2 should become 0
    result, _ = _process_raw("DLO8XY3456")
    assert result == "DL08XY3456"


# ── Preprocessing + OCR integration ──────────────────────────────────────────

def test_preprocess_returns_binary_image():
    img = make_plate_image("MH12AB1234")
    binary = preprocess(img)
    assert binary.ndim == 2          # grayscale
    unique = np.unique(binary)
    assert set(unique).issubset({0, 255})   # binary values only
