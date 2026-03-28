"""
detection/preprocessor.py — OpenCV image processing pipeline.

Stages (in order):
  1. Resize          — normalise plate crop to fixed height
  2. Bilateral filter — denoise while preserving sharp edges
  3. Grayscale       — convert for thresholding
  4. Deskew          — correct rotation using minimum-area rect
  5. Adaptive thresh — binarise for OCR

Returns a binary image ready for Tesseract.
"""

import logging
import math

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Target height for the normalised plate crop before OCR
_TARGET_HEIGHT = 80


def preprocess(crop: np.ndarray) -> np.ndarray:
    """
    Full preprocessing pipeline on a plate crop.

    Args:
        crop: BGR image cropped from the YOLO bounding box.

    Returns:
        Binary (thresholded) grayscale image for Tesseract.
    """
    img = _resize(crop)
    img = _bilateral_filter(img)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = _deskew(gray)
    binary = _adaptive_threshold(gray)
    return binary


# ── Internal stages ───────────────────────────────────────────────────────────

def _resize(img: np.ndarray) -> np.ndarray:
    """Scale to target height while preserving aspect ratio."""
    h, w = img.shape[:2]
    if h == 0:
        return img
    scale = _TARGET_HEIGHT / h
    new_w = max(1, int(w * scale))
    return cv2.resize(img, (new_w, _TARGET_HEIGHT), interpolation=cv2.INTER_CUBIC)


def _bilateral_filter(img: np.ndarray) -> np.ndarray:
    """
    Bilateral filter: removes noise but preserves the hard edges of characters.
    d=11, sigmaColor=17, sigmaSpace=17 — tuned for license plate textures.
    """
    return cv2.bilateralFilter(img, d=11, sigmaColor=17, sigmaSpace=17)


def _deskew(gray: np.ndarray) -> np.ndarray:
    """
    Correct plate tilt using the minimum-area bounding rectangle of
    the largest contour. Limits correction to ±15° to avoid over-rotation
    on noisy crops.
    """
    # Threshold just for finding the main contour
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        return gray

    largest = max(contours, key=cv2.contourArea)
    rect = cv2.minAreaRect(largest)
    angle = rect[-1]  # degrees in [-90, 0)

    # Normalise angle so we rotate by the smallest amount
    if angle < -45:
        angle += 90

    # Skip very small tilts (< 1°) and large tilts (likely a bad contour)
    if abs(angle) < 1.0 or abs(angle) > 15.0:
        return gray

    h, w = gray.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    deskewed = cv2.warpAffine(
        gray, M, (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE
    )
    logger.debug("Deskewed by %.1f°", angle)
    return deskewed


def _adaptive_threshold(gray: np.ndarray) -> np.ndarray:
    """
    Adaptive Gaussian thresholding handles uneven lighting across the plate.
    Inverts if more pixels are white (dark-on-light → light-on-dark for Tesseract).
    """
    binary = cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=11,
        C=2
    )
    # Tesseract PSM 7 expects dark text on light background.
    # If binary is inverted, flip it.
    white_px = np.sum(binary == 255)
    black_px = np.sum(binary == 0)
    if black_px > white_px:
        binary = cv2.bitwise_not(binary)
    return binary
