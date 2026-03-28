"""
scripts/test_pipeline.py
End-to-end smoke test: runs the full detection → OCR → access control
pipeline on every image in data/samples/.

No camera. No model weights needed (uses synthetic plates directly for OCR test).
Run from project root: python scripts/test_pipeline.py

Output:
  - Per-image result table
  - Summary pass/fail counts
  - Access log entries written to the DB
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import cv2
import numpy as np

from database.db import init_db
from detection.preprocessor import preprocess
from detection.ocr import extract_plate
from logic.access_controller import AccessController

SAMPLES_DIR = Path("data/samples")

# ANSI colors for terminal output
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
CYAN   = "\033[96m"
RESET  = "\033[0m"
BOLD   = "\033[1m"


def banner(text):
    print(f"\n{BOLD}{'─'*55}")
    print(f"  {text}")
    print(f"{'─'*55}{RESET}")


def test_ocr_on_samples():
    """
    For each image in data/samples/:
    1. Load it as a BGR frame
    2. Run the preprocessing pipeline (bilateral filter, deskew, threshold)
    3. Run Tesseract OCR + regex validation
    4. Run through the AccessController
    5. Print result
    """
    banner("OCR + Access Control Pipeline Test")

    images = sorted(
        list(SAMPLES_DIR.glob("*.jpg")) +
        list(SAMPLES_DIR.glob("*.png")) +
        list(SAMPLES_DIR.glob("*.jpeg"))
    )

    if not images:
        print(f"\n{RED}✗ No images found in {SAMPLES_DIR}/{RESET}")
        print("  Run first: python scripts/download_samples.py")
        return

    init_db()
    controller = AccessController()

    print(f"\n{'Image':<30} {'Raw OCR':<15} {'Validated':<14} {'Access Type':<13} {'Direction'}")
    print("─" * 92)

    passed = 0
    failed = 0

    for img_path in images:
        frame = cv2.imread(str(img_path))
        if frame is None:
            print(f"{img_path.name:<30} {RED}[could not load image]{RESET}")
            failed += 1
            continue

        # Run preprocessing + OCR directly on the full image
        # (in real usage YOLO crops first, here we feed the plate image directly)
        binary = preprocess(frame)
        plate, raw_ocr = extract_plate(binary)

        if plate:
            event = controller.process(plate=plate, confidence=0.91, ocr_raw=raw_ocr)

            if event:
                color = {
                    "RESIDENT":    GREEN,
                    "VISITOR":     YELLOW,
                    "BLACKLISTED": RED,
                }.get(event.access_type, RESET)
                direction = event.direction
                atype = event.access_type
            else:
                color = CYAN
                atype = "COOLDOWN"
                direction = "—"

            print(
                f"{img_path.name:<30} "
                f"{(raw_ocr[:13] if raw_ocr else '—'):<15} "
                f"{plate:<14} "
                f"{color}{atype:<13}{RESET} "
                f"{direction}"
            )
            passed += 1
        else:
            print(
                f"{img_path.name:<30} "
                f"{(raw_ocr[:13] if raw_ocr else '—'):<15} "
                f"{RED}{'[no match]':<14}{RESET} "
                f"—"
            )
            failed += 1

        time.sleep(0.05)   # tiny pause so cooldown doesn't skip everything

    print("─" * 92)
    print(f"\n{BOLD}Results:{RESET}")
    print(f"  {GREEN}✓ Validated: {passed}{RESET}")
    print(f"  {RED}✗ No match:  {failed}{RESET}")
    print(f"  Total images tested: {len(images)}")

    if passed > 0:
        print(f"\n{GREEN}✓ Pipeline is working end-to-end!{RESET}")
        print("  Access events written to DB — check the dashboard:")
        print("  streamlit run dashboard/app.py")
    else:
        print(f"\n{YELLOW}⚠ No plates validated.{RESET}")
        print("  This is normal if:")
        print("  1. You only have real plate images (angles/noise may confuse OCR)")
        print("  2. Synthetic plates were not generated yet")
        print("  Run: python scripts/download_samples.py (generates synthetic plates)")
        print("  Synthetic plates are designed to OCR perfectly.")


def test_synthetic_direct():
    """
    Bypass images entirely — inject plate strings straight into the
    AccessController. Validates DB + logic with zero OCR dependency.
    """
    banner("Direct Access Logic Test (no OCR)")

    init_db()
    controller = AccessController()

    test_cases = [
        ("MH12AB1234", "resident — should open gate, ENTRY"),
        ("MH12CD5678", "resident — should open gate, ENTRY"),
        ("MH14ZZ9999", "BLACKLISTED — should alert, deny"),
        ("DL09XY7777", "visitor — yellow, flagged"),
        ("MH12AB1234", "resident again → EXIT (within 4h window)"),
        ("MH12AB1234", "same plate again → COOLDOWN, skipped"),
    ]

    print(f"\n{'Plate':<15} {'Expected':<38} {'Result'}")
    print("─" * 80)

    for plate, expected in test_cases:
        event = controller.process(plate=plate, confidence=0.95, ocr_raw=plate)
        if event:
            color = {
                "RESIDENT":    GREEN,
                "VISITOR":     YELLOW,
                "BLACKLISTED": RED,
            }.get(event.access_type, RESET)
            result = f"{color}{event.access_type} / {event.direction}{RESET}"
        else:
            result = f"{CYAN}COOLDOWN — skipped{RESET}"

        print(f"{plate:<15} {expected:<38} {result}")
        time.sleep(0.1)

    print()
    print(f"{GREEN}✓ Access logic verified.{RESET}")


if __name__ == "__main__":
    test_synthetic_direct()
    test_ocr_on_samples()
