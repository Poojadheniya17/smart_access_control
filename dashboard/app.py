"""
dashboard/app.py — AccessIQ · Mockup 2 · Light theme
Launch: python -m streamlit run dashboard/app.py
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import time
from datetime import datetime
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config
from database.db import init_db, get_connection
from database import logger as db_logger
from utils.reporter import export_day

st.set_page_config(
    page_title="AccessIQ",
    page_icon="🔐",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500&display=swap');

html,body,[class*="css"]{font-family:'Inter',sans-serif!important}

[data-testid="stAppViewContainer"]{background:#f4f6f9}
[data-testid="stSidebar"]{background:#ffffff!important;border-right:1px solid #e8ecf1!important}
[data-testid="stSidebar"] section{padding-top:0!important}
[data-testid="stSidebar"] .stRadio label{color:#64748b!important;font-size:13px!important;font-weight:500!important;padding:10px 0!important;transition:.15s}
[data-testid="stSidebar"] .stRadio label:hover{color:#0f172a!important}
[data-testid="stSidebar"] hr{border-color:#f1f5f9!important;margin:12px 0!important}
[data-testid="stSidebar"] .stToggle label{color:#64748b!important;font-size:12px!important}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] small,[data-testid="stSidebar"] .stCaption{color:#94a3b8!important}
[data-testid="stSidebar"] .stButton button{background:#eff6ff!important;border:1px solid #bfdbfe!important;color:#2563eb!important;font-size:12px!important;font-weight:600!important;border-radius:8px!important}
[data-testid="stSidebar"] .stButton button:hover{background:#dbeafe!important}

.stTextInput input{background:#fff!important;border:1px solid #e2e8f0!important;color:#0f172a!important;border-radius:8px!important;font-size:13px!important}
.stSelectbox>div>div{background:#fff!important;border:1px solid #e2e8f0!important;border-radius:8px!important;color:#0f172a!important}
div[data-baseweb="select"] *{color:#0f172a!important}
.stFormSubmitButton button{background:#2563eb!important;border:1px solid #2563eb!important;color:#fff!important;font-weight:600!important;border-radius:8px!important;font-size:13px!important;width:100%!important}
.stFormSubmitButton button:hover{background:#1d4ed8!important}

.topbar{display:flex;align-items:center;justify-content:space-between;padding:20px 0 16px;border-bottom:1px solid #e8ecf1;margin-bottom:20px}
.page-title{font-size:22px;font-weight:700;color:#0f172a;letter-spacing:-.5px}
.page-sub{font-size:12px;color:#94a3b8;margin-top:2px}
.live-badge{display:inline-flex;align-items:center;gap:6px;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:20px;padding:5px 12px;font-size:11px;font-weight:700;color:#16a34a}
.live-dot{width:6px;height:6px;border-radius:50%;background:#22c55e;display:inline-block;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}

.kpi-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px}
.kpi{background:#fff;border:1px solid #e8ecf1;border-radius:14px;padding:16px 18px;position:relative;overflow:hidden}
.kpi::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;border-radius:14px 14px 0 0}
.kpi-blue::before{background:#3b82f6}
.kpi-green::before{background:#22c55e}
.kpi-amber::before{background:#f59e0b}
.kpi-red::before{background:#ef4444}
.kpi-label{font-size:10px;font-weight:700;letter-spacing:.08em;color:#94a3b8;text-transform:uppercase;margin-bottom:10px;display:flex;align-items:center;justify-content:space-between}
.kpi-icon{width:26px;height:26px;border-radius:6px;display:flex;align-items:center;justify-content:center}
.kpi-icon svg{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:2}
.kpi-val{font-size:34px;font-weight:700;line-height:1}
.kpi-sub{font-size:11px;color:#cbd5e1;margin-top:5px}
.kpi-blue .kpi-val{color:#2563eb}
.kpi-green .kpi-val{color:#16a34a}
.kpi-amber .kpi-val{color:#d97706}
.kpi-red .kpi-val{color:#dc2626}
.kpi-blue .kpi-icon{background:#eff6ff;color:#2563eb}
.kpi-green .kpi-icon{background:#f0fdf4;color:#16a34a}
.kpi-amber .kpi-icon{background:#fffbeb;color:#d97706}
.kpi-red .kpi-icon{background:#fef2f2;color:#dc2626}

.card{background:#fff;border:1px solid #e8ecf1;border-radius:14px;padding:16px 18px;margin-bottom:0}
.card-label{font-size:10px;font-weight:700;letter-spacing:.08em;color:#94a3b8;text-transform:uppercase;margin-bottom:14px}
.section-label{font-size:10px;font-weight:700;letter-spacing:.08em;color:#94a3b8;text-transform:uppercase;margin:16px 0 10px}

.car-svg{width:100%;height:68px;background:#f8fafc;border-radius:10px;display:flex;align-items:center;justify-content:center;margin-bottom:12px}
.det-plate{font-family:'JetBrains Mono',monospace;font-size:24px;font-weight:700;color:#0f172a;letter-spacing:.08em;margin-bottom:8px}
.det-meta{font-size:11px;color:#94a3b8;margin-top:6px}

.gate-wrap{text-align:center;padding:8px 0}
.gate-circle{width:68px;height:68px;border-radius:50%;margin:0 auto 12px;display:flex;align-items:center;justify-content:center}
.gate-open-c{background:#f0fdf4;border:2px solid #86efac}
.gate-closed-c{background:#f8fafc;border:2px solid #e2e8f0}
.gate-label{font-size:20px;font-weight:700}
.gate-open-lbl{color:#16a34a}
.gate-closed-lbl{color:#94a3b8}
.gate-sub{font-size:11px;color:#cbd5e1;margin-top:4px}

.feed-item{display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid #f8fafc}
.feed-item:last-child{border-bottom:none}
.feed-dot{width:8px;height:8px;border-radius:50%;flex-shrink:0}
.feed-plate{font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:600;color:#0f172a;flex:1}
.feed-tag{font-size:9px;font-weight:700;padding:2px 7px;border-radius:20px}
.feed-tag-r{background:#f0fdf4;color:#16a34a}
.feed-tag-v{background:#fffbeb;color:#d97706}
.feed-tag-b{background:#fef2f2;color:#dc2626}
.feed-time{font-size:10px;color:#cbd5e1;margin-left:6px}

.pill{display:inline-flex;align-items:center;font-size:10px;font-weight:700;padding:3px 9px;border-radius:20px;letter-spacing:.03em}
.pill-r{background:#f0fdf4;color:#16a34a;border:1px solid #bbf7d0}
.pill-v{background:#fffbeb;color:#d97706;border:1px solid #fde68a}
.pill-b{background:#fef2f2;color:#dc2626;border:1px solid #fecaca}
.pill-entry{background:#eff6ff;color:#2563eb;border:1px solid #bfdbfe}
.pill-exit{background:#f5f3ff;color:#7c3aed;border:1px solid #ddd6fe}

.ev-wrap{border:1px solid #e8ecf1;border-radius:14px;overflow:hidden;background:#fff}
.ev-tbl{width:100%;border-collapse:collapse}
.ev-tbl th{font-size:10px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:#94a3b8;padding:11px 16px;text-align:left;background:#fafbfc;border-bottom:1px solid #f1f5f9}
.ev-tbl td{font-size:12px;padding:10px 16px;border-bottom:1px solid #f8fafc;vertical-align:middle}
.ev-tbl tr:last-child td{border-bottom:none}
.ev-tbl tr.r-row{background:#fafffe}
.ev-tbl tr.v-row{background:#fffef5}
.ev-tbl tr.b-row{background:#fff8f8}
.ev-tbl tr:hover td{background:#f8fafc!important;transition:background .1s}
.plate-mono{font-family:'JetBrains Mono',monospace;font-weight:600;font-size:12px;color:#0f172a}
.plate-alert{color:#dc2626!important}
.ts-cell{font-size:11px;color:#94a3b8}
.gate-open-c2{color:#16a34a;font-size:11px;font-weight:700}
.gate-denied-c2{color:#dc2626;font-size:11px;font-weight:700}
.gate-none-c2{color:#cbd5e1;font-size:11px}
.conf-row{display:flex;align-items:center;gap:8px}
.conf-bar{height:3px;width:56px;background:#f1f5f9;border-radius:2px;overflow:hidden}
.conf-fill{height:100%;border-radius:2px}
.conf-txt{font-size:10px;color:#94a3b8}

.glance-item{padding:12px 14px;border-radius:10px;display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.glance-item:last-child{margin-bottom:0}
.glance-label{font-size:11px;font-weight:600}
.glance-val{font-size:20px;font-weight:700}
.g-green{background:#f0fdf4}
.g-green .glance-label{color:#16a34a}
.g-green .glance-val{color:#16a34a}
.g-amber{background:#fffbeb}
.g-amber .glance-label{color:#d97706}
.g-amber .glance-val{color:#d97706}
.g-red{background:#fef2f2}
.g-red .glance-label{color:#dc2626}
.g-red .glance-val{color:#dc2626}
.g-gray{background:#f8fafc}
.g-gray .glance-label{color:#64748b}
.g-gray .glance-val{color:#334155}

.alert-item{background:#fef2f2;border:1px solid #fecaca;border-left:3px solid #ef4444;border-radius:0 10px 10px 0;padding:10px 14px;margin-bottom:8px;display:flex;align-items:center;gap:12px}
.alert-plate{font-family:'JetBrains Mono',monospace;font-size:13px;font-weight:700;color:#dc2626}
.alert-meta{font-size:11px;color:#fca5a5;margin-top:2px}
.alert-time{font-size:11px;color:#fca5a5;margin-left:auto;flex-shrink:0}

.form-section{background:#fff;border:1px solid #e8ecf1;border-radius:14px;padding:20px}
</style>
""", unsafe_allow_html=True)

