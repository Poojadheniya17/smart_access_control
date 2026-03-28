"""
database/logger.py — All read/write operations for access_logs,
residents_registry, and blacklist. Works with SQLite and PostgreSQL.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

from database.db import transaction, execute_query
import config

logger = logging.getLogger(__name__)


# ── RESIDENT REGISTRY ─────────────────────────────────────────────────────────

def is_resident(plate: str) -> bool:
    rows = execute_query(
        "SELECT 1 FROM residents_registry WHERE plate_number = ? AND is_active = 1",
        (plate.upper(),)
    )
    return len(rows) > 0


def get_resident_info(plate: str) -> Optional[dict]:
    rows = execute_query(
        "SELECT * FROM residents_registry WHERE plate_number = ? AND is_active = 1",
        (plate.upper(),)
    )
    return rows[0] if rows else None


def add_resident(plate: str, owner: str, flat: str,
                 phone: str = "", make: str = "") -> None:
    with transaction() as cur:
        cur.execute(
            """INSERT OR REPLACE INTO residents_registry
               (plate_number, owner_name, flat_number, phone, vehicle_make)
               VALUES (?, ?, ?, ?, ?)""",
            (plate.upper(), owner, flat, phone, make)
        )
    logger.info("Resident added: %s (%s, %s)", plate, owner, flat)


def get_all_residents() -> list[dict]:
    return execute_query(
        "SELECT * FROM residents_registry ORDER BY registered_at DESC"
    )


# ── BLACKLIST ─────────────────────────────────────────────────────────────────

def is_blacklisted(plate: str) -> bool:
    rows = execute_query(
        "SELECT 1 FROM blacklist WHERE plate_number = ?",
        (plate.upper(),)
    )
    return len(rows) > 0


def add_to_blacklist(plate: str, reason: str, added_by: str = "system") -> None:
    with transaction() as cur:
        cur.execute(
            "INSERT OR IGNORE INTO blacklist (plate_number, reason, added_by) VALUES (?, ?, ?)",
            (plate.upper(), reason, added_by)
        )
    logger.warning("BLACKLIST: %s added — %s", plate, reason)


def get_all_blacklist() -> list[dict]:
    return execute_query("SELECT * FROM blacklist ORDER BY added_at DESC")


# ── COOLDOWN ──────────────────────────────────────────────────────────────────

def is_in_cooldown(plate: str) -> bool:
    cutoff = (datetime.utcnow() - timedelta(seconds=config.COOLDOWN_SECONDS)).isoformat()
    rows = execute_query(
        "SELECT 1 FROM access_logs WHERE plate_number = ? AND timestamp > ?",
        (plate.upper(), cutoff)
    )
    return len(rows) > 0


# ── ENTRY / EXIT ──────────────────────────────────────────────────────────────

def determine_direction(plate: str) -> str:
    cutoff = (datetime.utcnow() - timedelta(hours=config.EXIT_WINDOW_HOURS)).isoformat()
    rows = execute_query(
        """SELECT direction FROM access_logs
           WHERE plate_number = ? AND timestamp > ?
           ORDER BY timestamp DESC LIMIT 1""",
        (plate.upper(), cutoff)
    )
    if rows and rows[0].get("direction") == "ENTRY":
        return "EXIT"
    return "ENTRY"


# ── ACCESS LOG WRITE ──────────────────────────────────────────────────────────

def log_access(plate: str, access_type: str, direction: str,
               gate_opened: bool = False, ocr_raw: str = "",
               confidence: float = 0.0) -> int:
    with transaction() as cur:
        cur.execute(
            """INSERT INTO access_logs
               (plate_number, access_type, direction, gate_opened, ocr_raw, confidence)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (plate.upper(), access_type, direction,
             1 if gate_opened else 0, ocr_raw, confidence)
        )
        row_id = cur.lastrowid or 0
    logger.info("ACCESS LOG | plate=%-12s type=%-11s dir=%-5s gate=%s",
                plate, access_type, direction, "OPEN" if gate_opened else "closed")
    return row_id


# ── DASHBOARD QUERIES ─────────────────────────────────────────────────────────

def get_recent_logs(limit: int = 50) -> list[dict]:
    return execute_query(
        """SELECT plate_number, access_type, direction, gate_opened,
                  confidence, timestamp
           FROM access_logs ORDER BY timestamp DESC LIMIT ?""",
        (limit,)
    )


def get_logs_for_export(date_str: str) -> list[dict]:
    return execute_query(
        """SELECT * FROM access_logs
           WHERE date(timestamp) = ? AND exported = 0
           ORDER BY timestamp""",
        (date_str,)
    )


def mark_logs_exported(ids: list[int]) -> None:
    if not ids:
        return
    placeholders = ",".join("?" * len(ids))
    with transaction() as cur:
        cur.execute(
            f"UPDATE access_logs SET exported = 1 WHERE id IN ({placeholders})",
            ids
        )


def get_today_stats() -> dict:
    today = datetime.utcnow().date().isoformat()
    rows = execute_query(
        """SELECT
             COUNT(*) AS total,
             SUM(CASE WHEN access_type='RESIDENT'    THEN 1 ELSE 0 END) AS residents,
             SUM(CASE WHEN access_type='VISITOR'     THEN 1 ELSE 0 END) AS visitors,
             SUM(CASE WHEN access_type='BLACKLISTED' THEN 1 ELSE 0 END) AS blacklisted,
             SUM(CASE WHEN direction='ENTRY'         THEN 1 ELSE 0 END) AS entries,
             SUM(CASE WHEN direction='EXIT'          THEN 1 ELSE 0 END) AS exits
           FROM access_logs WHERE date(timestamp) = ?""",
        (today,)
    )
    return rows[0] if rows else {}


def get_logs_paginated(page: int = 1, per_page: int = 20,
                       access_type: str = None) -> dict:
    """Paginated log fetch for the API layer."""
    offset = (page - 1) * per_page
    base = "FROM access_logs"
    params = []
    if access_type:
        base += " WHERE access_type = ?"
        params.append(access_type.upper())

    total_rows = execute_query(f"SELECT COUNT(*) AS cnt {base}", params)
    total = total_rows[0].get("cnt", 0) if total_rows else 0

    rows = execute_query(
        f"SELECT * {base} ORDER BY timestamp DESC LIMIT ? OFFSET ?",
        params + [per_page, offset]
    )
    return {
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": max(1, (total + per_page - 1) // per_page),
        "items": rows
    }
