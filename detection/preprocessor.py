"""
detection/preprocessor.py — OpenCV image processing pipeline.

Stages:
  1. Crop left 15% — removes IND strip which confuses Tesseract
  2. Resize to target height
  3. Sharpen — webcam images are soft, sharpening helps OCR dramatically
  4. Bilateral filter — denoise while preserving edges
  5. Grayscale
  6. Deskew
  7. Adaptive threshold — binarise for OCR
"""

import logging
import cv2
import numpy as np

logger = logging.getLogger(__name__)

_TARGET_HEIGHT = 120   # larger = more pixels = better OCR on blurry webcam images


def preprocess(crop: np.ndarray) -> np.ndarray:
    img = _strip_ind_panel(crop)
    img = _resize(img)
    img = _sharpen(img)
    img = _bilateral_filter(img)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = _deskew(gray)
    binary = _adaptive_threshold(gray)
    return binary


def _strip_ind_panel(img: np.ndarray) -> np.ndarray:
    """
    Remove the blue IND strip on the left ~15% of Indian plates.
    Tesseract misreads the hologram/IND text as plate characters.
    """
    h, w = img.shape[:2]
    strip_w = int(w * 0.15)
    return img[:, strip_w:]


def _resize(img: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    if h == 0:
        return img
    scale = _TARGET_HEIGHT / h
    new_w = max(1, int(w * scale))
    return cv2.resize(img, (new_w, _TARGET_HEIGHT), interpolation=cv2.INTER_CUBIC)


def _sharpen(img: np.ndarray) -> np.ndarray:
    """
    Unsharp mask — makes blurry webcam plate crops much crisper for OCR.
    Especially important when reading through a phone screen.
    """
    kernel = np.array([
        [ 0, -1,  0],
        [-1,  5, -1],
        [ 0, -1,  0]
    ])
    return cv2.filter2D(img, -1, kernel)


def _bilateral_filter(img: np.ndarray) -> np.ndarray:
    return cv2.bilateralFilter(img, d=9, sigmaColor=15, sigmaSpace=15)


def _deskew(gray: np.ndarray) -> np.ndarray:
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return gray
    largest = max(contours, key=cv2.contourArea)
    rect = cv2.minAreaRect(largest)
    angle = rect[-1]
    if angle < -45:
        angle += 90
    if abs(angle) < 1.0 or abs(angle) > 15.0:
        return gray
    h, w = gray.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(gray, M, (w, h),
                          flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_REPLICATE)


def _adaptive_threshold(gray: np.ndarray) -> np.ndarray:
    binary = cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=11, C=2
    )
    white_px = np.sum(binary == 255)
    black_px = np.sum(binary == 0)
    if black_px > white_px:
        binary = cv2.bitwise_not(binary)
    return binary