init_db()

CAR_SVG = """<svg viewBox="0 0 80 48" fill="none" width="56" height="34">
  <rect x="8" y="20" width="64" height="22" rx="5" fill="#e2e8f0"/>
  <path d="M16 20 L22 8 L58 8 L66 20Z" fill="#cbd5e1"/>
  <rect x="6" y="36" width="12" height="8" rx="4" fill="#1e293b"/>
  <rect x="62" y="36" width="12" height="8" rx="4" fill="#1e293b"/>
  <rect x="24" y="11" width="14" height="8" rx="2" fill="#bae6fd"/>
  <rect x="42" y="11" width="14" height="8" rx="2" fill="#bae6fd"/>
  <rect x="10" y="24" width="60" height="2" rx="1" fill="#f1f5f9"/>
</svg>"""

GATE_OPEN_SVG = """<svg width="28" height="28" viewBox="0 0 24 24" fill="none"
  stroke="#16a34a" stroke-width="2" stroke-linecap="round">
  <path d="M18.36 6.64a9 9 0 1 1-12.73 0"/>
  <line x1="12" y1="2" x2="12" y2="12"/>
</svg>"""

GATE_CLOSED_SVG = """<svg width="28" height="28" viewBox="0 0 24 24" fill="none"
  stroke="#94a3b8" stroke-width="2" stroke-linecap="round">
  <path d="M18.36 6.64a9 9 0 1 1-12.73 0"/>
  <line x1="12" y1="2" x2="12" y2="12"/>
</svg>"""


