"""
logic/access_controller.py — Core access decision engine.

Given a validated plate string, it:
  1. Checks blacklist (highest priority)
  2. Checks resident registry
  3. Determines entry vs exit direction
  4. Sends gate signal via GateController
  5. Writes the access log
  6. Returns an AccessEvent with everything the UI needs
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime

from database import logger as db_logger
from utils.gate_signal import get_gate
import config

logger = logging.getLogger(__name__)


@dataclass
class AccessEvent:
    plate:           str
    access_type:     str        # RESIDENT | VISITOR | BLACKLISTED
    direction:       str        # ENTRY | EXIT | UNKNOWN
    gate_opened:     bool
    overlay_color:   tuple
    display_message: str
    resident_info:   dict = field(default_factory=dict)
    timestamp:       str  = field(default_factory=lambda: datetime.utcnow().isoformat())
    log_id:          int  = 0

    @property
    def is_alert(self) -> bool:
        return self.access_type == "BLACKLISTED"


class AccessController:
    """
    Stateless controller — all state lives in the database.
    Thread-safe: each call is self-contained.
    """

    def process(self, plate: str, confidence: float = 0.0,
                ocr_raw: str = "") -> "AccessEvent | None":
        plate = plate.upper()

        # 1. Cooldown
        if db_logger.is_in_cooldown(plate):
            logger.debug("Cooldown active for %s — skipping", plate)
            return None

        # 2. Blacklist
        if db_logger.is_blacklisted(plate):
            return self._handle_blacklisted(plate, confidence, ocr_raw)

        # 3. Resident
        resident_info = db_logger.get_resident_info(plate)
        if resident_info:
            return self._handle_resident(plate, resident_info, confidence, ocr_raw)

        # 4. Visitor
        return self._handle_visitor(plate, confidence, ocr_raw)

    def _handle_blacklisted(self, plate, confidence, ocr_raw) -> AccessEvent:
        log_id = db_logger.log_access(
            plate=plate, access_type="BLACKLISTED", direction="UNKNOWN",
            gate_opened=False, ocr_raw=ocr_raw, confidence=confidence,
        )
        logger.critical("SECURITY ALERT — BLACKLISTED PLATE DETECTED: %s", plate)
        return AccessEvent(
            plate=plate, access_type="BLACKLISTED", direction="UNKNOWN",
            gate_opened=False, overlay_color=config.COLOR_BLACKLIST,
            display_message=f"ALERT: {plate} is BLACKLISTED — Access Denied",
            log_id=log_id,
        )

    def _handle_resident(self, plate, resident_info, confidence, ocr_raw) -> AccessEvent:
        direction = db_logger.determine_direction(plate)

        # Fire the real gate signal
        gate = get_gate()
        gate_opened = gate.open(plate)

        log_id = db_logger.log_access(
            plate=plate, access_type="RESIDENT", direction=direction,
            gate_opened=gate_opened, ocr_raw=ocr_raw, confidence=confidence,
        )
        name = resident_info.get("owner_name", "Resident")
        flat = resident_info.get("flat_number", "")
        return AccessEvent(
            plate=plate, access_type="RESIDENT", direction=direction,
            gate_opened=gate_opened, overlay_color=config.COLOR_RESIDENT,
            display_message=f"Welcome, {name} ({flat}) — {direction}",
            resident_info=resident_info, log_id=log_id,
        )

    def _handle_visitor(self, plate, confidence, ocr_raw) -> AccessEvent:
        direction = db_logger.determine_direction(plate)
        log_id = db_logger.log_access(
            plate=plate, access_type="VISITOR", direction=direction,
            gate_opened=False, ocr_raw=ocr_raw, confidence=confidence,
        )
        return AccessEvent(
            plate=plate, access_type="VISITOR", direction=direction,
            gate_opened=False, overlay_color=config.COLOR_VISITOR,
            display_message=f"Visitor: {plate} — Flagged for security review",
            log_id=log_id,
        )
