"""
api/schemas.py — Pydantic models for all API request/response bodies.
These are the contracts between the API and any client (dashboard, mobile app, gate controller).
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


# ── Request bodies ────────────────────────────────────────────────────────────

class ResidentCreate(BaseModel):
    plate_number: str = Field(..., example="MH12AB1234")
    owner_name:   str = Field(..., example="Rajan Mehta")
    flat_number:  str = Field(..., example="A-101")
    phone:        Optional[str] = Field(None, example="9876543210")
    vehicle_make: Optional[str] = Field(None, example="Maruti Swift")


class BlacklistCreate(BaseModel):
    plate_number: str = Field(..., example="MH14ZZ9999")
    reason:       str = Field(..., example="FIR #2026/1234")
    added_by:     str = Field("security_admin")


class PlateDetectRequest(BaseModel):
    plate_number: str  = Field(..., example="MH12AB1234")
    confidence:   float = Field(0.90, ge=0.0, le=1.0)
    ocr_raw:      Optional[str] = None


# ── Response bodies ───────────────────────────────────────────────────────────

class AccessEventResponse(BaseModel):
    plate:           str
    access_type:     str   # RESIDENT | VISITOR | BLACKLISTED
    direction:       str   # ENTRY | EXIT | UNKNOWN
    gate_opened:     bool
    display_message: str
    timestamp:       str
    log_id:          int
    is_alert:        bool


class ResidentResponse(BaseModel):
    id:           int
    plate_number: str
    owner_name:   str
    flat_number:  str
    phone:        Optional[str]
    vehicle_make: Optional[str]
    is_active:    int
    registered_at: str


class LogEntry(BaseModel):
    id:           Optional[int] = None
    plate_number: str
    access_type:  str
    direction:    str
    gate_opened:  int
    confidence:   Optional[float]
    ocr_raw:      Optional[str]
    timestamp:    str


class PaginatedLogs(BaseModel):
    total:    int
    page:     int
    per_page: int
    pages:    int
    items:    list[LogEntry]


class StatsResponse(BaseModel):
    total:       int
    residents:   int
    visitors:    int
    blacklisted: int
    entries:     int
    exits:       int
    date:        str


class HealthResponse(BaseModel):
    status:   str
    db_mode:  str
    ocr_engine: str
    version:  str = "1.0.0"