def fmt_ts(ts):
    try:
        return datetime.fromisoformat(str(ts)).strftime("%H:%M · %d %b")
    except Exception:
        return str(ts)[:16]


def access_pill(atype):
    m = {"RESIDENT":("pill-r","Resident"),"VISITOR":("pill-v","Visitor"),"BLACKLISTED":("pill-b","Blacklisted")}
    cls, lbl = m.get(atype,("pill-r",atype))
    return f'<span class="pill {cls}">{lbl}</span>'


def dir_pill(d):
    if d == "ENTRY": return '<span class="pill pill-entry">↓ Entry</span>'
    if d == "EXIT":  return '<span class="pill pill-exit">↑ Exit</span>'
    return '<span style="color:#cbd5e1;font-size:11px">—</span>'


def gate_html(opened, atype):
    if atype == "BLACKLISTED": return '<span class="gate-denied-c2">Denied</span>'
    if opened: return '<span class="gate-open-c2">Open</span>'
    return '<span class="gate-none-c2">—</span>'


def conf_html(conf):
    pct = int((conf or 0) * 100)
    color = "#22c55e" if pct >= 80 else "#f59e0b" if pct >= 60 else "#ef4444"
    return f'<div class="conf-row"><div class="conf-bar"><div class="conf-fill" style="width:{pct}%;background:{color}"></div></div><span class="conf-txt">{pct}%</span></div>'


