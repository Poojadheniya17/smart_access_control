"""
tests/test_access_controller.py
Unit tests for the access control state machine.
Run: pytest tests/ -v
"""

import pytest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.db import init_db
from database import logger as db_logger
from logic.access_controller import AccessController


@pytest.fixture(autouse=True)
def setup_db(tmp_path, monkeypatch):
    """Use a fresh in-memory DB for every test."""
    import config
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "COOLDOWN_SECONDS", 0)  # disable cooldown in tests
    import database.db as db_module
    db_module._sqlite_conn = None
    init_db()
    yield
    db_module._sqlite_conn = None


@pytest.fixture
def controller():
    return AccessController()


def test_resident_gets_gate_opened(controller):
    event = controller.process("MH12AB1234", confidence=0.95)
    assert event is not None
    assert event.access_type == "RESIDENT"
    assert event.gate_opened is True
    assert event.direction == "ENTRY"


def test_blacklisted_plate_denied(controller):
    event = controller.process("MH14ZZ9999", confidence=0.95)
    assert event is not None
    assert event.access_type == "BLACKLISTED"
    assert event.gate_opened is False
    assert event.is_alert is True


def test_visitor_flagged_gate_closed(controller):
    event = controller.process("XX99YY1234", confidence=0.91)
    assert event is not None
    assert event.access_type == "VISITOR"
    assert event.gate_opened is False


def test_entry_then_exit(controller):
    import config, database.db as db_module
    # Re-enable realistic cooldown just for this test
    db_module._sqlite_conn = None
    init_db()

    e1 = controller.process("MH12AB1234", confidence=0.95)
    assert e1.direction == "ENTRY"

    # Simulate time passing by directly inserting a log
    from database.db import transaction
    from datetime import datetime, timedelta
    past = (datetime.utcnow() - timedelta(minutes=10)).isoformat()
    with transaction() as cur:
        cur.execute(
            "UPDATE access_logs SET timestamp = ? WHERE plate_number = 'MH12AB1234'",
            (past,)
        )

    e2 = controller.process("MH12AB1234", confidence=0.95)
    assert e2.direction == "EXIT"


def test_resident_display_message_contains_name(controller):
    event = controller.process("MH12AB1234", confidence=0.95)
    assert "Rajan Mehta" in event.display_message


def test_blacklist_message_correct(controller):
    event = controller.process("MH14ZZ9999", confidence=0.95)
    assert "BLACKLISTED" in event.display_message
    assert "Access Denied" in event.display_message
