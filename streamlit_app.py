"""
streamlit_app.py — Streamlit Cloud entrypoint.
Pre-seeds demo data on first run so the deployed dashboard
always looks live even without a camera running.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from database.db import init_db, get_connection

init_db()

# Seed demo data if DB is empty
conn = get_connection()
count = conn.execute("SELECT COUNT(*) FROM access_logs").fetchone()[0]
if count == 0:
    import subprocess
    subprocess.run([sys.executable, "scripts/populate_db.py"], check=False)

# Launch the actual dashboard
import dashboard.app
