"""
tests/test_api.py
Integration tests for the FastAPI layer.
Run: pytest tests/test_api.py -v
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("db")
    import config, database.db as db_module
    config.DB_PATH = tmp / "test.db"
    config.COOLDOWN_SECONDS = 0
    db_module._sqlite_conn = None

    from api.main import app
    from database.db import init_db
    init_db()

    with TestClient(app) as c:
        yield c

    db_module._sqlite_conn = None


def test_health_check(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "db_mode" in data
    assert "ocr_engine" in data


def test_root_endpoint(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Smart Access Control" in r.json()["service"]


def test_detect_resident(client):
    r = client.post("/api/v1/detect", json={
        "plate_number": "MH12AB1234",
        "confidence": 0.95
    })
    assert r.status_code == 200
    data = r.json()
    assert data["access_type"] == "RESIDENT"
    assert data["gate_opened"] is True
    assert data["direction"] == "ENTRY"


def test_detect_blacklisted(client):
    r = client.post("/api/v1/detect", json={
        "plate_number": "MH14ZZ9999",
        "confidence": 0.91
    })
    assert r.status_code == 200
    data = r.json()
    assert data["access_type"] == "BLACKLISTED"
    assert data["gate_opened"] is False
    assert data["is_alert"] is True


def test_detect_visitor(client):
    r = client.post("/api/v1/detect", json={
        "plate_number": "XX99YY1234",
        "confidence": 0.88
    })
    assert r.status_code == 200
    assert r.json()["access_type"] == "VISITOR"


def test_add_and_list_resident(client):
    r = client.post("/api/v1/residents", json={
        "plate_number": "MH20ZZ9988",
        "owner_name": "Test User",
        "flat_number": "E-501",
        "phone": "9000000001"
    })
    assert r.status_code == 201

    r2 = client.get("/api/v1/residents")
    assert r2.status_code == 200
    plates = [res["plate_number"] for res in r2.json()]
    assert "MH20ZZ9988" in plates


def test_add_invalid_plate_format(client):
    r = client.post("/api/v1/residents", json={
        "plate_number": "INVALID",
        "owner_name": "Bad User",
        "flat_number": "X-000"
    })
    assert r.status_code == 400


def test_add_and_list_blacklist(client):
    r = client.post("/api/v1/blacklist", json={
        "plate_number": "MH99XX0001",
        "reason": "Test blacklist entry",
        "added_by": "pytest"
    })
    assert r.status_code == 201

    r2 = client.get("/api/v1/blacklist")
    plates = [b["plate_number"] for b in r2.json()]
    assert "MH99XX0001" in plates


def test_get_logs_paginated(client):
    r = client.get("/api/v1/logs?page=1&per_page=10")
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    assert "total" in data
    assert "pages" in data


def test_get_stats(client):
    r = client.get("/api/v1/logs/stats")
    assert r.status_code == 200
    data = r.json()
    for key in ["total", "residents", "visitors", "blacklisted", "entries", "exits"]:
        assert key in data
