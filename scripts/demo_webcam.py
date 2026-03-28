"""
scripts/demo_webcam.py — Webcam demo that bypasses YOLO.

Instead of detecting a plate region with YOLO (which needs a fine-tuned model),
this captures the CENTRE CROP of each frame and runs OCR directly on it.

Perfect for demoing with a phone screen showing a plate image.

Usage:
    python scripts/demo_webcam.py

On screen you will see a green rectangle showing the crop zone.
Hold your phone with the plate centred inside that rectangle.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import cv2
import numpy as np
import time

from database.db import init_db
from detection.preprocessor import preprocess
from detection.ocr import extract_plate
from logic.access_controller import AccessController
import config

init_db()
controller = AccessController()

cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("Cannot open webcam")
    sys.exit(1)

# How often to attempt OCR (seconds) — avoids hammering Tesseract every frame
OCR_INTERVAL = 2.0
last_ocr_time = 0.0

last_plate      = ""
last_message    = "Align plate inside the GREEN box"
last_color      = config.COLOR_NEUTRAL

print("Demo webcam started — press Q to quit")
print("Hold your phone screen with a plate image centred in the green box")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    h, w = frame.shape[:2]

    # Centre crop — 60% width, 30% height — where user should aim the plate
    crop_x1 = int(w * 0.20)
    crop_x2 = int(w * 0.80)
    crop_y1 = int(h * 0.35)
    crop_y2 = int(h * 0.65)

    # Draw the target zone
    cv2.rectangle(frame, (crop_x1, crop_y1), (crop_x2, crop_y2), last_color, 2)
    cv2.putText(frame, "AIM PLATE HERE", (crop_x1 + 8, crop_y1 - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, last_color, 1)

    now = time.time()
    if now - last_ocr_time >= OCR_INTERVAL:
        last_ocr_time = now
        crop = frame[crop_y1:crop_y2, crop_x1:crop_x2]

        binary = preprocess(crop)
        plate, raw_ocr = extract_plate(binary)

        if plate:
            event = controller.process(plate=plate, confidence=0.90, ocr_raw=raw_ocr)
            if event:
                last_plate   = event.plate
                last_message = event.display_message
                last_color   = event.overlay_color
                print(f"[DETECTED] {event.access_type} | {event.plate} | {event.direction}")
                if event.is_alert:
                    print(f"!!! SECURITY ALERT: {event.plate} IS BLACKLISTED !!!")
            else:
                print(f"[COOLDOWN] {plate} — skipped")
        else:
            if raw_ocr:
                print(f"[OCR] Raw='{raw_ocr}' — no valid plate match")

    # HUD bar at bottom
    bar_y = h - 44
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, bar_y), (w, h), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)
    cv2.putText(frame, last_message, (12, h - 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.62, last_color, 2)
    if last_plate:
        cv2.putText(frame, last_plate, (crop_x1 + 4, crop_y2 + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, last_color, 2)

    cv2.imshow("Smart Access Control — Demo", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
print("Demo ended.")
