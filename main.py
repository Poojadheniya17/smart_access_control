"""
main.py — Smart Access Control System entrypoint.

Run:
    python main.py                    # live webcam
    python main.py --source video.mp4 # video file  
    python main.py --demo             # demo mode, no camera
    python main.py --headless         # no OpenCV window
"""

import argparse
import logging
import sys
import time
from datetime import datetime

import cv2
import numpy as np

import config
from database.db import init_db, close as close_db
from detection.detector import PlateDetector
from detection.preprocessor import preprocess
from detection.ocr import extract_plate
from logic.access_controller import AccessController
from utils.reporter import start_scheduler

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

# ── Key bindings for live demo (press in OpenCV window) ───────────────────────
DEMO_KEYS = {
    ord('1'): "MH12AB1234",   # resident
    ord('2'): "MH12CD5678",   # resident
    ord('3'): "DL08XY3456",   # resident
    ord('4'): "DL09XY7777",   # visitor
    ord('5'): "MH14ZZ9999",   # blacklisted
}


def run_camera_loop(source=None, headless: bool = False) -> None:
    if source is None:
        source = config.CAMERA_SOURCE

    logger.info("Opening video source: %s", source)
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        logger.error("Cannot open video source: %s", source)
        sys.exit(1)

    detector   = PlateDetector()
    controller = AccessController()

    last_color   = config.COLOR_NEUTRAL
    last_message = "System ready — press 1-5 to inject demo plates, Q to quit"
    last_plate   = ""

    logger.info("Detection loop started.")
    logger.info("Keyboard shortcuts (click OpenCV window first):")
    logger.info("  1=Resident(MH12AB1234)  2=Resident(MH12CD5678)  3=Resident(DL08XY3456)")
    logger.info("  4=Visitor(DL09XY7777)   5=Blacklisted(MH14ZZ9999)   Q=Quit")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                logger.info("End of video stream.")
                break

            detections = detector.detect(frame)

            for det in detections:
                binary = preprocess(det.crop)
                plate, raw_ocr = extract_plate(binary)
                if not plate:
                    continue
                event = controller.process(plate=plate, confidence=det.confidence, ocr_raw=raw_ocr)
                if event:
                    last_plate   = event.plate
                    last_message = event.display_message
                    last_color   = event.overlay_color
                    if event.is_alert:
                        print(f"\n{'!'*55}\n  SECURITY ALERT: {event.plate} IS BLACKLISTED\n{'!'*55}\n")

            if not headless:
                annotated = detector.draw(frame, detections, plate_text=last_plate, overlay_color=last_color)
                _draw_hud(annotated, last_message, last_color)
                _draw_key_hints(annotated)
                cv2.imshow("AccessIQ — Smart Access Control", annotated)

                key = cv2.waitKey(1) & 0xFF

                if key == ord('q'):
                    logger.info("User pressed Q — shutting down.")
                    break

                # ── Demo key injection ─────────────────────────────────────
                if key in DEMO_KEYS:
                    plate = DEMO_KEYS[key]
                    logger.info("Demo key pressed — injecting plate: %s", plate)
                    event = controller.process(plate=plate, confidence=0.95, ocr_raw=plate)
                    if event:
                        last_plate   = event.plate
                        last_message = event.display_message
                        last_color   = event.overlay_color
                        logger.info("Injected: %s → %s / %s", plate, event.access_type, event.direction)
                        if event.is_alert:
                            print(f"\n{'!'*55}\n  SECURITY ALERT: {plate} IS BLACKLISTED\n{'!'*55}\n")
                    else:
                        logger.info("Plate %s in cooldown — skipped.", plate)

    finally:
        cap.release()
        if not headless:
            cv2.destroyAllWindows()


def _draw_hud(frame: np.ndarray, message: str, color: tuple) -> None:
    h, w = frame.shape[:2]
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, h - 44), (w, h), (12, 16, 28), -1)
    cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)
    cv2.putText(frame, message, (12, h - 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.58, color, 2)
    ts = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
    cv2.putText(frame, ts, (w - 210, h - 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.48, (40, 60, 90), 1)


def _draw_key_hints(frame: np.ndarray) -> None:
    h, w = frame.shape[:2]
    hints = "1:Resident  2:Resident  3:Resident  4:Visitor  5:Blacklist  Q:Quit"
    cv2.putText(frame, hints, (8, 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.38, (40, 60, 90), 1)


def run_demo() -> None:
    logger.info("=== DEMO MODE — no camera required ===")
    controller = AccessController()
    plates = [
        ("MH12AB1234", "resident → ENTRY"),
        ("MH12CD5678", "resident → ENTRY"),
        ("MH14ZZ9999", "BLACKLISTED → DENY"),
        ("DL09XY7777", "visitor → flag"),
        ("KA05MN3322", "visitor → flag"),
        ("MH12AB1234", "resident → EXIT (4h window)"),
    ]
    for plate, desc in plates:
        logger.info("Simulating: %s (%s)", plate, desc)
        event = controller.process(plate=plate, confidence=0.91, ocr_raw=plate)
        if event:
            logger.info("  → %s | gate=%s | %s",
                        event.access_type, event.gate_opened, event.display_message)
            if event.is_alert:
                print(f"\n{'!'*55}\n  SECURITY ALERT: {plate} IS BLACKLISTED\n{'!'*55}\n")
        else:
            logger.info("  → Cooldown — skipped")
        time.sleep(2)
    logger.info("Demo complete. Open dashboard: streamlit run dashboard/app.py")


def main() -> None:
    parser = argparse.ArgumentParser(description="AccessIQ — Smart Access Control")
    parser.add_argument("--source", help="Camera index (0,1,...) or video file path")
    parser.add_argument("--headless", action="store_true", help="No OpenCV window")
    parser.add_argument("--demo",    action="store_true", help="Demo mode, no camera")
    parser.add_argument("--no-scheduler", action="store_true")
    args = parser.parse_args()

    logger.info("AccessIQ starting...")
    init_db()

    if not args.no_scheduler:
        start_scheduler()

    # Lower confidence for better detection with general model
    config.YOLO_CONF_THRESHOLD = 0.25

    try:
        if args.demo:
            run_demo()
        else:
            source = args.source
            if source and source.isdigit():
                source = int(source)
            run_camera_loop(source=source, headless=args.headless)
    except KeyboardInterrupt:
        logger.info("Interrupted.")
    finally:
        close_db()
        logger.info("Shutdown complete.")


if __name__ == "__main__":
    main()
