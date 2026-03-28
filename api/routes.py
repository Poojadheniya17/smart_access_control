"""
api/routes.py — All API route handlers organised by domain.

Endpoints:
  GET  /health                      — system health check
  POST /detect                      — process a plate string → access decision
  POST /detect/image                — upload a plate image → full pipeline
  GET  /logs                        — paginated access log
  GET  /logs/stats                  — today's summary counts
  GET  /residents                   — list all residents
  POST /residents                   — add a new resident
  GET  /blacklist                   — list all blacklisted plates
  POST /blacklist                   — add a plate to the blacklist
"""

import io
import logging
from datetime import datetime
from typing import Optional

import numpy as np
from fastapi import APIRouter, HTTPException, UploadFile, File, Query
from PIL import Image

import config
from database import logger as db_logger
from logic.access_controller import AccessController
from detection.preprocessor import preprocess
from detection.ocr import extract_plate
from api.schemas import (
    AccessEventResponse, ResidentCreate, ResidentResponse,
    BlacklistCreate, LogEntry, PaginatedLogs, StatsResponse,
    HealthResponse, PlateDetectRequest
)

router = APIRouter()
controller = AccessController()
logger = logging.getLogger(__name__)


# ── Health ────────────────────────────────────────────────────────────────────

@router.get("/health", response_model=HealthResponse, tags=["System"])
def health_check():
    """Verify the API, database, and OCR engine are operational."""
    return HealthResponse(
        status="ok",
        db_mode=config.DB_MODE,
        ocr_engine=config.OCR_ENGINE,
    )


# ── Detection ─────────────────────────────────────────────────────────────────

@router.post("/detect", response_model=AccessEventResponse, tags=["Detection"])
def detect_plate(body: PlateDetectRequest):
    """
    Process a pre-validated plate string through the access control engine.
    Use this when you already have the plate text (e.g. from an upstream OCR service).
    """
    event = controller.process(
        plate=body.plate_number,
        confidence=body.confidence,
        ocr_raw=body.ocr_raw or body.plate_number,
    )
    if event is None:
        raise HTTPException(
            status_code=429,
            detail=f"Plate {body.plate_number} is in cooldown ({config.COOLDOWN_SECONDS}s). "
                   f"Duplicate detection suppressed."
        )
    return AccessEventResponse(
        plate=event.plate,
        access_type=event.access_type,
        direction=event.direction,
        gate_opened=event.gate_opened,
        display_message=event.display_message,
        timestamp=event.timestamp,
        log_id=event.log_id,
        is_alert=event.is_alert,
    )


@router.post("/detect/image", response_model=AccessEventResponse, tags=["Detection"])
async def detect_from_image(file: UploadFile = File(...)):
    """
    Upload a license plate image (JPG/PNG).
    Runs the full preprocessing → OCR → access control pipeline.
    Returns the access decision.
    """
    if file.content_type not in ("image/jpeg", "image/png", "image/jpg"):
        raise HTTPException(status_code=400, detail="Only JPG/PNG images accepted.")

    contents = await file.read()
    pil_img = Image.open(io.BytesIO(contents)).convert("RGB")
    frame = np.array(pil_img)[:, :, ::-1]   # RGB → BGR for OpenCV

    binary = preprocess(frame)
    plate, raw_ocr = extract_plate(binary)

    if not plate:
        raise HTTPException(
            status_code=422,
            detail=f"No valid plate detected. Raw OCR: '{raw_ocr}'. "
                   f"Ensure the image is a cropped plate region."
        )

    event = controller.process(plate=plate, confidence=0.90, ocr_raw=raw_ocr)
    if event is None:
        raise HTTPException(status_code=429, detail=f"{plate} is in cooldown.")

    return AccessEventResponse(
        plate=event.plate,
        access_type=event.access_type,
        direction=event.direction,
        gate_opened=event.gate_opened,
        display_message=event.display_message,
        timestamp=event.timestamp,
        log_id=event.log_id,
        is_alert=event.is_alert,
    )


# ── Logs ──────────────────────────────────────────────────────────────────────

@router.get("/logs", response_model=PaginatedLogs, tags=["Logs"])
def get_logs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    access_type: Optional[str] = Query(None, description="Filter: RESIDENT | VISITOR | BLACKLISTED")
):
    """Return paginated access log entries, newest first."""
    result = db_logger.get_logs_paginated(page=page, per_page=per_page, access_type=access_type)
    return result


@router.get("/logs/stats", response_model=StatsResponse, tags=["Logs"])
def get_stats():
    """Return today's access summary counts."""
    stats = db_logger.get_today_stats()
    return StatsResponse(
        total=stats.get("total") or 0,
        residents=stats.get("residents") or 0,
        visitors=stats.get("visitors") or 0,
        blacklisted=stats.get("blacklisted") or 0,
        entries=stats.get("entries") or 0,
        exits=stats.get("exits") or 0,
        date=datetime.utcnow().date().isoformat(),
    )


# ── Residents ─────────────────────────────────────────────────────────────────

@router.get("/residents", response_model=list[ResidentResponse], tags=["Residents"])
def list_residents():
    """Return all registered residents."""
    return db_logger.get_all_residents()


@router.post("/residents", response_model=dict, status_code=201, tags=["Residents"])
def add_resident(body: ResidentCreate):
    """Register a new resident vehicle."""
    if not config.PLATE_REGEX.match(body.plate_number.upper()):
        raise HTTPException(
            status_code=400,
            detail=f"Plate '{body.plate_number}' does not match expected format. "
                   f"Pattern: {config.PLATE_REGEX_STR}"
        )
    db_logger.add_resident(
        plate=body.plate_number,
        owner=body.owner_name,
        flat=body.flat_number,
        phone=body.phone or "",
        make=body.vehicle_make or "",
    )
    return {"message": f"Resident {body.owner_name} ({body.plate_number}) registered."}


# ── Blacklist ─────────────────────────────────────────────────────────────────

@router.get("/blacklist", response_model=list[dict], tags=["Blacklist"])
def list_blacklist():
    """Return all blacklisted plates."""
    return db_logger.get_all_blacklist()


@router.post("/blacklist", response_model=dict, status_code=201, tags=["Blacklist"])
def add_to_blacklist(body: BlacklistCreate):
    """Add a plate to the blacklist. Takes effect immediately on next detection."""
    db_logger.add_to_blacklist(
        plate=body.plate_number,
        reason=body.reason,
        added_by=body.added_by,
    )
    return {"message": f"Plate {body.plate_number} added to blacklist."}
