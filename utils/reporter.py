"""
utils/reporter.py — Automated daily access log export to CSV.

Runs a background scheduler that fires at midnight every night.
Exports all unexported logs for the previous day to:
    {REPORT_DIR}/access_log_YYYY-MM-DD.csv

Can also be triggered manually:
    python -m utils.reporter --date 2026-03-27
"""

import csv
import logging
import threading
from datetime import datetime, timedelta
from pathlib import Path

import schedule
import time

import config
from database import logger as db_logger

logger = logging.getLogger(__name__)


def export_day(date_str: str | None = None) -> Path | None:
    """
    Export access logs for `date_str` (YYYY-MM-DD) to a CSV file.
    Defaults to yesterday if no date given.

    Returns the path to the created CSV, or None if no data.
    """
    if date_str is None:
        date_str = (datetime.utcnow() - timedelta(days=1)).date().isoformat()

    rows = db_logger.get_logs_for_export(date_str)
    if not rows:
        logger.info("No unexported logs for %s — skipping export.", date_str)
        return None

    out_path = config.REPORT_DIR / f"access_log_{date_str}.csv"
    fieldnames = [
        "id", "plate_number", "access_type", "direction",
        "gate_opened", "confidence", "ocr_raw", "timestamp"
    ]

    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    ids = [r["id"] for r in rows]
    db_logger.mark_logs_exported(ids)

    logger.info(
        "Exported %d records for %s → %s", len(rows), date_str, out_path
    )
    return out_path


def _midnight_job():
    logger.info("Midnight scheduler triggered — running daily export.")
    export_day()


def start_scheduler() -> threading.Thread:
    """
    Start the background scheduler thread.
    Schedules _midnight_job at 00:00 every day.
    Returns the daemon thread (it stops when main exits).
    """
    schedule.every().day.at("00:00").do(_midnight_job)

    def _run():
        logger.info("Daily report scheduler started.")
        while True:
            schedule.run_pending()
            time.sleep(30)

    t = threading.Thread(target=_run, daemon=True, name="ReportScheduler")
    t.start()
    return t


# ── CLI entry point ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    from database.db import init_db

    logging.basicConfig(level=logging.INFO)
    init_db()

    parser = argparse.ArgumentParser(description="Export daily access log to CSV.")
    parser.add_argument("--date", help="Date to export (YYYY-MM-DD). Default: yesterday.")
    args = parser.parse_args()

    result = export_day(args.date)
    if result:
        print(f"Report saved: {result}")
    else:
        print("Nothing to export.")
