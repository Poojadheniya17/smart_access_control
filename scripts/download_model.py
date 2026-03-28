"""
scripts/download_model.py
Downloads a pretrained YOLOv8n license plate detector.
Run from project root: python scripts/download_model.py
"""

import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

MODEL_DIR = Path("models")
MODEL_PATH = MODEL_DIR / "plate_detector.pt"

MODEL_URL = (
    "https://github.com/Muhammad-Zeerak-Khan/Automatic-License-Plate-Recognition-using-YOLOv8"
    "/releases/download/v1.0/license_plate_detector.pt"
)


def download_with_progress(url, dest):
    print(f"Downloading → {dest}")
    def reporthook(count, block_size, total_size):
        if total_size > 0:
            pct = min(100, count * block_size * 100 // total_size)
            bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
            print(f"\r  [{bar}] {pct}%", end="", flush=True)
    urllib.request.urlretrieve(url, dest, reporthook)
    print(f"\n✓ {dest}  ({dest.stat().st_size / 1e6:.1f} MB)")


def main():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    if MODEL_PATH.exists():
        print(f"✓ Model already exists at {MODEL_PATH}")
        return

    print("=" * 55)
    print("  Smart Access Control — Model Downloader")
    print("=" * 55)

    try:
        download_with_progress(MODEL_URL, MODEL_PATH)
        print("\n✓ Fine-tuned plate detector ready.")
        print("  Ensure .env has: MODEL_PATH=./models/plate_detector.pt")

    except Exception as e:
        print(f"\n⚠  Primary download failed: {e}")
        print("  Falling back to vanilla YOLOv11n (auto-downloads on first run).")

        env_path = Path(".env")
        if env_path.exists():
            content = env_path.read_text()
            content = content.replace(
                "MODEL_PATH=./models/plate_detector.pt",
                "MODEL_PATH=yolo11n.pt"
            )
            env_path.write_text(content)
            print("  ✓ .env updated → MODEL_PATH=yolo11n.pt")
        else:
            print("  Manually set MODEL_PATH=yolo11n.pt in your .env")


if __name__ == "__main__":
    main()
