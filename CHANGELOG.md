# Changelog

All notable changes to Smart Access Control are documented here.

## [1.0.0] — 2026-03-28

### Added
- YOLOv11n fine-tuned license plate detector
- Tesseract OCR (PSM 7) with digit-zone correction (O→0, I→1, etc.)
- EasyOCR as configurable fallback OCR engine
- 4-layer architecture: Perception → Logic → Storage → Interface
- SQLite database with WAL mode (zero-setup, PostgreSQL-ready)
- PostgreSQL support via unified `db.py` connection manager
- Access state machine: resident, visitor, blacklist, entry/exit tracking
- 60-second cooldown deduplication
- 4-hour entry/exit detection window
- GateController with simulate, GPIO, serial, and webhook modes
- FastAPI REST API with 9 endpoints and Swagger UI
- Pydantic schemas for type-safe request/response contracts
- Streamlit real-time monitoring dashboard
- Live KPI cards, hourly traffic chart, donut breakdown, log table
- Resident management panel (add, list, deactivate)
- Blacklist management panel
- Automated midnight CSV export scheduler
- 18 unit and integration tests (pytest)
- GitHub Actions CI for Python 3.11 and 3.12
- Docker multi-stage build + docker-compose
- OCR accuracy benchmark script
- Database population script (200 entries, 7 days of realistic data)
- One-command setup verification script
- Demo webcam mode (bypasses YOLO for testing)

### Architecture decisions
- `execute_query()` abstraction handles SQLite `?` vs PostgreSQL `%s` placeholders
- Lazy model loading — YOLO weights load on first frame, not at import
- All SQL in `database/logger.py` — zero SQL in business logic
- Gate signal abstracted behind `GateController` — hardware-agnostic
