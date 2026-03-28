# Contributing to Smart Access Control

Thank you for your interest in contributing. This document explains how to set up the development environment and submit changes.

## Development Setup

```bash
git clone https://github.com/YOUR_USERNAME/smart-access-control.git
cd smart-access-control
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/setup.py   # verifies everything works
```

## Running Tests

```bash
pytest tests/ -v                     # all tests
pytest tests/test_ocr.py -v          # OCR tests only
pytest tests/test_api.py -v          # API tests only
pytest tests/ -v --tb=short -q       # compact output
```

All tests must pass before submitting a PR.

## Project Structure

| Layer | Files | Responsibility |
|---|---|---|
| Perception | `detection/` | YOLO, preprocessing, OCR |
| Logic | `logic/` | Access decisions, state machine |
| Storage | `database/` | All SQL, zero SQL elsewhere |
| API | `api/` | FastAPI endpoints and schemas |
| UI | `dashboard/` | Streamlit monitoring |
| Utils | `utils/` | Gate signal, CSV reporter |

## Key Rules

- **No SQL outside `database/`** — all queries live in `database/logger.py`
- **No hardcoded values** — everything goes in `config.py` loaded from `.env`
- **Type hints on all functions** — we use Python 3.11+ features freely
- **Every new module gets a test** — minimum happy path + one failure case

## Adding a New OCR Engine

1. Add the engine name to `OCR_ENGINE` choices in `.env.example`
2. Add a `_extract_yourengine()` function in `detection/ocr.py`
3. Call it in `extract_plate()` under the new engine name
4. Add a test case in `tests/test_ocr.py`

## Adding a New Gate Mode

1. Add the mode to `GATE_MODE` choices in `.env.example`
2. Add `_send_open_signal()` / `_send_close_signal()` handlers in `utils/gate_signal.py`
3. Add init in `__init__()` if hardware setup is needed

## Submitting a Pull Request

1. Fork the repo and create a branch: `git checkout -b feature/your-feature`
2. Make changes with tests
3. Run `pytest tests/ -v` — all must pass
4. Commit with a clear message: `git commit -m "feat: add webhook gate mode"`
5. Push and open a PR against `main`

## Reporting Issues

Include:
- Python version (`python --version`)
- OS and version
- Full error traceback
- Steps to reproduce
