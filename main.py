"""
main.py — Smart Access Control System entrypoint.

Starts:
  1. Database init
  2. Camera loop (YOLO → preprocess → OCR → access control → DB log)
  3. Daily report scheduler (background thread)
  4. Streamlit dashboard (launched separately — see README)

Run:
    python main.py                  # webcam
    python main.py --source video.mp4  # video file
    python main.py --demo           # demo mode with synthetic plates (no camera needed)
"""

import argparse
import logging
import sys
import time
from datetime import datetime

import cv2
import numpy as np

# ── Module imports ─────────────────────────────────────────────────────────────
import config
from database.db import init_db, close as close_db
from detection.detector import PlateDetector
from detection.preprocessor import preprocess
from detection.ocr import extract_plate
from logic.access_controller import AccessController
from utils.reporter import start_scheduler

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)-8s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("data/system.log", encoding="utf-8"),
    ]
)
logger = logging.getLogger("main")


def run_camera_loop(source=None, headless: bool = False) -> None:
    """
    Main detection loop. Reads frames from camera/video, runs the full
    perception → OCR → access control pipeline on every frame.

    Args:
        source:   Camera index (int) or video file path (str).
                  Defaults to config.CAMERA_SOURCE.
        headless: If True, don't call cv2.imshow (for server deployments).
    """
    if source is None:
        source = config.CAMERA_SOURCE

    logger.info("Opening video source: %s", source)
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        logger.error("Cannot open video source: %s", source)
        sys.exit(1)

    detector    = PlateDetector()
    controller  = AccessController()

    # Current overlay state — persists across frames for visual continuity
    last_event_color    = config.COLOR_NEUTRAL
    last_event_message  = "System ready — waiting for vehicle..."
    last_plate_text     = ""

    logger.info("Detection loop started. Press Q in the window to quit.")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                logger.info("End of video stream.")
                break

            # ── Detection ─────────────────────────────────────────────────────
            detections = detector.detect(frame)

            for det in detections:
                # ── Preprocessing ─────────────────────────────────────────────
                binary = preprocess(det.crop)

                # ── OCR ───────────────────────────────────────────────────────
                plate, raw_ocr = extract_plate(binary)
                if plate is None:
                    continue

                # ── Access Control ────────────────────────────────────────────
                event = controller.process(
                    plate=plate,
                    confidence=det.confidence,
                    ocr_raw=raw_ocr,
                )
                if event is None:
                    continue    # cooldown — no action

                # ── Update overlay state ──────────────────────────────────────
                last_event_color   = event.overlay_color
                last_event_message = event.display_message
                last_plate_text    = event.plate

                # Console alert for blacklisted plates
                if event.is_alert:
                    print("\n" + "!" * 60)
                    print(f"  SECURITY ALERT: {event.display_message}")
                    print("!" * 60 + "\n")

            # ── Render frame ──────────────────────────────────────────────────
            if not headless:
                annotated = detector.draw(
                    frame, detections,
                    plate_text=last_plate_text,
                    overlay_color=last_event_color,
                )
                _draw_hud(annotated, last_event_message, last_event_color)
                cv2.imshow("Smart Access Control", annotated)

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    logger.info("User pressed Q — shutting down.")
                    break

    finally:
        cap.release()
        if not headless:
            cv2.destroyAllWindows()


def _draw_hud(frame: np.ndarray, message: str, color: tuple) -> None:
    """Draw a status bar at the bottom of the frame."""
    h, w = frame.shape[:2]
    bar_h = 40
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, h - bar_h), (w, h), (30, 30, 30), -1)
    cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)

    cv2.putText(
        frame, message,
        (12, h - 12),
        cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2
    )
    timestamp = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
    cv2.putText(
        frame, timestamp,
        (w - 230, h - 12),
        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1
    )


def run_demo() -> None:
    """
    Demo mode: inject synthetic plate detections without a real camera.
    Useful for testing the DB + access logic without any hardware.
    """
    from unittest.mock import MagicMock
    import random

    logger.info("=== DEMO MODE — no camera required ===")

    controller = AccessController()
    plates = [
        "MH12AB1234",   # resident
        "MH12CD5678",   # resident
        "MH14ZZ9999",   # blacklisted
        "DL09XY7777",   # visitor
        "KA05MN3322",   # visitor
        "MH12AB1234",   # resident again → should be EXIT
    ]

    for plate in plates:
        logger.info("Simulating detection: %s", plate)
        event = controller.process(plate=plate, confidence=0.91, ocr_raw=plate)
        if event:
            logger.info("  → %s | gate=%s | msg='%s'",
                        event.access_type, event.gate_opened, event.display_message)
        else:
            logger.info("  → Skipped (cooldown)")
        time.sleep(2)

    logger.info("Demo complete. Check data/access_control.db for logs.")


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Access Control System")
    parser.add_argument("--source", help="Camera index or video file path.")
    parser.add_argument("--headless", action="store_true",
                        help="Run without OpenCV window (e.g. on a server).")
    parser.add_argument("--demo", action="store_true",
                        help="Run in demo mode without a camera.")
    parser.add_argument("--no-scheduler", action="store_true",
                        help="Disable the midnight report scheduler.")
    args = parser.parse_args()

    logger.info("Smart Access Control System starting...")

    # Initialise database
    init_db()
    logger.info("Database ready: %s", config.DB_PATH)

    # Start midnight report scheduler
    if not args.no_scheduler:
        start_scheduler()
        logger.info("Daily report scheduler running.")

    try:
        if args.demo:
            run_demo()
        else:
            source = int(args.source) if args.source and args.source.isdigit() else args.source
            run_camera_loop(source=source, headless=args.headless)
    except KeyboardInterrupt:
        logger.info("Interrupted by user.")
    finally:
        close_db()
        logger.info("Shutdown complete.")


if __name__ == "__main__":
    main()
