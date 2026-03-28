"""
scripts/benchmark.py — OCR accuracy and speed benchmark.

Tests both Tesseract and EasyOCR on synthetic plates.
Produces a results table you can paste into your README.

Run from project root:
    python scripts/benchmark.py
    python scripts/benchmark.py --engine tesseract
    python scripts/benchmark.py --engine easyocr
    python scripts/benchmark.py --engine both
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

# ADD THESE RIGHT HERE — before any other imports:
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

import cv2
# ... rest of file continues unchanged
import sys
import time
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import cv2
import numpy as np

from detection.preprocessor import preprocess
from detection.ocr import _validate

# ── Synthetic test cases ──────────────────────────────────────────────────────
# (plate_text, ocr_difficulty, expected_result)
TEST_CASES = [
    # Clean synthetic plates — should be 100% accurate
    ("MH12AB1234", "clean",   "MH12AB1234"),
    ("DL08XY3456", "clean",   "DL08XY3456"),
    ("KA05MN3322", "clean",   "KA05MN3322"),
    ("TN09ZZ8877", "clean",   "TN09ZZ8877"),
    ("MH14ZZ9999", "clean",   "MH14ZZ9999"),
    # OCR confusion cases — test digit-zone correction
    ("MHO2AB1234", "noisy",   "MH02AB1234"),   # O→0
    ("DLO8XY3456", "noisy",   "DL08XY3456"),   # O→0
    ("MH12AB123I", "noisy",   "MH12AB1231"),   # I→1
    ("TNO9ZZ8877", "noisy",   "TN09ZZ8877"),   # O→0
]

GREEN = "\033[92m"
RED   = "\033[91m"
CYAN  = "\033[96m"
BOLD  = "\033[1m"
RESET = "\033[0m"


def make_plate_image(text: str, noise: bool = False) -> np.ndarray:
    """Generate synthetic plate image, optionally with noise."""
    img = np.ones((80, 400, 3), dtype=np.uint8) * 255
    # Blue IND strip
    img[0:16, :] = [200, 80, 0]
    cv2.rectangle(img, (0, 0), (399, 79), (0, 0, 0), 2)
    cv2.putText(img, text, (18, 58), cv2.FONT_HERSHEY_DUPLEX, 1.55, (0, 0, 0), 3)
    if noise:
        noise_arr = np.random.randint(0, 35, img.shape, dtype=np.uint8)
        img = cv2.add(img, noise_arr)
        img = cv2.GaussianBlur(img, (3, 3), 0)
    return img


def run_tesseract(binary: np.ndarray) -> tuple[str, float]:
    import pytesseract
    from PIL import Image
    import config
    if config.TESSERACT_PATH:
        pytesseract.pytesseract.tesseract_cmd = str(config.TESSERACT_PATH)
    cfg = r"--oem 3 --psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    t0 = time.perf_counter()
    raw = pytesseract.image_to_string(Image.fromarray(binary), config=cfg).strip().upper()
    elapsed = (time.perf_counter() - t0) * 1000
    import re
    cleaned = re.sub(r"[^A-Z0-9]", "", raw)
    return cleaned, elapsed


def run_easyocr(binary: np.ndarray) -> tuple[str, float]:
    import easyocr, re
    reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    t0 = time.perf_counter()
    results = reader.readtext(binary, detail=1, paragraph=False)
    elapsed = (time.perf_counter() - t0) * 1000
    raw = max(results, key=lambda r: r[2])[1].strip().upper() if results else ""
    cleaned = re.sub(r"[^A-Z0-9]", "", raw)
    return cleaned, elapsed


def benchmark(engine: str):
    print(f"\n{BOLD}{'═'*72}")
    print(f"  Benchmark: {engine.upper()}")
    print(f"{'═'*72}{RESET}\n")
    print(f"{'Plate':<15} {'Difficulty':<10} {'Raw OCR':<15} {'Validated':<14} {'Time (ms)':<10} {'Result'}")
    print("─" * 80)

    correct = 0
    total   = 0
    times   = []

    for plate_text, difficulty, expected in TEST_CASES:
        noisy = difficulty == "noisy"
        img = make_plate_image(plate_text, noise=noisy)
        binary = preprocess(img)

        try:
            if engine == "tesseract":
                raw, ms = run_tesseract(binary)
            else:
                raw, ms = run_easyocr(binary)
        except Exception as e:
            print(f"{plate_text:<15} {difficulty:<10} {'ERROR':<15} {'—':<14} {'—':<10} {RED}FAIL — {e}{RESET}")
            total += 1
            continue

        validated = _validate(raw)
        times.append(ms)
        total += 1

        if validated == expected:
            correct += 1
            result_str = f"{GREEN}PASS{RESET}"
        else:
            result_str = f"{RED}FAIL (got {validated or 'None'}){RESET}"

        print(f"{plate_text:<15} {difficulty:<10} {(raw[:13] if raw else '—'):<15} "
              f"{(validated or '—'):<14} {ms:<10.1f} {result_str}")

    accuracy = (correct / total * 100) if total else 0
    avg_ms   = sum(times) / len(times) if times else 0

    print("─" * 80)
    print(f"\n{BOLD}Results — {engine.upper()}{RESET}")
    print(f"  Accuracy : {GREEN if accuracy >= 80 else RED}{accuracy:.1f}%{RESET}  ({correct}/{total})")
    print(f"  Avg time : {avg_ms:.1f} ms per plate")
    print(f"  Min/Max  : {min(times):.1f} ms / {max(times):.1f} ms")
    return {"engine": engine, "accuracy": accuracy, "avg_ms": avg_ms, "correct": correct, "total": total}


def main():
    parser = argparse.ArgumentParser(description="Benchmark OCR engines")
    parser.add_argument("--engine", choices=["tesseract", "easyocr", "both"],
                        default="tesseract")
    args = parser.parse_args()

    from database.db import init_db
    init_db()

    results = []
    if args.engine in ("tesseract", "both"):
        results.append(benchmark("tesseract"))
    if args.engine in ("easyocr", "both"):
        results.append(benchmark("easyocr"))

    if len(results) == 2:
        print(f"\n{BOLD}{'═'*50}")
        print("  COMPARISON SUMMARY")
        print(f"{'═'*50}{RESET}")
        print(f"{'Engine':<12} {'Accuracy':<12} {'Avg ms':<12} {'Winner'}")
        print("─" * 48)
        for r in results:
            acc_str = f"{r['accuracy']:.1f}%"
            ms_str  = f"{r['avg_ms']:.1f}"
            print(f"{r['engine']:<12} {acc_str:<12} {ms_str:<12}")
        winner_acc = max(results, key=lambda r: r['accuracy'])
        winner_spd = min(results, key=lambda r: r['avg_ms'])
        print(f"\n  Best accuracy : {GREEN}{winner_acc['engine']}{RESET} ({winner_acc['accuracy']:.1f}%)")
        print(f"  Fastest       : {GREEN}{winner_spd['engine']}{RESET} ({winner_spd['avg_ms']:.1f} ms avg)")
        print(f"\n  Recommendation: {'tesseract' if winner_spd['engine']=='tesseract' else 'easyocr'} "
              f"for real-time edge deployment (speed priority)")
        print()
        print("  Paste this into your README:")
        print()
        print("  | Engine | Accuracy | Avg latency |")
        print("  |--------|----------|-------------|")
        for r in results:
            print(f"  | {r['engine'].capitalize():<7}| {r['accuracy']:>5.1f}%  | {r['avg_ms']:>7.1f} ms  |")


if __name__ == "__main__":
    main()
