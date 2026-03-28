-- ═══════════════════════════════════════════════════════════════════════════
-- Smart Access Control System — Database Schema
-- Engine: SQLite 3 (upgrade path to PostgreSQL: syntax is identical)
-- ═══════════════════════════════════════════════════════════════════════════

PRAGMA journal_mode = WAL;   -- Write-Ahead Logging: safe concurrent reads
PRAGMA foreign_keys = ON;

-- ── Table 1: Resident Registry ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS residents_registry (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    plate_number  TEXT    NOT NULL UNIQUE COLLATE NOCASE,  -- e.g. MH12AB1234
    owner_name    TEXT    NOT NULL,
    flat_number   TEXT    NOT NULL,                         -- e.g. A-304
    phone         TEXT,
    vehicle_make  TEXT,                                     -- e.g. Maruti Swift
    is_active     INTEGER NOT NULL DEFAULT 1,               -- soft delete flag
    registered_at TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_residents_plate
    ON residents_registry (plate_number);

-- ── Table 2: Blacklist ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS blacklist (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    plate_number TEXT   NOT NULL UNIQUE COLLATE NOCASE,
    reason      TEXT   NOT NULL DEFAULT 'Unspecified',
    added_by    TEXT   NOT NULL DEFAULT 'system',
    added_at    TEXT   NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_blacklist_plate
    ON blacklist (plate_number);

-- ── Table 3: Access Logs ──────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS access_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    plate_number    TEXT    NOT NULL COLLATE NOCASE,
    access_type     TEXT    NOT NULL CHECK (access_type IN ('RESIDENT', 'VISITOR', 'BLACKLISTED')),
    direction       TEXT    NOT NULL CHECK (direction IN ('ENTRY', 'EXIT', 'UNKNOWN')),
    gate_opened     INTEGER NOT NULL DEFAULT 0,             -- 1 = gate signal sent
    ocr_raw         TEXT,                                   -- raw OCR string before regex
    confidence      REAL,                                   -- YOLO detection confidence
    timestamp       TEXT    NOT NULL DEFAULT (datetime('now')),
    exported        INTEGER NOT NULL DEFAULT 0              -- 0 = pending daily export
);

CREATE INDEX IF NOT EXISTS idx_logs_plate
    ON access_logs (plate_number);
CREATE INDEX IF NOT EXISTS idx_logs_timestamp
    ON access_logs (timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_logs_exported
    ON access_logs (exported);

-- ── Seed Data: Sample Residents ───────────────────────────────────────────────
INSERT OR IGNORE INTO residents_registry (plate_number, owner_name, flat_number, phone, vehicle_make)
VALUES
    ('MH12AB1234', 'Rajan Mehta',     'A-101', '9876543210', 'Maruti Swift'),
    ('MH12CD5678', 'Priya Sharma',    'B-204', '9876543211', 'Honda City'),
    ('MH12EF9012', 'Arvind Kulkarni', 'C-302', '9876543212', 'Tata Nexon'),
    ('DL08XY3456', 'Sunita Verma',    'D-403', '9876543213', 'Hyundai Creta');

-- ── Seed Data: Sample Blacklist ───────────────────────────────────────────────
INSERT OR IGNORE INTO blacklist (plate_number, reason, added_by)
VALUES
    ('MH14ZZ9999', 'Reported theft - FIR #2024/1234', 'security_admin');
