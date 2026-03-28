"""
api/main.py — FastAPI application factory.

Run:
    uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

Interactive docs:
    http://localhost:8000/docs      (Swagger UI)
    http://localhost:8000/redoc     (ReDoc)
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database.db import init_db, close as close_db
from api.routes import router
import config

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    logger.info("API starting up — initialising database...")
    init_db()
    logger.info("Database ready (%s mode).", config.DB_MODE)
    yield
    close_db()
    logger.info("API shutdown complete.")


app = FastAPI(
    title="Smart Access Control API",
    description="""
## Smart Access Control System — REST API

AI-powered vehicle access control using YOLOv11n + Tesseract OCR.

### Key endpoints
- **POST /detect** — process a plate string → instant access decision
- **POST /detect/image** — upload a plate image → full OCR pipeline
- **GET /logs** — paginated access log with filtering
- **GET /logs/stats** — today's KPI counts
- **GET/POST /residents** — resident registry management
- **GET/POST /blacklist** — blacklist management

### Access types returned
| Type | Meaning | Gate |
|------|---------|------|
| `RESIDENT` | Plate in registry | Opens |
| `VISITOR` | Unknown plate | Stays closed, flagged |
| `BLACKLISTED` | Security threat | Stays closed, CRITICAL alert |
    """,
    version="1.0.0",
    contact={"name": "Smart Access Control"},
    lifespan=lifespan,
)

# CORS — allow Streamlit dashboard and any local client
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")


@app.get("/", tags=["System"])
def root():
    return {
        "service": "Smart Access Control API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/v1/health",
    }
