"""
scripts/populate_db.py — Seeds the database with realistic demo data.

Creates:
  - 12 residents with real-looking names and plate numbers
  - 3 blacklisted plates
  - 200 access log entries spread across the last 7 days

Run from project root:
    python scripts/populate_db.py

Use this to make the dashboard look impressive for demos and screenshots.
"""

import sys
import random
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).parent.parent))

from database.db import init_db, transaction, get_connection
import config

RESIDENTS = [
    ("MH12AB1234", "Rajan Mehta",      "A-101", "9876543210", "Maruti Swift"),
    ("MH12CD5678", "Priya Sharma",     "B-204", "9876543211", "Honda City"),
    ("MH12EF9012", "Arvind Kulkarni",  "C-302", "9876543212", "Tata Nexon"),
    ("DL08XY3456", "Sunita Verma",     "D-403", "9876543213", "Hyundai Creta"),
    ("KA05MN3322", "Rohit Nair",       "A-205", "9876543214", "Toyota Innova"),
    ("TN09ZZ8877", "Deepa Krishnan",   "E-101", "9876543215", "Maruti Baleno"),
    ("MH14AB7788", "Vikram Singh",     "F-303", "9876543216", "Ford EcoSport"),
    ("GJ01CD4455", "Anita Patel",      "B-102", "9876543217", "Kia Seltos"),
    ("RJ14EF6677", "Suresh Gupta",     "C-401", "9876543218", "Hyundai i20"),
    ("WB02GH9900", "Meena Das",        "D-201", "9876543219", "Tata Punch"),
    ("MH20AB1122", "Ajay Desai",       "G-105", "9876543220", "Mahindra XUV300"),
    ("UP32CD3344", "Kavya Reddy",      "H-202", "9876543221", "Renault Kwid"),
]

BLACKLIST = [
    ("MH14ZZ9999", "Reported theft — FIR #2024/1234",     "security_admin"),
    ("DL99XX0001", "Trespassing incident 2025-11-15",     "security_admin"),
    ("MH04YY5566", "Suspicious activity — under review",  "security_admin"),
]

VISITOR_PLATES = [
    "MH01AA1001", "MH03BB2002", "MH05CC3003", "UP16DD4004",
    "GJ05EE5005", "RJ45FF6006", "HR26GG7007", "PB10HH8008",
]

COLORS  = "\033[92m\033[0m"
BOLD    = "\033[1m"
RESET   = "\033[0m"
GREEN   = "\033[92m"


def clear_existing():
    conn = get_connection()
    conn.execute("DELETE FROM access_logs")
    conn.execute("DELETE FROM residents_registry")
    conn.execute("DELETE FROM blacklist")
    conn.commit()
    print("  ✓ Existing data cleared")


def seed_residents():
    with transaction() as cur:
        for plate, name, flat, phone, make in RESIDENTS:
            cur.execute(
                """INSERT OR REPLACE INTO residents_registry
                   (plate_number, owner_name, flat_number, phone, vehicle_make)
                   VALUES (?, ?, ?, ?, ?)""",
                (plate, name, flat, phone, make)
            )
    print(f"  ✓ {len(RESIDENTS)} residents seeded")


def seed_blacklist():
    with transaction() as cur:
        for plate, reason, added_by in BLACKLIST:
            cur.execute(
                "INSERT OR IGNORE INTO blacklist (plate_number, reason, added_by) VALUES (?, ?, ?)",
                (plate, reason, added_by)
            )
    print(f"  ✓ {len(BLACKLIST)} blacklist entries seeded")


def seed_logs(num_entries: int = 200):
    """
    Generate realistic access log entries spread over the last 7 days.
    Residents get ~65%, visitors ~30%, blacklisted ~5%.
    Entries happen between 06:00-23:00 with peaks at 08-10 and 17-20.
    """
    from datetime import timezone
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    def random_timestamp(days_ago: int) -> str:
        base = now - timedelta(days=days_ago)
        # Weighted hours — morning and evening peaks
        hour_weights = [2,5,8,10,7,4,4,4,5,8,10,7,3,1,2,1,1]
        hour = random.choices(range(6, 23), weights=hour_weights)[0]
        minute = random.randint(0, 59)
        second = random.randint(0, 59)
        return base.replace(hour=hour, minute=minute, second=second).isoformat()

    entries = []
    resident_plates = [r[0] for r in RESIDENTS]

    for i in range(num_entries):
        days_ago = random.choices(range(8), weights=[20,18,16,14,12,10,6,4])[0]
        ts = random_timestamp(days_ago)

        roll = random.random()
        if roll < 0.65:
            plate       = random.choice(resident_plates)
            access_type = "RESIDENT"
            gate_opened = 1
            confidence  = round(random.uniform(0.82, 0.98), 2)
        elif roll < 0.95:
            plate       = random.choice(VISITOR_PLATES)
            access_type = "VISITOR"
            gate_opened = 0
            confidence  = round(random.uniform(0.70, 0.90), 2)
        else:
            plate       = random.choice([b[0] for b in BLACKLIST])
            access_type = "BLACKLISTED"
            gate_opened = 0
            confidence  = round(random.uniform(0.75, 0.95), 2)

        direction = "ENTRY" if random.random() < 0.55 else "EXIT"
        if access_type == "BLACKLISTED":
            direction = "UNKNOWN"

        entries.append((plate, access_type, direction, gate_opened, confidence, ts))

    # Sort by timestamp so log reads naturally
    entries.sort(key=lambda x: x[5])

    with transaction() as cur:
        for plate, atype, direction, gate, conf, ts in entries:
            cur.execute(
                """INSERT INTO access_logs
                   (plate_number, access_type, direction, gate_opened, confidence, timestamp)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (plate, atype, direction, gate, conf, ts)
            )

    print(f"  ✓ {num_entries} access log entries seeded (last 7 days)")
    resident_count  = sum(1 for e in entries if e[1] == "RESIDENT")
    visitor_count   = sum(1 for e in entries if e[1] == "VISITOR")
    blacklist_count = sum(1 for e in entries if e[1] == "BLACKLISTED")
    print(f"    Residents: {resident_count} | Visitors: {visitor_count} | Alerts: {blacklist_count}")


def main():
    print(f"\n{BOLD}{'═'*50}")
    print("  Smart Access Control — DB Seeder")
    print(f"{'═'*50}{RESET}\n")

    init_db()
    clear_existing()
    seed_residents()
    seed_blacklist()
    seed_logs(200)

    print(f"\n{GREEN}✓ Database populated.{RESET}")
    print("  Launch dashboard to see the populated data:")
    print("  streamlit run dashboard/app.py\n")


if __name__ == "__main__":
    main()