def feed_tag(atype):
    m = {"RESIDENT":("feed-tag-r","Resident"),"VISITOR":("feed-tag-v","Visitor"),"BLACKLISTED":("feed-tag-b","Alert")}
    cls, lbl = m.get(atype,("feed-tag-r",atype))
    return f'<span class="feed-tag {cls}">{lbl}</span>'


def feed_dot_color(atype):
    return {"RESIDENT":"#22c55e","VISITOR":"#f59e0b","BLACKLISTED":"#ef4444"}.get(atype,"#94a3b8")


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="padding:20px 8px 8px">
      <div style="display:flex;align-items:center;gap:10px">
        <div style="width:36px;height:36px;border-radius:10px;background:#2563eb;display:flex;align-items:center;justify-content:center">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2">
            <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/>
          </svg>
        </div>
        <div>
          <div style="font-size:16px;font-weight:700;color:#0f172a">AccessIQ</div>
          <div style="font-size:11px;color:#94a3b8">Smart Access Control</div>
        </div>
      </div>
    </div>
    """, unsafe_allow_html=True)
    st.divider()

    page = st.radio("", [
        "Live Monitor", "Access Logs", "Residents", "Blacklist", "Reports"
    ], label_visibility="collapsed")

    st.divider()
    auto_refresh = st.toggle("Auto-refresh (5s)", value=True)
    if st.button("↻  Refresh now", use_container_width=True):
        st.rerun()
    st.divider()

    st.markdown(f"""
    <div style="padding:4px 0">
      <div style="font-size:10px;color:#cbd5e1;margin-bottom:8px;letter-spacing:.06em;font-weight:700;text-transform:uppercase">System info</div>
      <div style="font-size:12px;color:#94a3b8;margin-bottom:4px">DB · <span style="color:#64748b;font-weight:500">{config.DB_MODE}</span></div>
      <div style="font-size:12px;color:#94a3b8;margin-bottom:4px">OCR · <span style="color:#64748b;font-weight:500">{config.OCR_ENGINE}</span></div>
      <div style="font-size:12px;color:#94a3b8">UTC · <span style="color:#64748b;font-weight:500">{datetime.utcnow().strftime('%H:%M:%S')}</span></div>
    </div>
    """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# LIVE MONITOR
# ═══════════════════════════════════════════════════════════════════════════
if page == "Live Monitor":
    stats       = db_logger.get_today_stats()
    total       = stats.get("total") or 0
    residents   = stats.get("residents") or 0
    visitors    = stats.get("visitors") or 0
    blacklisted = stats.get("blacklisted") or 0

    st.markdown(f"""
    <div class="topbar">
      <div>
        <div class="page-title">Live monitor</div>
        <div class="page-sub">{datetime.now().strftime('%A, %d %B %Y · %H:%M:%S')}</div>
      </div>
      <div class="live-badge"><span class="live-dot"></span>Live</div>
    </div>
    """, unsafe_allow_html=True)

    # KPIs
    st.markdown(f"""
    <div class="kpi-grid">
      <div class="kpi kpi-blue">
        <div class="kpi-label">Total events
          <div class="kpi-icon"><svg viewBox="0 0 24 24"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg></div>
        </div>
        <div class="kpi-val">{total}</div>
        <div class="kpi-sub">Today · all types</div>
      </div>
      <div class="kpi kpi-green">
        <div class="kpi-label">Residents
          <div class="kpi-icon"><svg viewBox="0 0 24 24"><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/></svg></div>
        </div>
        <div class="kpi-val">{residents}</div>
        <div class="kpi-sub">Gate opened automatically</div>
      </div>
      <div class="kpi kpi-amber">
        <div class="kpi-label">Visitors
          <div class="kpi-icon"><svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2"/><circle cx="12" cy="7" r="4"/></svg></div>
        </div>
        <div class="kpi-val">{visitors}</div>
        <div class="kpi-sub">Flagged for review</div>
      </div>
      <div class="kpi kpi-red">
        <div class="kpi-label">Alerts
          <div class="kpi-icon"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg></div>
        </div>
        <div class="kpi-val">{blacklisted}</div>
        <div class="kpi-sub">Security threats today</div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    recent = db_logger.get_recent_logs(limit=200)
    df = pd.DataFrame(recent) if recent else pd.DataFrame()
    most_recent = recent[0] if recent else None

    # Mid row — last detection + gate + feed
    col1, col2, col3 = st.columns(3)

    with col1:
        if most_recent:
            atype = most_recent.get("access_type","")
            conf  = most_recent.get("confidence",0) or 0
            st.markdown(f"""
            <div class="card">
              <div class="card-label">Last detection</div>
              <div class="car-svg">{CAR_SVG}</div>
              <div class="det-plate">{most_recent.get('plate_number','—')}</div>
              <div style="display:flex;gap:6px;margin-bottom:8px">
                {access_pill(atype)}
                {dir_pill(most_recent.get('direction',''))}
              </div>
              <div class="det-meta">{fmt_ts(str(most_recent.get('timestamp','')))} · conf {round(conf*100)}%</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown('<div class="card"><div class="card-label">Last detection</div><div style="color:#cbd5e1;font-size:12px;padding:20px 0;text-align:center">No detections yet</div></div>', unsafe_allow_html=True)

    with col2:
        gate_open = (most_recent and most_recent.get("gate_opened") and
                     most_recent.get("access_type") == "RESIDENT")
        if gate_open:
            st.markdown(f"""
            <div class="card" style="text-align:center">
              <div class="card-label" style="text-align:left">Gate status</div>
              <div class="gate-wrap">
                <div class="gate-circle gate-open-c">{GATE_OPEN_SVG}</div>
                <div class="gate-label gate-open-lbl">OPEN</div>
                <div class="gate-sub">Resident access granted</div>
              </div>
            </div>""", unsafe_allow_html=True)
        else:
            st.markdown(f"""
            <div class="card" style="text-align:center">
              <div class="card-label" style="text-align:left">Gate status</div>
              <div class="gate-wrap">
                <div class="gate-circle gate-closed-c">{GATE_CLOSED_SVG}</div>
                <div class="gate-label gate-closed-lbl">CLOSED</div>
                <div class="gate-sub">Awaiting detection</div>
              </div>
            </div>""", unsafe_allow_html=True)

    with col3:
        if not df.empty:
            items = ""
            for _, row in df.head(6).iterrows():
                atype = row.get("access_type","")
                items += f"""
                <div class="feed-item">
                  <div class="feed-dot" style="background:{feed_dot_color(atype)}"></div>
                  <span class="feed-plate">{row.get('plate_number','')}</span>
                  {feed_tag(atype)}
                  <span class="feed-time">{fmt_ts(str(row.get('timestamp','')))}</span>
                </div>"""
            st.markdown(f'<div class="card"><div class="card-label">Live event feed</div>{items}</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="card"><div class="card-label">Live event feed</div><div style="color:#cbd5e1;font-size:12px;padding:20px 0;text-align:center">No events yet</div></div>', unsafe_allow_html=True)

    # Security alerts
    if not df.empty:
        alerts = df[df["access_type"] == "BLACKLISTED"].head(2)
        if not alerts.empty:
            st.markdown('<div class="section-label">Security alerts</div>', unsafe_allow_html=True)
            for _, row in alerts.iterrows():
                st.markdown(f"""
                <div class="alert-item">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2" style="flex-shrink:0">
                    <path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/>
                    <line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
                  </svg>
                  <div>
                    <div class="alert-plate">{row['plate_number']} — blacklisted plate detected</div>
                    <div class="alert-meta">Access denied · gate remained closed</div>
                  </div>
                  <div class="alert-time">{fmt_ts(str(row['timestamp']))}</div>
                </div>""", unsafe_allow_html=True)

    # Bottom row — table + glance
    st.markdown('<div class="section-label">Recent events</div>', unsafe_allow_html=True)
    bot1, bot2 = st.columns([3, 1])

    with bot1:
        if not df.empty:
            rows_html = ""
            for _, row in df.head(20).iterrows():
                atype   = row.get("access_type","")
                cls_map = {"RESIDENT":"r-row","VISITOR":"v-row","BLACKLISTED":"b-row"}
                row_cls = cls_map.get(atype,"")
                p_cls   = "plate-mono plate-alert" if atype == "BLACKLISTED" else "plate-mono"
                conf    = row.get("confidence",0) or 0
                rows_html += f"""
                <tr class="{row_cls}">
                  <td><span class="ts-cell">{fmt_ts(str(row.get('timestamp','')))}</span></td>
                  <td><span class="{p_cls}">{row.get('plate_number','')}</span></td>
                  <td>{access_pill(atype)}</td>
                  <td>{dir_pill(row.get('direction',''))}</td>
                  <td>{gate_html(row.get('gate_opened'), atype)}</td>
                  <td>{conf_html(conf)}</td>
                </tr>"""
            st.markdown(f"""
            <div class="ev-wrap">
              <table class="ev-tbl">
                <thead><tr>
                  <th>Time</th><th>Plate</th><th>Type</th>
                  <th>Direction</th><th>Gate</th><th>Confidence</th>
                </tr></thead>
                <tbody>{rows_html}</tbody>
              </table>
            </div>""", unsafe_allow_html=True)
        else:
            st.info("No events yet. Run python main.py --demo")

    with bot2:
        entries = stats.get("entries") or 0
        exits   = stats.get("exits") or 0
        avg_conf = 0
        if not df.empty:
            confs = [r.get("confidence",0) or 0 for r in recent if r.get("confidence")]
            avg_conf = round(sum(confs)/len(confs)*100) if confs else 0

        st.markdown(f"""
        <div class="card">
          <div class="card-label">Today at a glance</div>
          <div class="glance-item g-green">
            <span class="glance-label">Gates opened</span>
            <span class="glance-val">{residents}</span>
          </div>
          <div class="glance-item g-amber">
            <span class="glance-label">Visitors flagged</span>
            <span class="glance-val">{visitors}</span>
          </div>
          <div class="glance-item g-red">
            <span class="glance-label">Security alerts</span>
            <span class="glance-val">{blacklisted}</span>
          </div>
          <div class="glance-item g-gray">
            <span class="glance-label">Avg confidence</span>
            <span class="glance-val">{avg_conf}%</span>
          </div>
        </div>
        """, unsafe_allow_html=True)

    # Hourly chart
    if not df.empty:
        st.markdown('<div class="section-label">Hourly traffic</div>', unsafe_allow_html=True)
        try:
            df["ts_local"] = (pd.to_datetime(df["timestamp"])
                .dt.tz_localize("UTC").dt.tz_convert("Asia/Kolkata"))
            today_local = df["ts_local"].dt.date.max()
            df_today = df[df["ts_local"].dt.date == today_local].copy()
            if not df_today.empty:
                df_today["hour"] = df_today["ts_local"].dt.hour
                hourly = df_today.groupby(["hour","access_type"]).size().reset_index(name="count")
                colors = {"RESIDENT":"#22c55e","VISITOR":"#f59e0b","BLACKLISTED":"#ef4444"}
                fig = go.Figure()
                for atype, color in colors.items():
                    h = hourly[hourly["access_type"] == atype]
                    if not h.empty:
                        fig.add_trace(go.Bar(x=h["hour"],y=h["count"],
                            name=atype.capitalize(),marker_color=color,marker_line_width=0))
                fig.update_layout(
                    barmode="stack",height=180,
                    margin=dict(l=0,r=0,t=0,b=0),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(family="Inter",color="#94a3b8",size=10),
                    legend=dict(orientation="h",y=1.15,x=0,
                                font=dict(size=10),bgcolor="rgba(0,0,0,0)"),
                    xaxis=dict(showgrid=False,tickfont=dict(size=9,color="#94a3b8"),
                               tickmode="linear",dtick=1),
                    yaxis=dict(showgrid=True,gridcolor="#f1f5f9",
                               tickfont=dict(size=9,color="#94a3b8"),zeroline=False),
                )
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar":False})
        except Exception:
            pass


# ═══════════════════════════════════════════════════════════════════════════
# ACCESS LOGS
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Access Logs":
    st.markdown('<div style="font-size:22px;font-weight:700;color:#0f172a;padding:20px 0 16px;border-bottom:1px solid #e8ecf1;margin-bottom:20px">Access logs</div>', unsafe_allow_html=True)
    filter_type = st.selectbox("Filter by type", ["All","RESIDENT","VISITOR","BLACKLISTED"], label_visibility="collapsed")
    logs = db_logger.get_recent_logs(limit=500)
    df = pd.DataFrame(logs) if logs else pd.DataFrame()
    if not df.empty and filter_type != "All":
        df = df[df["access_type"] == filter_type]
    if not df.empty:
        rows_html = ""
        for _, row in df.iterrows():
            atype = row.get("access_type","")
            cls_map = {"RESIDENT":"r-row","VISITOR":"v-row","BLACKLISTED":"b-row"}
            p_cls = "plate-mono plate-alert" if atype == "BLACKLISTED" else "plate-mono"
            conf = row.get("confidence",0) or 0
            rows_html += f"""<tr class="{cls_map.get(atype,'')}">
              <td><span class="ts-cell">{fmt_ts(str(row.get('timestamp','')))}</span></td>
              <td><span class="{p_cls}">{row.get('plate_number','')}</span></td>
              <td>{access_pill(atype)}</td>
              <td>{dir_pill(row.get('direction',''))}</td>
              <td>{gate_html(row.get('gate_opened'),atype)}</td>
              <td>{conf_html(conf)}</td>
            </tr>"""
        st.markdown(f'<div class="ev-wrap"><table class="ev-tbl"><thead><tr><th>Time</th><th>Plate</th><th>Type</th><th>Direction</th><th>Gate</th><th>Confidence</th></tr></thead><tbody>{rows_html}</tbody></table></div>', unsafe_allow_html=True)
    else:
        st.info("No logs found.")


# ═══════════════════════════════════════════════════════════════════════════
# RESIDENTS
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Residents":
    st.markdown('<div style="font-size:22px;font-weight:700;color:#0f172a;padding:20px 0 16px;border-bottom:1px solid #e8ecf1;margin-bottom:20px">Resident registry</div>', unsafe_allow_html=True)
    conn = get_connection()
    rows = conn.execute("SELECT * FROM residents_registry ORDER BY registered_at DESC").fetchall()
    data = [dict(r) for r in rows]
    if data:
        rows_html = ""
        for r in data:
            ac = "#16a34a" if r.get("is_active") else "#94a3b8"
            al = "Active" if r.get("is_active") else "Inactive"
            rows_html += f"""<tr class="r-row">
              <td><span class="plate-mono">{r.get('plate_number','')}</span></td>
              <td style="font-weight:600;color:#0f172a;font-size:13px">{r.get('owner_name','')}</td>
              <td style="color:#64748b;font-size:12px">{r.get('flat_number','')}</td>
              <td style="color:#94a3b8;font-size:12px">{r.get('phone','—')}</td>
              <td style="color:#94a3b8;font-size:12px">{r.get('vehicle_make','—')}</td>
              <td style="color:{ac};font-size:11px;font-weight:700">{al}</td>
            </tr>"""
        st.markdown(f'<div class="ev-wrap" style="margin-bottom:24px"><table class="ev-tbl"><thead><tr><th>Plate</th><th>Owner</th><th>Flat</th><th>Phone</th><th>Vehicle</th><th>Status</th></tr></thead><tbody>{rows_html}</tbody></table></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-label">Register new resident</div>', unsafe_allow_html=True)
    with st.form("add_resident"):
        c1,c2 = st.columns(2)
        with c1:
            plate = st.text_input("Plate number", placeholder="MH12AB1234").upper()
            owner = st.text_input("Owner name")
            flat  = st.text_input("Flat / unit", placeholder="A-304")
        with c2:
            phone = st.text_input("Phone (optional)")
            make  = st.text_input("Vehicle (optional)", placeholder="Maruti Swift")
        if st.form_submit_button("Register resident", use_container_width=True):
            if not plate or not owner or not flat:
                st.error("Plate, owner, and flat are required.")
            elif not config.PLATE_REGEX.match(plate):
                st.error(f"'{plate}' doesn't match the plate format.")
            else:
                db_logger.add_resident(plate,owner,flat,phone,make)
                st.success(f"Resident {owner} ({plate}) registered.")
                st.rerun()


# ═══════════════════════════════════════════════════════════════════════════
# BLACKLIST
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Blacklist":
    st.markdown('<div style="font-size:22px;font-weight:700;color:#0f172a;padding:20px 0 16px;border-bottom:1px solid #e8ecf1;margin-bottom:20px">Blacklist</div>', unsafe_allow_html=True)
    bl = db_logger.get_all_blacklist()
    if bl:
        rows_html = ""
        for r in bl:
            rows_html += f"""<tr class="b-row">
              <td><span class="plate-mono plate-alert">{r.get('plate_number','')}</span></td>
              <td style="color:#dc2626;font-size:12px">{r.get('reason','')}</td>
              <td style="color:#94a3b8;font-size:11px">{r.get('added_by','')}</td>
              <td><span class="ts-cell">{fmt_ts(str(r.get('added_at','')))}</span></td>
            </tr>"""
        st.markdown(f'<div class="ev-wrap" style="margin-bottom:24px"><table class="ev-tbl"><thead><tr><th>Plate</th><th>Reason</th><th>Added by</th><th>Date</th></tr></thead><tbody>{rows_html}</tbody></table></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-label">Add to blacklist</div>', unsafe_allow_html=True)
    with st.form("add_blacklist"):
        c1,c2 = st.columns(2)
        with c1:
            plate  = st.text_input("Plate number").upper()
            reason = st.text_input("Reason", placeholder="FIR #2026/1234")
        with c2:
            added_by = st.text_input("Added by", value="security_admin")
        if st.form_submit_button("Add to blacklist", use_container_width=True):
            if not plate or not reason:
                st.error("Plate and reason required.")
            else:
                db_logger.add_to_blacklist(plate,reason,added_by)
                st.success(f"{plate} added to blacklist.")
                st.rerun()


# ═══════════════════════════════════════════════════════════════════════════
# REPORTS
# ═══════════════════════════════════════════════════════════════════════════
elif page == "Reports":
    st.markdown('<div style="font-size:22px;font-weight:700;color:#0f172a;padding:20px 0 16px;border-bottom:1px solid #e8ecf1;margin-bottom:20px">Reports & export</div>', unsafe_allow_html=True)
    c1,c2 = st.columns([2,1])
    with c1:
        export_date = st.date_input("Select date", value=datetime.now().date())
    with c2:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Export CSV", use_container_width=True, type="primary"):
            result = export_day(export_date.isoformat())
            if result:
                st.success(f"Exported: `{result}`")
                with open(result,"rb") as f:
                    st.download_button("Download", f, file_name=result.name, mime="text/csv", use_container_width=True)
            else:
                st.warning("No unexported data for that date.")
    reports = sorted(config.REPORT_DIR.glob("*.csv"), reverse=True)
    if reports:
        st.markdown('<div class="section-label" style="margin-top:16px">Saved reports</div>', unsafe_allow_html=True)
        for r in reports:
            with open(r,"rb") as f:
                st.download_button(r.name, f, file_name=r.name, mime="text/csv")


if auto_refresh and page == "Live Monitor":
    time.sleep(5)
    st.rerun()
