"""
scripts/setup.py — One-command project setup.

Checks all dependencies, downloads the model, seeds the DB,
and verifies the full pipeline is working.

Run from project root (after activating venv):
    python scripts/setup.py
"""

import sys
import subprocess
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# ← ADD THESE TWO LINES:
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

steps_passed = 0
steps_failed = 0


def check(label: str, fn):
    global steps_passed, steps_failed
    print(f"  Checking {label}... ", end="", flush=True)
    try:
        result = fn()
        print(f"{GREEN}✓{RESET}" + (f" {result}" if result else ""))
        steps_passed += 1
        return True
    except Exception as e:
        print(f"{RED}✗ {e}{RESET}")
        steps_failed += 1
        return False


def check_python():
    v = sys.version_info
    if v.major < 3 or (v.major == 3 and v.minor < 11):
        raise RuntimeError(f"Python 3.11+ required (got {v.major}.{v.minor})")
    return f"Python {v.major}.{v.minor}.{v.micro}"


def check_tesseract():
    path = shutil.which("tesseract")
    if not path:
        # Check common Windows path
        win_path = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
        if win_path.exists():
            return f"Found at {win_path}"
        raise RuntimeError(
            "Tesseract not found. Install from:\n"
            "    macOS:   brew install tesseract\n"
            "    Ubuntu:  sudo apt-get install tesseract-ocr\n"
            "    Windows: https://github.com/UB-Mannheim/tesseract/wiki"
        )
    return path


def check_imports():
    missing = []
    for pkg in ["cv2", "ultralytics", "pytesseract", "streamlit", "fastapi", "uvicorn"]:
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
    if missing:
        raise RuntimeError(
            f"Missing packages: {', '.join(missing)}\n"
            "    Run: pip install -r requirements.txt"
        )
    return f"{6 - len(missing)}/6 packages OK"


def check_env():
    env_path = Path(".env")
    if not env_path.exists():
        import shutil
        shutil.copy(".env.example", ".env")
        return "Created from .env.example"
    return "Already exists"


def check_model():
    from pathlib import Path
    import os
    from dotenv import load_dotenv
    load_dotenv()
    model_path = Path(os.getenv("MODEL_PATH", "./models/plate_detector.pt"))
    if model_path.exists():
        size_mb = model_path.stat().st_size / 1e6
        return f"{model_path} ({size_mb:.1f} MB)"
    # Try auto-download
    print(f"\n    Model not found at {model_path} — downloading...", end="")
    result = subprocess.run(
        [sys.executable, "scripts/download_model.py"],
        capture_output=True, text=True
    )
    if model_path.exists():
        return "Downloaded successfully"
    raise RuntimeError(f"Model download failed: {result.stdout[-200:]}")


def check_db():
    from database.db import init_db
    init_db()
    return "Schema applied"


def check_pipeline():
    # Load .env FIRST so TESSERACT_PATH is available before importing config
    from dotenv import load_dotenv
    load_dotenv(Path(".env"))
    
    import config
    if config.TESSERACT_PATH:
        import pytesseract
        pytesseract.pytesseract.tesseract_cmd = str(config.TESSERACT_PATH)

    from database.db import init_db
    from detection.preprocessor import preprocess
    from detection.ocr import extract_plate
    from logic.access_controller import AccessController
    import numpy as np, cv2

    init_db()
    img = np.ones((80, 400, 3), dtype=np.uint8) * 255
    cv2.putText(img, "MH12AB1234", (18, 58), cv2.FONT_HERSHEY_DUPLEX, 1.55, (0,0,0), 3)
    binary = preprocess(img)
    plate, _ = extract_plate(binary)
    if plate != "MH12AB1234":
        raise RuntimeError(f"OCR returned '{plate}' instead of 'MH12AB1234'")
    ctrl = AccessController()
    config.COOLDOWN_SECONDS = 0
    event = ctrl.process("MH12AB1234", 0.95)
    if not event or event.access_type != "RESIDENT":
        raise RuntimeError("Access controller did not return RESIDENT event")
    return "OCR + access logic verified"


def main():
    print(f"\n{BOLD}{'═'*55}")
    print("  Smart Access Control — Setup Verification")
    print(f"{'═'*55}{RESET}\n")

    check("Python version",     check_python)
    check("Tesseract OCR",      check_tesseract)
    check("Python packages",    check_imports)
    check(".env file",          check_env)
    check("Model weights",      check_model)
    check("Database schema",    check_db)
    check("Full pipeline",      check_pipeline)

    print(f"\n{'─'*55}")
    print(f"  {GREEN}Passed: {steps_passed}{RESET}   {RED}Failed: {steps_failed}{RESET}")

    if steps_failed == 0:
        print(f"\n{GREEN}{BOLD}✓ Everything is ready!{RESET}")
        print("\nStart the system:")
        print("  Terminal 1: python main.py --demo")
        print("  Terminal 2: streamlit run dashboard/app.py")
        print("  Terminal 3: uvicorn api.main:app --reload")
        print("  API docs  : http://localhost:8000/docs\n")
    else:
        print(f"\n{YELLOW}Fix the {steps_failed} failed check(s) above and re-run.{RESET}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
