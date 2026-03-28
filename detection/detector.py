"""
detection/detector.py — YOLOv11n license plate detector.

Wraps Ultralytics YOLO with:
  - Lazy model loading (model loads on first call, not at import)
  - Returns a list of DetectionResult dataclasses
  - Draws bounding boxes + confidence scores onto frames
"""

import logging
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

import config

logger = logging.getLogger(__name__)


@dataclass
class DetectionResult:
    """Single detected plate bounding box."""
    x1: int
    y1: int
    x2: int
    y2: int
    confidence: float
    crop: np.ndarray    # cropped plate image, ready for preprocessing


class PlateDetector:
    """
    Lazy-loading YOLO plate detector.

    If the fine-tuned weights don't exist yet, falls back to the general
    YOLOv8n model and filters detections to class 0 (person is class 0 in
    COCO — for real plates use a fine-tuned model from Roboflow).

    Usage:
        detector = PlateDetector()
        results = detector.detect(frame)
        annotated = detector.draw(frame, results)
    """

    def __init__(self) -> None:
        self._model = None

    def _load_model(self):
        if self._model is not None:
            return

        try:
            from ultralytics import YOLO
        except ImportError:
            raise RuntimeError(
                "Ultralytics not installed. Run: pip install ultralytics"
            )

        model_path = config.MODEL_PATH
        if not model_path.exists():
            # Fallback: download the general YOLOv11n as a starting point
            logger.warning(
                "Model not found at %s. Downloading yolov11n.pt as fallback. "
                "For production, use a fine-tuned plate detector.",
                model_path
            )
            self._model = YOLO("yolo11n.pt")
        else:
            self._model = YOLO(str(model_path))
            logger.info("Loaded plate detector: %s", model_path)

    def detect(self, frame: np.ndarray) -> list[DetectionResult]:
        """
        Run inference on a single BGR frame.
        Returns list of DetectionResult (may be empty if no plates found).
        """
        self._load_model()

        results = self._model.predict(
            source=frame,
            imgsz=config.YOLO_IMG_SIZE,
            conf=config.YOLO_CONF_THRESHOLD,
            verbose=False,
        )

        detections: list[DetectionResult] = []
        for r in results:
            if r.boxes is None:
                continue
            for box in r.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                conf = float(box.conf[0])

                # Add margin around the plate crop (5% each side)
                h, w = frame.shape[:2]
                margin_x = int((x2 - x1) * 0.05)
                margin_y = int((y2 - y1) * 0.05)
                cx1 = max(0, x1 - margin_x)
                cy1 = max(0, y1 - margin_y)
                cx2 = min(w, x2 + margin_x)
                cy2 = min(h, y2 + margin_y)

                crop = frame[cy1:cy2, cx1:cx2]
                if crop.size == 0:
                    continue

                detections.append(DetectionResult(x1, y1, x2, y2, conf, crop))

        return detections

    def draw(
        self,
        frame: np.ndarray,
        detections: list[DetectionResult],
        plate_text: str = "",
        overlay_color: tuple = config.COLOR_NEUTRAL,
    ) -> np.ndarray:
        """
        Draw bounding boxes and optional plate text onto a copy of the frame.
        overlay_color should come from config (RESIDENT=green, VISITOR=yellow, etc.)
        """
        out = frame.copy()
        for det in detections:
            cv2.rectangle(out, (det.x1, det.y1), (det.x2, det.y2), overlay_color, 2)

            if plate_text:
                label = f"{plate_text}  {det.confidence:.0%}"
                (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
                cv2.rectangle(
                    out,
                    (det.x1, det.y1 - th - 10),
                    (det.x1 + tw + 8, det.y1),
                    overlay_color, -1
                )
                cv2.putText(
                    out, label,
                    (det.x1 + 4, det.y1 - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2
                )
        return out
