"""
database/db.py — Unified connection manager for SQLite and PostgreSQL.

Switch engines via .env:
    DB_MODE=sqlite      (default, zero setup)
    DB_MODE=postgresql  DATABASE_URL=postgresql://user:pass@localhost:5432/access_control

The same query helpers work for both — callers never know which engine is running.
"""

import sqlite3
import logging
from contextlib import contextmanager
from pathlib import Path

import config

logger = logging.getLogger(__name__)

_sqlite_conn = None


# ── SQLite ─────────────────────────────────────────────────────────────────────

def _get_sqlite():
    global _sqlite_conn
    if _sqlite_conn is None:
        _sqlite_conn = sqlite3.connect(
            str(config.DB_PATH),
            check_same_thread=False,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
        )
        _sqlite_conn.row_factory = sqlite3.Row
        _sqlite_conn.execute("PRAGMA journal_mode=WAL;")
        _sqlite_conn.execute("PRAGMA foreign_keys=ON;")
        logger.info("SQLite connected: %s", config.DB_PATH)
    return _sqlite_conn


# ── PostgreSQL ────────────────────────────────────────────────────────────────

_pg_pool = None

def _get_pg():
    global _pg_pool
    if _pg_pool is None:
        try:
            from psycopg2 import pool
            _pg_pool = pool.SimpleConnectionPool(
                minconn=1, maxconn=10,
                dsn=config.DATABASE_URL
            )
            logger.info("PostgreSQL pool created: %s", config.DATABASE_URL[:40])
        except Exception as e:
            raise RuntimeError(f"PostgreSQL connection failed: {e}") from e
    return _pg_pool


# ── Public API ────────────────────────────────────────────────────────────────

def get_connection():
    if config.DB_MODE == "postgresql":
        return _get_pg().getconn()
    return _get_sqlite()


def release_connection(conn):
    """Return a PostgreSQL connection to the pool. No-op for SQLite."""
    if config.DB_MODE == "postgresql":
        _get_pg().putconn(conn)


@contextmanager
def transaction():
    """
    Universal transaction context manager.
    Yields a cursor, auto-commits on success, rolls back on exception.
    Works identically for SQLite and PostgreSQL.
    """
    if config.DB_MODE == "postgresql":
        conn = get_connection()
        try:
            cur = conn.cursor()
            yield _PgCursorWrapper(cur)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
            release_connection(conn)
    else:
        conn = get_connection()
        cur = conn.cursor()
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()


class _PgCursorWrapper:
    """Thin wrapper so PostgreSQL cursor has a .lastrowid like SQLite."""
    def __init__(self, cur):
        self._cur = cur
        self.lastrowid = None

    def execute(self, sql, params=None):
        # Convert SQLite ? placeholders to PostgreSQL %s
        pg_sql = sql.replace("?", "%s")
        # Append RETURNING id for INSERT statements
        if pg_sql.strip().upper().startswith("INSERT") and "RETURNING" not in pg_sql.upper():
            pg_sql += " RETURNING id"
        self._cur.execute(pg_sql, params or ())
        if pg_sql.strip().upper().startswith("INSERT"):
            row = self._cur.fetchone()
            self.lastrowid = row[0] if row else None

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()


def execute_query(sql, params=None):
    """
    Run a SELECT query and return all rows.
    Handles connection lifecycle for both engines.
    """
    if config.DB_MODE == "postgresql":
        conn = get_connection()
        try:
            import psycopg2.extras
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cur.execute(sql.replace("?", "%s"), params or ())
            rows = cur.fetchall()
            cur.close()
            return rows
        finally:
            release_connection(conn)
    else:
        conn = get_connection()
        rows = conn.execute(sql, params or ()).fetchall()
        return [dict(r) for r in rows]


def init_db() -> None:
    """Apply schema to the database. Safe to call multiple times."""
    schema_path = Path(__file__).parent / "schema.sql"
    sql = schema_path.read_text(encoding="utf-8")

    if config.DB_MODE == "postgresql":
        _init_pg(sql)
    else:
        conn = get_connection()
        conn.executescript(sql)
        conn.commit()
    logger.info("Database schema initialised (%s mode).", config.DB_MODE)


def _init_pg(sql: str):
    """Execute schema for PostgreSQL (no executescript, different syntax for some pragmas)."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        # Strip SQLite-specific PRAGMAs
        lines = [l for l in sql.splitlines()
                 if not l.strip().upper().startswith("PRAGMA")]
        clean_sql = "\n".join(lines)
        cur.execute(clean_sql)
        conn.commit()
        cur.close()
    finally:
        release_connection(conn)


def close() -> None:
    global _sqlite_conn, _pg_pool
    if _sqlite_conn:
        _sqlite_conn.close()
        _sqlite_conn = None
    if _pg_pool:
        _pg_pool.closeall()
        _pg_pool = None
    logger.info("Database connection(s) closed.")
