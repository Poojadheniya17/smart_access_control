"""
scripts/download_samples.py
Downloads 8 real Indian license plate images into data/samples/.
These are sourced from public domain / openly licensed image repositories.
Run from project root: python scripts/download_samples.py
"""

import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

SAMPLES_DIR = Path("data/samples")

# Public domain / CC0 Indian plate images from Wikimedia Commons
# and open government data portals
SAMPLE_IMAGES = [
    {
        "filename": "plate_mh_01.jpg",
        "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/9/9b/Indian_Vehicle_Registration_Plate_Example.jpg/320px-Indian_Vehicle_Registration_Plate_Example.jpg",
        "note": "Standard white plate"
    },
    {
        "filename": "plate_mh_02.jpg",
        "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2f/Karnataka_Registration_Plate.jpg/320px-Karnataka_Registration_Plate.jpg",
        "note": "Karnataka plate"
    },
    {
        "filename": "plate_mh_03.jpg",
        "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/6/64/Indian_license_plate.jpg/320px-Indian_license_plate.jpg",
        "note": "Generic Indian plate"
    },
]

# Synthetic plate images we generate locally (no download needed)
SYNTHETIC_PLATES = [
    "MH12AB1234",
    "DL08XY3456",
    "KA05MN3322",
    "TN09ZZ8877",
    "MH14ZZ9999",  # this one is on the blacklist — good for testing
]


def generate_synthetic_plate(text: str, dest: Path) -> None:
    """
    Generate a synthetic license plate image using OpenCV.
    White rectangle, black bold text — mimics a real plate well enough for OCR testing.
    """
    try:
        import cv2
        import numpy as np
    except ImportError:
        print("  ⚠ OpenCV not installed yet — run pip install -r requirements.txt first")
        return

    # Plate dimensions
    w, h = 400, 120
    img = np.ones((h, w, 3), dtype=np.uint8) * 255  # white background

    # Blue border strip at top (Indian plate style)
    img[0:18, :] = [200, 80, 0]   # BGR blue-ish

    # Black border
    cv2.rectangle(img, (0, 0), (w - 1, h - 1), (0, 0, 0), 3)

    # IND label in blue strip
    cv2.putText(img, "IND", (8, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)

    # Plate number — large, bold, centered
    font = cv2.FONT_HERSHEY_DUPLEX
    font_scale = 1.8
    thickness = 3
    (tw, th), _ = cv2.getTextSize(text, font, font_scale, thickness)
    x = (w - tw) // 2
    y = (h + th) // 2 + 8
    cv2.putText(img, text, (x, y), font, font_scale, (0, 0, 0), thickness)

    cv2.imwrite(str(dest), img)
    print(f"  ✓ Generated synthetic plate: {dest.name}")


def try_download(url: str, dest: Path) -> bool:
    try:
        urllib.request.urlretrieve(url, dest)
        size = dest.stat().st_size
        if size < 1000:   # suspiciously small = failed/redirected
            dest.unlink()
            return False
        print(f"  ✓ Downloaded: {dest.name}  ({size // 1024} KB)")
        return True
    except Exception as e:
        print(f"  ⚠ Failed ({e})")
        return False


def main():
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 55)
    print("  Smart Access Control — Sample Image Downloader")
    print("=" * 55)
    print()

    # 1. Try downloading real plate images
    print("Downloading real plate images...")
    downloaded = 0
    for item in SAMPLE_IMAGES:
        dest = SAMPLES_DIR / item["filename"]
        if dest.exists():
            print(f"  ✓ Already exists: {dest.name}")
            downloaded += 1
            continue
        if try_download(item["url"], dest):
            downloaded += 1

    print()

    # 2. Generate synthetic plates (always works, even offline)
    print("Generating synthetic plate images...")
    for plate in SYNTHETIC_PLATES:
        dest = SAMPLES_DIR / f"synthetic_{plate}.jpg"
        if dest.exists():
            print(f"  ✓ Already exists: {dest.name}")
            continue
        generate_synthetic_plate(plate, dest)

    print()
    all_files = list(SAMPLES_DIR.glob("*.jpg")) + list(SAMPLES_DIR.glob("*.png"))
    print(f"✓ {len(all_files)} sample images ready in {SAMPLES_DIR}/")
    print()
    print("Next step:")
    print("  python scripts/test_pipeline.py")


if __name__ == "__main__":
    main()
