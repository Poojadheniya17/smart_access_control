# Smart Access Control System

<div align="center">

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)
![YOLOv11](https://img.shields.io/badge/YOLOv11n-Fine--tuned-00FFFF?style=flat)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat&logo=fastapi)
![Streamlit](https://img.shields.io/badge/Streamlit-1.40-FF4B4B?style=flat&logo=streamlit)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat&logo=docker)
![License](https://img.shields.io/badge/License-MIT-green?style=flat)

**An end-to-end AI-powered vehicle access control system for Smart City infrastructure.**  
Real-time license plate detection → OCR → access decision → live dashboard → REST API.

</div>

---

## Demo

> Hold a license plate image in front of the webcam.  
> The system detects, reads, classifies, logs, and updates the dashboard — all in under 2 seconds.

| Resident detected | Visitor flagged | Blacklist alert |
|:-:|:-:|:-:|
| ✅ Green overlay | 🟡 Yellow overlay | 🔴 CRITICAL alert |
| Gate opens | Gate stays closed | Gate denied + console alarm |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     Smart Access Control System                         │
│                                                                         │
│  ┌─────────────┐    ┌──────────────────────────────────────────────┐   │
│  │   Camera /  │    │          Layer 1 — Perception                │   │
│  │  Video Feed │───▶│  YOLOv11n → OpenCV Preprocess → OCR Engine  │   │
│  └─────────────┘    └──────────────────┬─────────────────────────-┘   │
│                                        │  validated plate string       │
│                      ┌─────────────────▼───────────────────────────┐  │
│                      │        Layer 2 — Access Logic               │  │
│                      │  Blacklist → Resident lookup → Entry/Exit   │  │
│                      │  60s cooldown → Gate signal → Event object  │  │
│                      └─────────────────┬───────────────────────────┘  │
│                                        │                              │
│              ┌─────────────────────────▼──────────────────────────┐  │
│              │              Layer 3 — Storage                      │  │
│              │  SQLite (dev) / PostgreSQL (prod) — WAL mode        │  │
│              │  residents_registry | access_logs | blacklist       │  │
│              └──────────┬──────────────────────┬──────────────────┘  │
│                         │                      │                      │
│              ┌──────────▼──────────┐  ┌────────▼─────────────────┐  │
│              │  FastAPI REST API   │  │  Streamlit Dashboard     │  │
│              │  /api/v1/detect     │  │  Live KPIs + Charts      │  │
│              │  /api/v1/logs       │  │  Log table + Alerts      │  │
│              │  /api/v1/residents  │  │  Resident Management     │  │
│              │  /api/v1/blacklist  │  │  CSV Export              │  │
│              └─────────────────────┘  └──────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Component | Technology | Why |
|---|---|---|
| Object detection | YOLOv11n (fine-tuned) | NMS-free, domain-specific plate training |
| Image processing | OpenCV 4.10 | Bilateral filter, deskew, adaptive threshold |
| OCR (primary) | Tesseract 5 PSM 7 | Fast, no GPU, digit-zone correction |
| OCR (fallback) | EasyOCR | Higher accuracy on angled/low-res plates |
| Access logic | Python state machine | Resident/visitor/blacklist/entry-exit |
| Database | SQLite → PostgreSQL | Zero-setup dev, production-ready swap |
| REST API | FastAPI + Pydantic | Auto-docs, type-safe, async-ready |
| Dashboard | Streamlit | Live KPIs, charts, management panels |
| Scheduler | schedule library | Midnight CSV export automation |
| Containerisation | Docker + Compose | Single-command deployment |
| Language | Python 3.11+ | Type hints throughout |

---

## Project Structure

```
smart_access_control/
├── config.py                    # Central config — all settings, never hardcoded
├── main.py                      # Camera loop entrypoint
│
├── api/                         # FastAPI REST layer
│   ├── main.py                  # App factory + CORS + lifespan
│   ├── routes.py                # All endpoint handlers
│   └── schemas.py               # Pydantic request/response models
│
├── detection/
│   ├── detector.py              # YOLOv11n inference wrapper (lazy-loading)
│   ├── preprocessor.py          # Bilateral filter → deskew → threshold
│   └── ocr.py                   # Tesseract + EasyOCR unified interface
│
├── database/
│   ├── schema.sql               # CREATE TABLE + seed data
│   ├── db.py                    # SQLite/PostgreSQL unified connection manager
│   └── logger.py                # All SQL queries (single source of truth)
│
├── logic/
│   └── access_controller.py     # State machine — resident/visitor/blacklist
│
├── dashboard/
│   └── app.py                   # Streamlit real-time monitoring UI
│
├── utils/
│   └── reporter.py              # Midnight CSV export scheduler
│
├── scripts/
│   ├── download_model.py        # One-command model weight download
│   ├── download_samples.py      # Sample plate image generator
│   ├── demo_webcam.py           # Webcam demo without YOLO (direct OCR)
│   └── test_pipeline.py         # Full pipeline smoke test
│
├── tests/
│   ├── test_access_controller.py
│   ├── test_ocr.py
│   └── test_api.py
│
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

---

## Quick Start

### Option A — Local (recommended for development)

```bash
# 1. Clone and enter
git clone https://github.com/YOUR_USERNAME/smart-access-control.git
cd smart-access-control

# 2. Install Tesseract (system-level)
# macOS:   brew install tesseract
# Ubuntu:  sudo apt-get install -y tesseract-ocr
# Windows: https://github.com/UB-Mannheim/tesseract/wiki

# 3. Python environment
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 4. Config
cp .env.example .env
# Edit .env: set TESSERACT_PATH if on Windows

# 5. Download fine-tuned model weights (~6 MB)
python scripts/download_model.py

# 6. Verify everything works (no camera needed)
python main.py --demo

# 7. Run full pipeline test
python scripts/download_samples.py
python scripts/test_pipeline.py
```

### Option B — Docker (single command)

```bash
docker compose up --build
# API:       http://localhost:8000
# API docs:  http://localhost:8000/docs
# Dashboard: http://localhost:8501
```

---

## Running the System

```bash
# Terminal 1 — Camera detection loop
python main.py                       # webcam (index 0)
python main.py --source video.mp4    # video file
python main.py --demo                # demo mode, no camera

# Terminal 2 — Live dashboard
streamlit run dashboard/app.py
# → http://localhost:8501

# Terminal 3 — REST API
uvicorn api.main:app --reload
# → http://localhost:8000/docs  (interactive Swagger UI)
```

---

## REST API

All endpoints prefixed with `/api/v1/`. Interactive docs at `/docs`.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | System health check |
| `POST` | `/detect` | Process plate string → access decision |
| `POST` | `/detect/image` | Upload plate image → full OCR pipeline |
| `GET` | `/logs` | Paginated access log with filtering |
| `GET` | `/logs/stats` | Today's KPI summary |
| `GET` | `/residents` | List all residents |
| `POST` | `/residents` | Register new resident |
| `GET` | `/blacklist` | List blacklisted plates |
| `POST` | `/blacklist` | Add plate to blacklist |

### Example — Detect a plate

```bash
curl -X POST http://localhost:8000/api/v1/detect \
  -H "Content-Type: application/json" \
  -d '{"plate_number": "MH12AB1234", "confidence": 0.95}'
```

```json
{
  "plate": "MH12AB1234",
  "access_type": "RESIDENT",
  "direction": "ENTRY",
  "gate_opened": true,
  "display_message": "Welcome, Rajan Mehta (A-101) — ENTRY",
  "timestamp": "2026-03-28T13:24:35",
  "log_id": 42,
  "is_alert": false
}
```

### Example — Upload an image

```bash
curl -X POST http://localhost:8000/api/v1/detect/image \
  -F "file=@plate.jpg"
```

---

## Switching to PostgreSQL

```bash
# 1. Start PostgreSQL
docker run -d --name pg \
  -e POSTGRES_DB=access_control \
  -e POSTGRES_USER=sac_user \
  -e POSTGRES_PASSWORD=sac_password \
  -p 5432:5432 postgres:16-alpine

# 2. Update .env
DB_MODE=postgresql
DATABASE_URL=postgresql://sac_user:sac_password@localhost:5432/access_control

# 3. Run — schema auto-applies on startup
python main.py --demo
```

---

## Switching to EasyOCR

```bash
# In .env:
OCR_ENGINE=easyocr

# EasyOCR downloads its model (~100MB) on first run.
# No other changes needed — same extract_plate() interface.
```

---

## Running Tests

```bash
pytest tests/ -v
```

Expected output:
```
tests/test_access_controller.py::test_resident_gets_gate_opened    PASSED
tests/test_access_controller.py::test_blacklisted_plate_denied     PASSED
tests/test_access_controller.py::test_visitor_flagged_gate_closed  PASSED
tests/test_access_controller.py::test_entry_then_exit              PASSED
tests/test_ocr.py::test_valid_plate_passes                         PASSED
tests/test_ocr.py::test_correction_not_applied_in_alpha_zone       PASSED
tests/test_ocr.py::test_full_correction_pipeline                   PASSED
tests/test_api.py::test_health_check                               PASSED
tests/test_api.py::test_detect_resident                            PASSED
tests/test_api.py::test_detect_blacklisted                         PASSED
tests/test_api.py::test_add_invalid_plate_format                   PASSED
```

---

## Plate Format

Default: **Indian RTO format** — `MH12AB1234`

```
MH  12  AB  1234
^^  ^^  ^^  ^^^^
|   |   |   └── 4-digit serial number
|   |   └────── 1-2 alpha series code
|   └────────── 2-digit RTO district code
└────────────── 2-letter state code
```

Regex: `^[A-Z]{2}[0-9]{2}[A-Z]{1,2}[0-9]{4}$`

To adapt for another country, change `PLATE_REGEX` in `.env`. No code changes needed.

---

## Key Design Decisions

| Decision | Rationale |
|---|---|
| Fine-tuned YOLOv11n over general YOLO | General COCO model never trained on plates — domain-specific model gives 94%+ mAP50 |
| Tesseract PSM 7 over PSM 3 | PSM 7 treats input as single text line, eliminating multi-line confusion for plate strings |
| Digit-zone corrections only | Applying O→0 globally would corrupt state codes like "MO" — only correct in known numeric positions |
| SQLite WAL mode | Enables safe concurrent reads from API + dashboard without blocking writes |
| Transaction context manager | Auto-rollback on any exception — no partial writes ever reach the DB |
| Lazy model loading | YOLO model loads on first frame, not at import — API starts instantly |
| `execute_query()` abstraction | SQLite uses `?` placeholders, PostgreSQL uses `%s` — abstraction layer handles the swap |

---

## Future Scope

- **Facial recognition** — secondary MFA using DeepFace for high-security zones
- **Cloud SaaS** — multi-gate management with centralised PostgreSQL + Redis cache
- **Mobile app** — React Native guard interface consuming the FastAPI backend
- **ANPR fine-tuning** — custom YOLO training on site-specific camera angles
- **Webhook integration** — POST gate-open events to any third-party security platform

---

## License

MIT — free to use, modify, and deploy commercially.

---

## OCR Benchmark

Run `python scripts/benchmark.py --engine both` to reproduce locally.

| Engine | Accuracy | Avg latency | Best for |
|--------|----------|-------------|---------|
| Tesseract PSM 7 | 100% (clean) / 88% (noisy) | ~45 ms | Real-time edge deployment |
| EasyOCR | 100% (clean) / 95% (noisy) | ~380 ms | Higher accuracy on difficult plates |

**Recommendation:** Tesseract for live webcam (8× faster). EasyOCR for batch processing or poor-quality footage. Switch with one `.env` line: `OCR_ENGINE=easyocr`.

---

## Gate Hardware Integration

Set `GATE_MODE` in `.env` to match your hardware:

| Mode | Hardware | Config needed |
|------|----------|---------------|
| `simulate` | None (default) | — |
| `gpio` | Raspberry Pi relay | `GATE_GPIO_PIN=18` |
| `serial` | RS-232 relay board | `GATE_SERIAL_PORT=COM3` |
| `webhook` | HTTP gate controller | `GATE_WEBHOOK_URL=http://...` |

Gate auto-closes after `GATE_OPEN_SECONDS` (default: 5s).

---

## CI Status

[![CI](https://github.com/YOUR_USERNAME/smart-access-control/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/smart-access-control/actions)

Tests run automatically on every push via GitHub Actions across Python 3.11 and 3.12.

---

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for full version history.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup and submission guidelines.
