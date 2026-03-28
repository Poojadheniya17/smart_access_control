"""
dashboard/app.py — Real-time Streamlit monitoring dashboard.

Launch with:
    streamlit run dashboard/app.py

Features:
  - Live KPI cards (today's totals)
  - Real-time access log table with color-coded rows
  - Live bar chart — access type distribution by hour
  - Resident management panel (add / deactivate)
  - Blacklist management panel
  - Manual CSV export trigger
"""

import sys
from pathlib import Path

# Make project root importable when running from dashboard/
sys.path.insert(0, str(Path(__file__).parent.parent))

import time
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import config
from database.db import init_db
from database import logger as db_logger
from utils.reporter import export_day

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Smart Access Control",
    page_icon="🔐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .kpi-card {
        background: #1e1e2e;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        border-left: 4px solid #888;
        margin-bottom: 0.5rem;
    }
    .kpi-card .kpi-value { font-size: 2.2rem; font-weight: 700; margin: 0; }
    .kpi-card .kpi-label { font-size: 0.8rem; color: #888; margin: 0; }
    .kpi-resident  { border-left-color: #00c850 !important; }
    .kpi-visitor   { border-left-color: #ffd700 !important; }
    .kpi-blacklist { border-left-color: #ff4444 !important; }
    .kpi-total     { border-left-color: #4488ff !important; }
    .alert-banner {
        background: #2d0000;
        border: 1px solid #ff4444;
        border-radius: 8px;
        padding: 0.8rem 1rem;
        color: #ff6666;
        font-weight: 600;
        margin-bottom: 1rem;
    }
</style>
""", unsafe_allow_html=True)

# ── Init DB ───────────────────────────────────────────────────────────────────
init_db()


# ── Helpers ───────────────────────────────────────────────────────────────────

def color_row(row: pd.Series) -> list[str]:
    """Return Pandas Styler row colors based on access_type."""
    color_map = {
        "RESIDENT":   "background-color: #0a2e1a; color: #00c850",
        "VISITOR":    "background-color: #2e2a00; color: #ffd700",
        "BLACKLISTED":"background-color: #2e0000; color: #ff4444",
    }
    style = color_map.get(row.get("access_type", ""), "")
    return [style] * len(row)


def kpi_card(value, label: str, css_class: str) -> str:
    return f"""
    <div class="kpi-card {css_class}">
        <p class="kpi-value">{value}</p>
        <p class="kpi-label">{label}</p>
    </div>"""


# ═══════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ═══════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.title("Access Control")
    st.caption(f"DB: `{config.DB_PATH}`")
    st.divider()

    page = st.radio(
        "Navigation",
        ["Live Monitor", "Residents", "Blacklist", "Reports"],
        label_visibility="collapsed"
    )

    st.divider()
    auto_refresh = st.toggle("Auto-refresh (5s)", value=True)
    if st.button("Refresh now", use_container_width=True):
        st.rerun()

    st.divider()
    st.caption("Smart Access Control v1.0")
    st.caption(f"Region: Indian plates")


# ═══════════════════════════════════════════════════════════════════════════
# PAGE: LIVE MONITOR
# ═══════════════════════════════════════════════════════════════════════════

if page == "Live Monitor":
    st.title("Live Access Monitor")
    st.caption(f"Last updated: {datetime.now().strftime('%H:%M:%S')}")

    # ── KPI Row ───────────────────────────────────────────────────────────
    stats = db_logger.get_today_stats()
    c1, c2, c3, c4 = st.columns(4)

    with c1:
        st.markdown(
            kpi_card(stats.get("total", 0), "Total events today", "kpi-total"),
            unsafe_allow_html=True
        )
    with c2:
        st.markdown(
            kpi_card(stats.get("residents", 0), "Resident vehicles", "kpi-resident"),
            unsafe_allow_html=True
        )
    with c3:
        st.markdown(
            kpi_card(stats.get("visitors", 0), "Visitor vehicles", "kpi-visitor"),
            unsafe_allow_html=True
        )
    with c4:
        st.markdown(
            kpi_card(stats.get("blacklisted", 0), "Security alerts", "kpi-blacklist"),
            unsafe_allow_html=True
        )

    st.divider()

    # ── Blacklist alerts ──────────────────────────────────────────────────
    recent_logs = db_logger.get_recent_logs(limit=100)
    df = pd.DataFrame(recent_logs) if recent_logs else pd.DataFrame()

    if not df.empty:
        alerts = df[df["access_type"] == "BLACKLISTED"]
        if not alerts.empty:
            for _, row in alerts.head(3).iterrows():
                st.markdown(
                    f'<div class="alert-banner">'
                    f'SECURITY ALERT — Blacklisted plate <strong>{row["plate_number"]}</strong> '
                    f'detected at {row["timestamp"]}'
                    f'</div>',
                    unsafe_allow_html=True
                )

    # ── Chart ─────────────────────────────────────────────────────────────
    col_chart, col_donut = st.columns([2, 1])

    with col_chart:
        st.subheader("Hourly traffic")
        if not df.empty:
            # Convert UTC timestamps to local IST time for display
            df["ts_local"] = (
                pd.to_datetime(df["timestamp"])
                .dt.tz_localize("UTC")
                .dt.tz_convert("Asia/Kolkata")
            )
            today_local = df["ts_local"].dt.date.max()
            df_today = df[df["ts_local"].dt.date == today_local].copy()

            if not df_today.empty:
                df_today["hour"] = df_today["ts_local"].dt.hour
                hourly = df_today.groupby(["hour", "access_type"]).size().reset_index(name="count")
                color_map = {
                    "RESIDENT": "#00c850",
                    "VISITOR": "#ffd700",
                    "BLACKLISTED": "#ff4444"
                }
                fig = px.bar(
                    hourly, x="hour", y="count", color="access_type",
                    color_discrete_map=color_map,
                    labels={"hour": "Hour of day", "count": "Events", "access_type": "Type"},
                    template="plotly_dark",
                )
                fig.update_layout(
                    margin=dict(l=0, r=0, t=20, b=0),
                    legend_title_text="",
                    plot_bgcolor="rgba(0,0,0,0)",
                    paper_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No data yet today.")
        else:
            st.info("No data yet today.")

    with col_donut:
        st.subheader("Breakdown")
        if not df.empty:
            type_counts = df["access_type"].value_counts().reset_index()
            type_counts.columns = ["type", "count"]
            fig2 = go.Figure(go.Pie(
                labels=type_counts["type"],
                values=type_counts["count"],
                hole=0.55,
                marker_colors=["#00c850", "#ffd700", "#ff4444"],
            ))
            fig2.update_layout(
                margin=dict(l=0, r=0, t=20, b=0),
                showlegend=True,
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("—")

    # ── Live log table ────────────────────────────────────────────────────
    st.subheader("Recent access events")
    if not df.empty:
        display_df = df[[
            "timestamp", "plate_number", "access_type",
            "direction", "gate_opened", "confidence"
        ]].copy()
        display_df["gate_opened"] = display_df["gate_opened"].map({1: "OPEN", 0: "—"})
        display_df["confidence"]  = display_df["confidence"].apply(
            lambda x: f"{x:.0%}" if x else "—"
        )
        display_df.columns = [
            "Timestamp", "Plate", "Type", "Direction", "Gate", "Confidence"
        ]
        styled = display_df.style.apply(color_row, axis=1)
        st.dataframe(styled, use_container_width=True, height=400, hide_index=True)
    else:
        st.info("No access events recorded yet. Start main.py to begin detection.")


# ═══════════════════════════════════════════════════════════════════════════
# PAGE: RESIDENTS
# ═══════════════════════════════════════════════════════════════════════════

elif page == "Residents":
    st.title("Resident Registry")

    from database.db import get_connection

    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM residents_registry ORDER BY registered_at DESC"
    ).fetchall()
    df_res = pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame()

    if not df_res.empty:
        st.dataframe(
            df_res[["plate_number", "owner_name", "flat_number",
                    "phone", "vehicle_make", "is_active", "registered_at"]],
            use_container_width=True, hide_index=True
        )
    else:
        st.info("No residents registered yet.")

    st.divider()
    st.subheader("Add new resident")
    with st.form("add_resident"):
        col1, col2 = st.columns(2)
        with col1:
            plate  = st.text_input("Plate number", placeholder="MH12AB1234").upper()
            owner  = st.text_input("Owner name")
            flat   = st.text_input("Flat / unit number", placeholder="A-304")
        with col2:
            phone  = st.text_input("Phone number (optional)")
            make   = st.text_input("Vehicle make (optional)", placeholder="Maruti Swift")

        submitted = st.form_submit_button("Add resident", use_container_width=True)
        if submitted:
            if not plate or not owner or not flat:
                st.error("Plate, owner name, and flat number are required.")
            elif not config.PLATE_REGEX.match(plate):
                st.error(f"Plate '{plate}' does not match the format (e.g. MH12AB1234).")
            else:
                db_logger.add_resident(plate, owner, flat, phone, make)
                st.success(f"Resident {owner} ({plate}) added successfully.")
                st.rerun()


# ═══════════════════════════════════════════════════════════════════════════
# PAGE: BLACKLIST
# ═══════════════════════════════════════════════════════════════════════════

elif page == "Blacklist":
    st.title("Blacklist Management")

    from database.db import get_connection
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM blacklist ORDER BY added_at DESC"
    ).fetchall()
    df_bl = pd.DataFrame([dict(r) for r in rows]) if rows else pd.DataFrame()

    if not df_bl.empty:
        st.dataframe(df_bl, use_container_width=True, hide_index=True)
    else:
        st.info("Blacklist is empty.")

    st.divider()
    st.subheader("Add plate to blacklist")
    with st.form("add_blacklist"):
        plate  = st.text_input("Plate number").upper()
        reason = st.text_input("Reason", placeholder="e.g. FIR #2026/1234")
        added_by = st.text_input("Added by", value="security_admin")

        submitted = st.form_submit_button("Add to blacklist", type="primary",
                                          use_container_width=True)
        if submitted:
            if not plate or not reason:
                st.error("Plate and reason are required.")
            else:
                db_logger.add_to_blacklist(plate, reason, added_by)
                st.success(f"Plate {plate} added to blacklist.")
                st.rerun()


# ═══════════════════════════════════════════════════════════════════════════
# PAGE: REPORTS
# ═══════════════════════════════════════════════════════════════════════════

elif page == "Reports":
    st.title("Reports & Export")

    col1, col2 = st.columns(2)
    with col1:
        export_date = st.date_input("Export date", value=datetime.now().date())
    with col2:
        st.write("")
        st.write("")
        if st.button("Export CSV", use_container_width=True, type="primary"):
            result = export_day(export_date.isoformat())
            if result:
                st.success(f"Exported to: `{result}`")
                with open(result, "rb") as f:
                    st.download_button(
                        "Download CSV", f,
                        file_name=result.name,
                        mime="text/csv",
                        use_container_width=True,
                    )
            else:
                st.warning("No unexported data for that date.")

    st.divider()
    st.subheader("Existing reports")
    reports = sorted(config.REPORT_DIR.glob("*.csv"), reverse=True)
    if reports:
        for r in reports:
            with open(r, "rb") as f:
                st.download_button(
                    r.name, f, file_name=r.name, mime="text/csv"
                )
    else:
        st.info("No reports generated yet.")


# ── Auto-refresh ──────────────────────────────────────────────────────────────
if auto_refresh and page == "Live Monitor":
    time.sleep(5)
    st.rerun()
