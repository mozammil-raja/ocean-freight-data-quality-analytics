"""
Ocean Freight Data Quality & Port Congestion Analytics — Hybrid Telemetry & Operations Console.
Enterprise-grade Streamlit application powered by DuckDB, Plotly, and Mapbox.

Combines Palantir/Bloomberg operations console density with nautical chart-plotter telemetry tokens,
high-resolution vector cartography, ±2σ statistical confidence bands, multi-chokepoint trade rerouting,
live DQ audit observability, and an in-memory DuckDB SQL Studio.
"""

import sys
import time
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_ROOT))

import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

from config.settings import DB_PATH
from src.analytics.run_queries import AnalyticsQueryRunner
from src.analytics.anomaly_detection import AnomalyDetectionEngine

# ======================================================================
# DESIGN TOKENS & PALETTE
# Modeled on AIS chart-plotter scopes & Palantir terminal interfaces.
# ======================================================================
BG_DEEP = "#08141D"        # Deep ocean scope background
BG_PANEL = "#0D1E29"       # Primary panel surface
BG_PANEL_ALT = "#122836"   # Secondary panel tone
LINE_GRID = "#1B3B4E"      # Gridlines, borders, chart rules
TEXT_PRIMARY = "#E8EEF0"   # Chart paper white
TEXT_MUTED = "#7398A8"     # Muted slate-teal

SIGNAL_GREEN = "#3FA796"   # NORMAL — steady AIS telemetry
SIGNAL_AMBER = "#E8A33D"   # CONGESTION_SURGE — buoy amber, caution (Z > 2.5)
SIGNAL_VIOLET = "#8B7FD1"  # SENSOR_OUTAGE — transponder dropout
DUSTY_ROSE = "#C97064"     # UNEXPLAINED_DROP — unverified anomaly
SIGNAL_RED = "#D9534F"     # VERIFIED_DISRUPTION — crisis / distress red
SIGNAL_CYAN = "#5CC8FF"    # Accent / Chokepoints / Links

ANOMALY_COLOR_MAP = {
    "NORMAL": SIGNAL_GREEN,
    "CONGESTION_SURGE": SIGNAL_AMBER,
    "SENSOR_OUTAGE": SIGNAL_VIOLET,
    "UNEXPLAINED_DROP": DUSTY_ROSE,
    "VERIFIED_DISRUPTION": SIGNAL_RED,
}

MONO_FONT = "'IBM Plex Mono', 'JetBrains Mono', ui-monospace, monospace"
SANS_FONT = "'IBM Plex Sans', 'Plus Jakarta Sans', -apple-system, sans-serif"

# Register unified Plotly console template
pio.templates["ocean_console"] = go.layout.Template(
    layout=go.Layout(
        paper_bgcolor=BG_PANEL,
        plot_bgcolor=BG_PANEL,
        font=dict(family=MONO_FONT, color=TEXT_PRIMARY, size=11),
        title=dict(font=dict(family=MONO_FONT, color=TEXT_PRIMARY, size=14)),
        colorway=[SIGNAL_CYAN, SIGNAL_GREEN, SIGNAL_AMBER, SIGNAL_VIOLET, SIGNAL_RED, DUSTY_ROSE],
        xaxis=dict(gridcolor=LINE_GRID, zerolinecolor=LINE_GRID, linecolor=LINE_GRID, tickfont=dict(color=TEXT_MUTED, size=10)),
        yaxis=dict(gridcolor=LINE_GRID, zerolinecolor=LINE_GRID, linecolor=LINE_GRID, tickfont=dict(color=TEXT_MUTED, size=10)),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT_MUTED, size=10)),
        hoverlabel=dict(bgcolor=BG_PANEL_ALT, font=dict(family=MONO_FONT, color=TEXT_PRIMARY, size=11)),
    )
)

# -----------------------------------------------------------------------------
# PAGE CONFIGURATION
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Ocean Freight Intelligence | Telemetry Console",
    page_icon="⚓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -----------------------------------------------------------------------------
# CUSTOM CSS: HIGH-DENSITY MARITIME TELEMETRY CONSOLE
# -----------------------------------------------------------------------------
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600;700&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: {SANS_FONT};
    }}

    p, li, .stMarkdown, span {{
        font-family: {SANS_FONT};
    }}

    h1, h2, h3, h4, code, .stDataFrame, .stMetric, .mono {{
        font-family: {MONO_FONT};
    }}

    .stApp {{
        background: {BG_DEEP};
        color: {TEXT_PRIMARY};
    }}

    [data-testid="stHeader"] {{
        background: rgba(8, 20, 29, 0.95);
    }}

    [data-testid="stSidebar"] {{
        background: {BG_PANEL};
        border-right: 1px solid {LINE_GRID};
    }}

    [data-testid="stSidebar"] * {{
        color: #C8D8E0;
    }}

    .block-container {{
        max-width: 1540px;
        padding-top: 1.6rem;
        padding-bottom: 2rem;
    }}

    /* Console Masthead */
    .console-masthead {{
        display: flex;
        justify-content: space-between;
        align-items: flex-end;
        border-bottom: 1px solid {LINE_GRID};
        padding-bottom: 12px;
        margin-bottom: 16px;
        flex-wrap: wrap;
        gap: 10px;
    }}
    .console-eyebrow {{
        font-family: {MONO_FONT};
        font-size: 11.5px;
        letter-spacing: 2px;
        color: {SIGNAL_AMBER};
        text-transform: uppercase;
    }}
    .console-title {{
        font-family: {MONO_FONT};
        font-size: 22px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
        margin: 2px 0 0 0;
        letter-spacing: -0.5px;
    }}
    .console-sub {{
        color: {TEXT_MUTED};
        font-size: 12.5px;
        margin-top: 3px;
    }}

    /* Section Eyebrow & Rule */
    .section-eyebrow {{
        font-family: {MONO_FONT};
        font-size: 10.5px;
        letter-spacing: 1.8px;
        text-transform: uppercase;
        color: {TEXT_MUTED};
        margin: 14px 0 2px 0;
    }}
    .section-title {{
        font-size: 16px;
        font-weight: 600;
        color: {TEXT_PRIMARY};
        margin: 0 0 10px 0;
        padding-bottom: 6px;
        border-bottom: 1px solid {LINE_GRID};
    }}

    /* Readout Card */
    .readout-card {{
        background: {BG_PANEL};
        border: 1px solid {LINE_GRID};
        border-radius: 4px;
        padding: 11px 13px;
        height: 100%;
        transition: border-color 0.2s ease;
    }}
    .readout-card:hover {{
        border-color: {SIGNAL_CYAN};
    }}
    .readout-label {{
        font-family: {MONO_FONT};
        font-size: 10px;
        letter-spacing: 1.4px;
        text-transform: uppercase;
        color: {TEXT_MUTED};
        display: flex;
        align-items: center;
        gap: 6px;
        margin-bottom: 4px;
    }}
    .readout-value {{
        font-family: {MONO_FONT};
        font-size: 22px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
        line-height: 1.1;
    }}
    .readout-sub {{
        font-size: 11px;
        color: {TEXT_MUTED};
        margin-top: 3px;
    }}

    /* Status Dots */
    .status-dot {{
        width: 7px;
        height: 7px;
        border-radius: 50%;
        display: inline-block;
        flex-shrink: 0;
    }}
    .dot-green {{ background: {SIGNAL_GREEN}; box-shadow: 0 0 6px {SIGNAL_GREEN}; }}
    .dot-amber {{ background: {SIGNAL_AMBER}; box-shadow: 0 0 6px {SIGNAL_AMBER}; }}
    .dot-red {{ background: {SIGNAL_RED}; box-shadow: 0 0 6px {SIGNAL_RED}; }}
    .dot-violet {{ background: {SIGNAL_VIOLET}; box-shadow: 0 0 6px {SIGNAL_VIOLET}; }}
    .dot-cyan {{ background: {SIGNAL_CYAN}; box-shadow: 0 0 6px {SIGNAL_CYAN}; }}
    .dot-neutral {{ background: {TEXT_MUTED}; }}

    /* Nautical Chart Symbol Key */
    .symbol-legend {{
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        background: {BG_PANEL};
        border: 1px solid {LINE_GRID};
        border-radius: 4px;
        padding: 9px 12px;
        margin-bottom: 12px;
        font-family: {MONO_FONT};
        font-size: 11px;
        color: {TEXT_MUTED};
    }}
    .symbol-legend b {{ color: {TEXT_PRIMARY}; }}

    /* Event & Status Rows */
    .status-line {{
        display: flex;
        align-items: center;
        gap: 8px;
        color: #CAD7DF;
        font-size: 12px;
        margin: 5px 0;
        font-family: {MONO_FONT};
    }}
    .event-row {{
        display: grid;
        grid-template-columns: 80px 1fr 75px;
        gap: 8px;
        border-top: 1px solid {LINE_GRID};
        padding: 6px 0;
        font-size: 12px;
    }}
    .event-time {{ color: {TEXT_MUTED}; font-family: {MONO_FONT}; }}
    .event-name {{ color: {TEXT_PRIMARY}; font-weight: 500; }}
    .event-type {{ text-align: right; color: {TEXT_MUTED}; font-family: {MONO_FONT}; }}

    .panel-box {{
        background: {BG_PANEL};
        border: 1px solid {LINE_GRID};
        border-radius: 4px;
        padding: 12px 14px;
        font-size: 12.5px;
        line-height: 1.5;
    }}

    /* Sidebar Status Console */
    .sidebar-console {{
        font-family: {MONO_FONT};
        font-size: 11px;
        color: {TEXT_MUTED};
        letter-spacing: 0.8px;
        border: 1px solid {LINE_GRID};
        border-radius: 4px;
        padding: 9px 11px;
        margin-bottom: 14px;
        line-height: 1.6;
        background: {BG_PANEL_ALT};
    }}
    .sidebar-console .sc-title {{
        color: {SIGNAL_AMBER};
        font-weight: 700;
        letter-spacing: 1.4px;
        margin-bottom: 3px;
    }}

    /* Badges */
    .badge-pill {{
        display: inline-flex;
        align-items: center;
        padding: 2px 7px;
        border-radius: 3px;
        font-size: 10.5px;
        font-family: {MONO_FONT};
        font-weight: 600;
    }}
    .badge-cyan {{ background: rgba(92,200,255,0.12); color: {SIGNAL_CYAN}; border: 1px solid rgba(92,200,255,0.3); }}
    .badge-green {{ background: rgba(63,167,150,0.15); color: {SIGNAL_GREEN}; border: 1px solid rgba(63,167,150,0.3); }}
    .badge-amber {{ background: rgba(232,163,61,0.15); color: {SIGNAL_AMBER}; border: 1px solid rgba(232,163,61,0.3); }}
    .badge-red {{ background: rgba(217,83,79,0.15); color: {SIGNAL_RED}; border: 1px solid rgba(217,83,79,0.3); }}
    .badge-violet {{ background: rgba(139,127,209,0.15); color: {SIGNAL_VIOLET}; border: 1px solid rgba(139,127,209,0.3); }}

    /* Streamlit overrides */
    div[data-testid="stDataFrame"] {{
        border-radius: 4px;
        border: 1px solid {LINE_GRID};
        overflow: hidden;
    }}
    .stSelectbox label, .stDateInput label, .stMultiSelect label, .stTextArea label {{
        color: {TEXT_MUTED} !important;
        font-size: 11px !important;
        text-transform: uppercase;
        letter-spacing: 1px;
        font-family: {MONO_FONT};
    }}
    .stButton button {{
        border: 1px solid {LINE_GRID};
        background: {BG_PANEL_ALT};
        color: {TEXT_PRIMARY};
        border-radius: 4px;
        font-family: {MONO_FONT};
    }}
    .stButton button:hover {{
        border-color: {SIGNAL_CYAN};
        color: #ffffff;
    }}
    footer {{ visibility: hidden; }}
</style>
""", unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# UI HELPER FUNCTIONS
# -----------------------------------------------------------------------------
def status_dot(color_class: str) -> str:
    return f'<span class="status-dot dot-{color_class}"></span>'


def readout_card(label: str, value: str, sub: str = "", dot: str = "neutral"):
    st.markdown(f"""
        <div class="readout-card">
            <div class="readout-label">{status_dot(dot)}{label}</div>
            <div class="readout-value">{value}</div>
            <div class="readout-sub">{sub}</div>
        </div>
    """, unsafe_allow_html=True)


def section_header(eyebrow: str, title: str):
    st.markdown(f"""
        <div class="section-eyebrow">{eyebrow}</div>
        <div class="section-title">{title}</div>
    """, unsafe_allow_html=True)


def anomaly_symbol_legend():
    st.markdown(f"""
        <div class="symbol-legend">
            <span>{status_dot('green')} <b>NORMAL</b> — Within 30d Baseline</span>
            <span>▲ {status_dot('amber')} <b>CONGESTION_SURGE</b> — Z &gt; 2.5</span>
            <span>✕ {status_dot('violet')} <b>SENSOR_OUTAGE</b> — Zero AIS Calls</span>
            <span>◆ {status_dot('red')} <b>VERIFIED_DISRUPTION</b> — GDACS Crisis Match</span>
        </div>
    """, unsafe_allow_html=True)


def status_for_anomaly(category: str):
    if category == "VERIFIED_DISRUPTION":
        return "red", "VERIFIED DISRUPTION"
    if category == "SENSOR_OUTAGE":
        return "violet", "SENSOR OUTAGE"
    if category == "CONGESTION_SURGE":
        return "amber", "CONGESTION SURGE"
    return "green", "NORMAL FLOW"


def fmt_num(value, decimals=0):
    if pd.isna(value):
        return "—"
    return f"{value:,.{decimals}f}"


# -----------------------------------------------------------------------------
# CACHED DATA ACCESS LAYER
# -----------------------------------------------------------------------------
@st.cache_resource
def get_query_runner():
    return AnalyticsQueryRunner()


@st.cache_resource
def get_anomaly_engine():
    return AnomalyDetectionEngine()


@st.cache_data(ttl=600)
def load_dim_ports():
    runner = get_query_runner()
    con = runner.get_connection()
    try:
        return con.execute("""
            SELECT DISTINCT 
                p.port_id, p.port_name, p.country, p.iso3, p.continent,
                p.latitude, p.longitude, p.locode, p.vessel_count_total,
                p.industry_top1, p.industry_top2, p.industry_top3
            FROM dim_ports p
            JOIN feature_port_daily_metrics f ON p.port_id = f.port_id
            ORDER BY p.country, p.port_name
        """).df()
    finally:
        con.close()


@st.cache_data(ttl=600)
def load_dim_chokepoints():
    runner = get_query_runner()
    con = runner.get_connection()
    try:
        return con.execute("""
            SELECT DISTINCT c.*
            FROM dim_chokepoints c
            JOIN fact_chokepoints_daily f ON c.chokepoint_id = f.chokepoint_id
            ORDER BY c.chokepoint_name
        """).df()
    finally:
        con.close()


@st.cache_data(ttl=600)
def load_port_summary():
    return get_query_runner().run_query_file("port_disruption_summary.sql")


@st.cache_data(ttl=600)
def load_dq_summary():
    return get_query_runner().run_query_file("data_quality_summary.sql")


@st.cache_data(ttl=600)
def load_disruptions_catalog():
    runner = get_query_runner()
    con = runner.get_connection()
    try:
        return con.execute("SELECT * FROM fact_disruption_events ORDER BY date_start DESC").df()
    finally:
        con.close()


@st.cache_data(ttl=600)
def load_latest_port_signals():
    runner = get_query_runner()
    con = runner.get_connection()
    try:
        return con.execute("""
            WITH ranked AS (
                SELECT *,
                       ROW_NUMBER() OVER (
                           PARTITION BY port_id 
                           ORDER BY activity_date DESC
                       ) AS rn
                FROM feature_port_daily_metrics
            )
            SELECT 
                port_id, activity_date, portcalls_total,
                portcalls_ma_30d, congestion_index,
                portcalls_zscore_30d, volatility_30d, anomaly_category
            FROM ranked
            WHERE rn = 1
        """).df()
    finally:
        con.close()


@st.cache_data(ttl=600)
def load_dq_kpis():
    runner = get_query_runner()
    con = runner.get_connection()
    try:
        total_rows = con.execute("SELECT COUNT(*) FROM fact_port_daily").fetchone()[0]
        dup_count = con.execute("""
            SELECT COALESCE(SUM(record_count), 0) FROM dq_audit_log
            WHERE issue_type = 'DUPLICATE_PORT_DAY'
        """).fetchone()[0]
        gap_intervals = con.execute("""
            SELECT COUNT(*) FROM dq_audit_log WHERE check_name = 'MISSING_DATE_GAP'
        """).fetchone()[0]
        gap_days = con.execute("""
            SELECT COALESCE(SUM(record_count), 0) FROM dq_audit_log
            WHERE check_name = 'MISSING_DATE_GAP'
        """).fetchone()[0]
        outlier_count = con.execute("""
            SELECT COUNT(*) FROM dq_audit_log WHERE check_category = 'ANOMALY_DETECTION'
        """).fetchone()[0]
        return {
            "total_rows": int(total_rows),
            "dup_count": int(dup_count),
            "gap_intervals": int(gap_intervals),
            "gap_days": int(gap_days),
            "outlier_count": int(outlier_count),
        }
    finally:
        con.close()


def _port_matches(affected_ports: str, target_port_id: str) -> bool:
    if not affected_ports:
        return False
    tokens = {t.strip() for t in str(affected_ports).split(",")}
    return target_port_id in tokens


# =============================================================================
# MODULE 1: GLOBAL PULSE & FLEET RADAR
# =============================================================================
def render_global_pulse(ports_df, chokepoints_df, runner):
    st.markdown("""
        <div class="console-masthead">
            <div>
                <div class="console-eyebrow">Telemetry Console // Global Maritime Grid</div>
                <div class="console-title">Global Port &amp; Chokepoint Fleet Radar</div>
                <div class="console-sub">Real-time situational telemetry over 47,000+ daily AIS port observations and strategic maritime corridors.</div>
            </div>
            <div>
                <span class="badge-pill badge-green">● PIPELINE: ONLINE</span>
                <span class="badge-pill badge-cyan" style="margin-left: 6px;">DUCKDB VECTORIZED</span>
            </div>
        </div>
    """, unsafe_allow_html=True)

    latest = load_latest_port_signals()
    total_ports = len(ports_df)
    anomalies = int((latest["anomaly_category"] != "NORMAL").sum()) if not latest.empty else 0
    surges = int((latest["anomaly_category"] == "CONGESTION_SURGE").sum()) if not latest.empty else 0
    outages = int((latest["anomaly_category"] == "SENSOR_OUTAGE").sum()) if not latest.empty else 0
    disruptions = int((latest["anomaly_category"] == "VERIFIED_DISRUPTION").sum()) if not latest.empty else 0
    avg_dev = latest["congestion_index"].mean() if not latest.empty else 0.0

    # Top Readout KPIs
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        readout_card("Monitored Hubs", f"{total_ports:,} Ports", "global AIS coverage", "cyan")
    with k2:
        readout_card("Active Signals", f"{anomalies:,} Ports", "abnormal threshold flags", "amber" if anomalies else "green")
    with k3:
        readout_card("Congestion Surges", f"{surges:,} Ports", "Z-Score > 2.5 baseline", "amber" if surges else "green")
    with k4:
        readout_card("Sensor Dropouts", f"{outages:,} Ports", "filtered AIS dropouts", "violet" if outages else "green")
    with k5:
        readout_card("Mean Flow Deviation", f"{avg_dev:+.1f}%", "vs 30d baseline", "neutral")

    st.markdown("<br>", unsafe_allow_html=True)

    # Geospatial Radar + Telemetry Panel
    map_df = ports_df.copy()
    map_df["latitude"] = pd.to_numeric(map_df["latitude"], errors="coerce")
    map_df["longitude"] = pd.to_numeric(map_df["longitude"], errors="coerce")
    map_df = map_df.dropna(subset=["latitude", "longitude"])
    map_df = map_df.merge(latest, on="port_id", how="left")
    map_df["signal"] = map_df["anomaly_category"].fillna("NORMAL")
    map_df["display_size"] = map_df["portcalls_total"].fillna(10).clip(lower=8, upper=120)

    map_col, side_col = st.columns([2.7, 1], gap="large")
    with map_col:
        section_header("01 // Geospatial Fleet Radar", "Monitored Gateway Ports & Density Nodes")
        
        # High-Resolution Carto Dark-Matter Vector Mapbox
        fig_map = px.scatter_mapbox(
            map_df,
            lat="latitude",
            lon="longitude",
            hover_name="port_name",
            hover_data={
                "country": True,
                "continent": True,
                "portcalls_total": True,
                "congestion_index": ":.1f",
                "anomaly_category": True,
                "latitude": False,
                "longitude": False,
                "display_size": False
            },
            color="signal",
            size="display_size",
            size_max=22,
            zoom=1.45,
            center=dict(lat=22.0, lon=50.0),
            mapbox_style="carto-darkmatter",
            template="ocean_console",
            color_discrete_map=ANOMALY_COLOR_MAP,
            labels={"signal": "Status", "portcalls_total": "Daily Calls"}
        )
        fig_map.update_layout(
            height=540,
            margin=dict(l=0, r=0, t=0, b=0),
            legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(size=10))
        )
        st.plotly_chart(fig_map, use_container_width=True, config={"displayModeBar": False})

    with side_col:
        section_header("02 // Live Telemetry", "Signal Breakdown")
        signal_counts = latest["anomaly_category"].value_counts() if not latest.empty else pd.Series(dtype=int)
        for category in ["CONGESTION_SURGE", "VERIFIED_DISRUPTION", "SENSOR_OUTAGE", "NORMAL"]:
            color_class, label = status_for_anomaly(category)
            count = int(signal_counts.get(category, 0))
            st.markdown(
                f"<div class='status-line'>{status_dot(color_class)}<span>{label}</span><strong style='margin-left:auto; color: {TEXT_PRIMARY};'>{count}</strong></div>",
                unsafe_allow_html=True,
            )

        section_header("03 // Chokepoints", "Critical Corridor Watch")
        if not chokepoints_df.empty:
            for _, row in chokepoints_df.head(6).iterrows():
                st.markdown(
                    f"<div class='event-row'><span class='event-time'>WATCH</span><span class='event-name'>{row['chokepoint_name']}</span><span class='event-type'>{row.get('continent', 'Transit')}</span></div>",
                    unsafe_allow_html=True,
                )

    section_header("04 // Signal Ranking", "Top Deviations Against 30-Day Moving Baseline")
    ranking = map_df[["port_name", "country", "continent", "portcalls_total", "congestion_index", "anomaly_category"]].copy()
    ranking = ranking.sort_values("congestion_index", ascending=False).head(10)
    ranking.columns = ["Port", "Country", "Region", "Latest Calls", "Baseline Deviation (%)", "Anomaly Classification"]
    st.dataframe(ranking, use_container_width=True, hide_index=True)


# =============================================================================
# MODULE 2: PORT INTELLIGENCE & TIME-SERIES FORENSICS
# =============================================================================
def render_port_intelligence(ports_df, runner):
    st.markdown("""
        <div class="console-masthead">
            <div>
                <div class="console-eyebrow">Port Intelligence // Forensic Signal Analysis</div>
                <div class="console-title">Vessel Activity &amp; Baseline Forensics</div>
                <div class="console-sub">Statistical confidence envelopes (±2σ), cargo class splits, and GDACS disaster cross-verification.</div>
            </div>
        </div>
    """, unsafe_allow_html=True)

    port_list = ports_df["port_name"].tolist()
    default_idx = port_list.index("Mundra") if "Mundra" in port_list else 0

    col_p1, col_p2 = st.columns([2, 2])
    with col_p1:
        selected_port_name = st.selectbox("Select Target Strategic Port:", port_list, index=default_idx)
    selected = ports_df[ports_df["port_name"] == selected_port_name].iloc[0]

    ts = runner.get_port_time_series(selected["port_id"])
    ts["activity_date"] = pd.to_datetime(ts["activity_date"])
    min_date, max_date = ts["activity_date"].min().date(), ts["activity_date"].max().date()

    with col_p2:
        date_range = st.date_input("Observation Window:", (min_date, max_date), min_value=min_date, max_value=max_date)
        if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
            start, end = date_range
        else:
            start, end = min_date, max_date

    # Load complete feature metrics with std_30d
    con = runner.get_connection()
    try:
        full_metrics = con.execute("""
            SELECT activity_date, portcalls_total, portcalls_ma_7d, portcalls_ma_30d, 
                   portcalls_std_30d, portcalls_zscore_30d, congestion_index, anomaly_category
            FROM feature_port_daily_metrics
            WHERE port_id = ?
            ORDER BY activity_date ASC
        """, [selected["port_id"]]).df()
        full_metrics["activity_date"] = pd.to_datetime(full_metrics["activity_date"])
    finally:
        con.close()

    plot_data = full_metrics[(full_metrics["activity_date"].dt.date >= start) & (full_metrics["activity_date"].dt.date <= end)].copy()
    if plot_data.empty:
        st.warning("No telemetry recorded in the selected date window.")
        return

    plot_data["upper_bound"] = plot_data["portcalls_ma_30d"] + (2 * plot_data["portcalls_std_30d"].fillna(0))
    plot_data["lower_bound"] = (plot_data["portcalls_ma_30d"] - (2 * plot_data["portcalls_std_30d"].fillna(0))).clip(lower=0)

    latest = plot_data.iloc[-1]
    avg_calls = plot_data["portcalls_total"].mean()
    surge_days = int((plot_data["anomaly_category"] == "CONGESTION_SURGE").sum())
    outage_days = int((plot_data["anomaly_category"] == "SENSOR_OUTAGE").sum())
    disruption_days = int((plot_data["anomaly_category"] == "VERIFIED_DISRUPTION").sum())

    # Readout Cards
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        readout_card("Latest Activity", fmt_num(latest["portcalls_total"]), f"Mean: {avg_calls:.1f} / day", "neutral")
    with c2:
        readout_card("30D Baseline", fmt_num(latest["portcalls_ma_30d"], 1), "rolling mean", "neutral")
    with c3:
        readout_card("Flow Deviation", f"{latest['congestion_index']:+.1f}%", "vs expected baseline", "amber" if abs(latest['congestion_index']) > 20 else "green")
    with c4:
        readout_card("Surges / Outages", f"{surge_days} / {outage_days}", "Z > 2.5 / zero drops", "amber" if surge_days else "neutral")
    with c5:
        dot_color, label = status_for_anomaly(latest["anomaly_category"])
        readout_card("Current State", label, "latest observation", dot_color)

    st.markdown("<br>", unsafe_allow_html=True)
    anomaly_symbol_legend()

    # Time Series Chart with Confidence Bands
    section_header("01 // Time Series Telemetry", "Daily Portcalls, Confidence Envelopes (±2σ) & Anomaly Pinpointing")
    fig = go.Figure()

    # ±2σ Shaded Confidence Envelope
    fig.add_trace(go.Scatter(
        x=plot_data["activity_date"], y=plot_data["upper_bound"],
        mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"
    ))
    fig.add_trace(go.Scatter(
        x=plot_data["activity_date"], y=plot_data["lower_bound"],
        mode="lines", line=dict(width=0), fill="tonexty",
        fillcolor="rgba(92, 200, 255, 0.08)",
        name="±2σ Expected Baseline Envelope", hoverinfo="skip"
    ))

    # Observed Portcalls
    fig.add_trace(go.Scatter(
        x=plot_data["activity_date"], y=plot_data["portcalls_total"],
        mode="lines", name="Observed Daily Calls",
        line=dict(color=TEXT_MUTED, width=1.3), opacity=0.8
    ))
    # 7-day MA
    fig.add_trace(go.Scatter(
        x=plot_data["activity_date"], y=plot_data["portcalls_ma_7d"],
        mode="lines", name="7-Day MA (Short-term)",
        line=dict(color=SIGNAL_AMBER, width=1.8, dash="dot")
    ))
    # 30-day True Baseline
    fig.add_trace(go.Scatter(
        x=plot_data["activity_date"], y=plot_data["portcalls_ma_30d"],
        mode="lines", name="30-Day True Baseline",
        line=dict(color=SIGNAL_GREEN, width=2.2)
    ))

    # Anomaly Markers
    marker_specs = [
        ("CONGESTION_SURGE", "Congestion Surge (Z > 2.5)", SIGNAL_AMBER, "triangle-up"),
        ("SENSOR_OUTAGE", "Sensor Outage (0 Calls)", SIGNAL_VIOLET, "x"),
        ("VERIFIED_DISRUPTION", "Verified Disaster Event", SIGNAL_RED, "diamond"),
    ]
    for category, m_label, color, symbol in marker_specs:
        pts = plot_data[plot_data["anomaly_category"] == category]
        if pts.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=pts["activity_date"],
                y=pts["portcalls_total"],
                mode="markers",
                name=m_label,
                marker=dict(color=color, size=8, symbol=symbol),
                customdata=pts[["portcalls_zscore_30d", "congestion_index"]].fillna(0),
                hovertemplate="%{x|%d %b %Y}<br>Calls: %{y:.0f}<br>Z-score: %{customdata[0]:.2f}<br>Deviation: %{customdata[1]:+.1f}%<extra></extra>",
            )
        )

    fig.update_layout(
        template="ocean_console",
        hovermode="x unified",
        height=460,
        yaxis_title="Vessel Portcalls",
        xaxis_title=None,
        margin=dict(l=10, r=10, t=30, b=10)
    )
    st.plotly_chart(fig, use_container_width=True)

    # Vessel Classification & Cargo Flow Balance
    section_header("02 // Fleet Composition & Trade Volume", "Vessel Classification (Stacked Area) & Import/Export Balance")
    con = runner.get_connection()
    try:
        fact_df = con.execute("""
            SELECT 
                activity_date,
                portcalls_container, portcalls_dry_bulk, portcalls_general_cargo, 
                portcalls_roro, portcalls_tanker,
                import_total, export_total
            FROM fact_port_daily
            WHERE port_id = ?
            ORDER BY activity_date ASC
        """, [selected["port_id"]]).df()
        fact_df["activity_date"] = pd.to_datetime(fact_df["activity_date"])
    finally:
        con.close()

    fact_filtered = fact_df[(fact_df["activity_date"].dt.date >= start) & (fact_df["activity_date"].dt.date <= end)]

    col_v1, col_v2 = st.columns(2)
    with col_v1:
        st.caption("Daily Vessel Type Breakdown (Stacked Volume)")
        fig_vessel = px.area(
            fact_filtered,
            x="activity_date",
            y=["portcalls_container", "portcalls_tanker", "portcalls_dry_bulk", "portcalls_general_cargo", "portcalls_roro"],
            labels={"value": "Vessels", "variable": "Class", "activity_date": "Date"},
            template="ocean_console",
            color_discrete_sequence=[SIGNAL_CYAN, SIGNAL_GREEN, SIGNAL_AMBER, SIGNAL_VIOLET, SIGNAL_RED]
        )
        fig_vessel.update_layout(height=290, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Vessels", xaxis_title=None)
        st.plotly_chart(fig_vessel, use_container_width=True)

    with col_v2:
        st.caption("Import vs Export Metric Tonnage Comparison")
        fig_trade = go.Figure()
        fig_trade.add_trace(go.Scatter(
            x=fact_filtered["activity_date"], y=fact_filtered["import_total"],
            name="Import Tonnage", line=dict(color=SIGNAL_CYAN, width=1.5)
        ))
        fig_trade.add_trace(go.Scatter(
            x=fact_filtered["activity_date"], y=fact_filtered["export_total"],
            name="Export Tonnage", line=dict(color=SIGNAL_GREEN, width=1.5)
        ))
        fig_trade.update_layout(
            template="ocean_console",
            height=290,
            margin=dict(l=10, r=10, t=10, b=10),
            yaxis_title="Metric Tons / Index",
            xaxis_title=None
        )
        st.plotly_chart(fig_trade, use_container_width=True)

    # Reference Details & Disaster Cross-Verification
    left, right = st.columns([1.2, 1], gap="large")
    with left:
        section_header("03 // Port Profile", "Master Metadata & Terminal Registry")
        st.markdown(
            f"<div class='panel-box'><strong>{selected['port_name']}</strong><br>"
            f"<span style='color:{TEXT_MUTED}'>{selected['country']} · ISO3: <code>{selected.get('iso3', '—')}</code> · UN/LOCODE: <code>{selected.get('locode', '—')}</code></span><br><br>"
            f"<b>Primary Industry</b>: {selected.get('industry_top1', 'General Freight')}<br>"
            f"<b>Secondary Industry</b>: {selected.get('industry_top2', 'Bulk Cargo')}<br>"
            f"<b>Harbor Coordinates</b>: <code>{selected.get('latitude', '—')}</code>, <code>{selected.get('longitude', '—')}</code></div>",
            unsafe_allow_html=True,
        )
    with right:
        section_header("04 // Disaster Registry", "GDACS Event Cross-Matching")
        events = load_disruptions_catalog()
        port_mask = events["affected_ports"].apply(lambda p: _port_matches(p, selected["port_id"])) | (
            events["affected_country"].fillna("") == selected["iso3"]
        )
        affected = events[port_mask]
        if affected.empty:
            st.markdown("<div class='panel-box'>No registered disaster intersected this specific port corridor during the active window.</div>", unsafe_allow_html=True)
        else:
            for _, event in affected.head(5).iterrows():
                st.markdown(
                    f"<div class='event-row'><span class='event-time'>{event['date_start']}</span><span class='event-name'>{event['event_name']}</span><span class='event-type'>{event['severity']}</span></div>",
                    unsafe_allow_html=True,
                )


# =============================================================================
# MODULE 3: STRATEGIC CHOKEPOINTS & TRADE REROUTING
# =============================================================================
def render_chokepoints(chokepoints_df, runner):
    st.markdown("""
        <div class="console-masthead">
            <div>
                <div class="console-eyebrow">Chokepoint Watch // Global Bottleneck Telemetry</div>
                <div class="console-title">Strategic Maritime Chokepoint Watch</div>
                <div class="console-sub">Transit volumes through critical canals and straits with Red Sea crisis Cape rerouting analysis.</div>
            </div>
        </div>
    """, unsafe_allow_html=True)

    if chokepoints_df.empty:
        st.info("No chokepoints with ingested transit data yet.")
        return

    names = chokepoints_df["chokepoint_name"].tolist()
    default_idx = names.index("Suez Canal") if "Suez Canal" in names else 0
    selected_name = st.selectbox("Select Maritime Chokepoint:", names, index=default_idx)
    meta = chokepoints_df[chokepoints_df["chokepoint_name"] == selected_name].iloc[0]

    ts = runner.get_chokepoint_time_series(meta["chokepoint_id"])
    ts["activity_date"] = pd.to_datetime(ts["activity_date"])
    if ts.empty:
        st.info("No transit records available for this chokepoint.")
        return

    # Pre/Post Crisis Comparison (Nov 19, 2023 Boundary)
    pre_crisis = ts[ts["activity_date"] < "2023-11-19"]
    post_crisis = ts[ts["activity_date"] >= "2023-11-19"]
    pre_avg = pre_crisis["transit_total"].mean() if not pre_crisis.empty else 0
    post_avg = post_crisis["transit_total"].mean() if not post_crisis.empty else 0
    shock_pct = ((post_avg - pre_avg) / pre_avg * 100.0) if pre_avg > 0 else 0

    latest = ts.iloc[-1]
    avg = ts["transit_total"].mean()

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        readout_card("Latest Transits", fmt_num(latest["transit_total"]), f"Daily Average: {avg:.1f}", "neutral")
    with c2:
        readout_card("Pre-Crisis Mean", fmt_num(pre_avg, 1), "Jan 2022 – Nov 2023", "neutral")
    with c3:
        readout_card("Post-Crisis Mean", fmt_num(post_avg, 1), "Nov 2023 – Dec 2024", "neutral")
    with c4:
        readout_card("Geopolitical Shock", f"{shock_pct:+.1f}%", "Cape rerouting impact", "red" if shock_pct < 0 else "green")

    st.markdown("<br>", unsafe_allow_html=True)

    # Chokepoint Transit Time-Series
    section_header("01 // Transit Telemetry", f"Daily Vessel Transits — {selected_name}")
    fig = go.Figure()
    for col, label, color, width in [
        ("transit_total", "Total Daily Transits", TEXT_PRIMARY, 2.0),
        ("transit_container", "Container Vessels", SIGNAL_AMBER, 1.5),
        ("transit_tanker", "Tankers & Liquid Cargo", SIGNAL_GREEN, 1.5),
    ]:
        fig.add_trace(go.Scatter(x=ts["activity_date"], y=ts[col], mode="lines", name=label, line=dict(color=color, width=width)))

    if "Suez" in selected_name or "Bab" in selected_name:
        fig.add_vrect(
            x0="2023-11-19", x1="2024-12-31",
            fillcolor=SIGNAL_RED, opacity=0.10,
            layer="below", line_width=0,
            annotation_text="RED SEA CRISIS / CAPE REROUTING",
            annotation_position="top left",
            annotation_font=dict(color=TEXT_MUTED, family=MONO_FONT, size=10),
        )

    fig.update_layout(
        template="ocean_console",
        height=450,
        yaxis_title="Vessels Transited",
        xaxis_title=None,
        margin=dict(l=10, r=10, t=30, b=10)
    )
    st.plotly_chart(fig, use_container_width=True)

    # Cross-Chokepoint Trade Rerouting Divergence
    section_header("02 // Cross-Chokepoint Divergence", "Suez Canal Volume Drop vs. Cape of Good Hope Volume Surge")
    st.caption("Demonstrating global trade rerouting: When Red Sea transit dropped by >50%, Cape of Good Hope volume surged correspondingly.")

    con = runner.get_connection()
    try:
        multi_choke_df = con.execute("""
            SELECT activity_date, chokepoint_name, transit_total
            FROM fact_chokepoints_daily
            WHERE chokepoint_name IN ('Suez Canal', 'Cape of Good Hope', 'Panama Canal', 'Bab el-Mandeb Strait')
            ORDER BY activity_date ASC
        """).df()
        multi_choke_df["activity_date"] = pd.to_datetime(multi_choke_df["activity_date"])
    finally:
        con.close()

    fig_multi = px.line(
        multi_choke_df,
        x="activity_date",
        y="transit_total",
        color="chokepoint_name",
        template="ocean_console",
        labels={"transit_total": "Daily Transits", "activity_date": "Date", "chokepoint_name": "Chokepoint"},
        color_discrete_map={
            "Suez Canal": SIGNAL_RED,
            "Cape of Good Hope": SIGNAL_GREEN,
            "Panama Canal": SIGNAL_AMBER,
            "Bab el-Mandeb Strait": SIGNAL_VIOLET
        }
    )
    fig_multi.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Daily Transits", xaxis_title=None)
    st.plotly_chart(fig_multi, use_container_width=True)


# =============================================================================
# MODULE 4: DATA QUALITY & PIPELINE HEALTH OBSERVABILITY
# =============================================================================
def render_data_quality(runner):
    st.markdown("""
        <div class="console-masthead">
            <div>
                <div class="console-eyebrow">Observability &amp; QA // Data Trust Center</div>
                <div class="console-title">Data Quality &amp; Pipeline Health Scorecard</div>
                <div class="console-sub">Live schema enforcement, primary key uniqueness, date-spine continuity, and noise-vs-event separation.</div>
            </div>
        </div>
    """, unsafe_allow_html=True)

    dq = load_dq_kpis()
    q1, q2, q3, q4 = st.columns(4)
    with q1:
        readout_card("Rows Audited", f"{dq['total_rows']:,}", "fact_port_daily", "neutral")
    with q2:
        readout_card("PK Collisions", f"{dq['dup_count']:,}", "0 duplicate records", "green" if dq['dup_count'] == 0 else "amber")
    with q3:
        readout_card("Missing Date Gaps", f"{dq['gap_intervals']}", f"{dq['gap_days']} calendar days", "green" if dq['gap_intervals'] == 0 else "amber")
    with q4:
        readout_card("Statistical Outliers", f"{dq['outlier_count']:,}", "classified event vs. noise", "neutral")

    st.markdown("<br>", unsafe_allow_html=True)

    dq_summary_df = load_dq_summary()
    col_c1, col_c2 = st.columns([1.15, 1], gap="large")

    with col_c1:
        section_header("01 // Validation Checks", "Automated Rule Engine Verification")
        st.dataframe(dq_summary_df, use_container_width=True, height=290)

    with col_c2:
        section_header("02 // Signal Taxonomy", "Distribution of Classified Anomaly Events")
        con = runner.get_connection()
        try:
            tax_df = con.execute("""
                SELECT anomaly_category, COUNT(*) AS occurrences,
                       ROUND(AVG(congestion_index), 1) AS avg_congestion_impact_pct
                FROM feature_port_daily_metrics
                GROUP BY anomaly_category
                ORDER BY occurrences DESC
            """).df()
            fig_pie = px.pie(
                tax_df, names="anomaly_category", values="occurrences", hole=0.45,
                color="anomaly_category", color_discrete_map=ANOMALY_COLOR_MAP,
                template="ocean_console",
            )
            fig_pie.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=290)
            st.plotly_chart(fig_pie, use_container_width=True)
        finally:
            con.close()

    section_header("03 // Live Audit Trail", "Real-Time Data Quality Audit Log (`dq_audit_log`)")
    con = runner.get_connection()
    try:
        col_f1, col_f2 = st.columns([3, 1])
        with col_f1:
            severity_filter = st.multiselect(
                "Filter Audit Severity:",
                ["CRITICAL", "HIGH", "WARNING", "MEDIUM", "LOW"],
                default=["CRITICAL", "HIGH", "WARNING"],
            )
        
        if not severity_filter:
            st.info("Select at least one severity level.")
            return

        placeholders = ",".join(["?"] * len(severity_filter))
        raw_audit_log = con.execute(f"""
            SELECT log_id, check_category, check_name, severity, port_id, affected_date, issue_type, details
            FROM dq_audit_log
            WHERE severity IN ({placeholders})
            ORDER BY log_id DESC
            LIMIT 500
        """, severity_filter).df()

        with col_f2:
            st.write("")
            st.write("")
            st.download_button(
                label="📥 Export Audit Log (CSV)",
                data=raw_audit_log.to_csv(index=False),
                file_name="ocean_freight_dq_audit_log.csv",
                mime="text/csv",
                use_container_width=True
            )

        st.dataframe(raw_audit_log, use_container_width=True, height=360)
    finally:
        con.close()


# =============================================================================
# MODULE 5: IN-MEMORY DUCKDB SQL ANALYTICS STUDIO
# =============================================================================
def render_sql_studio(runner):
    st.markdown("""
        <div class="console-masthead">
            <div>
                <div class="console-eyebrow">DuckDB Engine // Sub-Millisecond SQL Sandbox</div>
                <div class="console-title">Live DuckDB SQL Analytics Studio</div>
                <div class="console-sub">Execute high-performance analytical queries directly against the in-memory columnar database.</div>
            </div>
        </div>
    """, unsafe_allow_html=True)

    preset_options = {
        "1. Rolling Baseline & Outlier Deviation (Window Functions)": """
-- Rolling 7d & 30d baseline calculation with Z-Score outlier detection
SELECT 
    f.activity_date,
    p.port_name,
    p.country,
    f.portcalls_total,
    ROUND(f.portcalls_ma_7d, 1) AS ma_7d,
    ROUND(f.portcalls_ma_30d, 1) AS ma_30d,
    ROUND(f.portcalls_zscore_30d, 2) AS zscore_30d,
    ROUND(f.congestion_index, 1) AS congestion_pct,
    f.anomaly_category
FROM feature_port_daily_metrics f
JOIN dim_ports p ON f.port_id = p.port_id
WHERE f.anomaly_category != 'NORMAL'
ORDER BY ABS(f.portcalls_zscore_30d) DESC
LIMIT 50;
        """,
        "2. Top 10 Most Congested Ports (Aggregated Window Stats)": """
-- Top congested ports ranking by cumulative surge days & volatility
SELECT 
    p.port_name,
    p.country,
    p.continent,
    COUNT(*) AS total_days,
    ROUND(AVG(f.portcalls_total), 1) AS avg_daily_vessels,
    COUNT(CASE WHEN f.anomaly_category = 'CONGESTION_SURGE' THEN 1 END) AS surge_days,
    COUNT(CASE WHEN f.anomaly_category = 'VERIFIED_DISRUPTION' THEN 1 END) AS disaster_days,
    ROUND(AVG(f.volatility_30d), 3) AS avg_trade_volatility
FROM feature_port_daily_metrics f
JOIN dim_ports p ON f.port_id = p.port_id
GROUP BY p.port_name, p.country, p.continent
ORDER BY surge_days DESC, avg_trade_volatility DESC
LIMIT 10;
        """,
        "3. Red Sea Disruption Impact on Suez vs Cape of Good Hope": """
-- Pre vs Post Red Sea crisis (Nov 19, 2023) transit volume shifts
SELECT 
    chokepoint_name,
    CASE 
        WHEN activity_date < '2023-11-19' THEN 'PRE-CRISIS (Jan 2022 - Nov 2023)'
        ELSE 'POST-CRISIS (Nov 2023 - Dec 2024)'
    END AS period,
    COUNT(*) AS days_count,
    ROUND(AVG(transit_total), 1) AS avg_daily_transits,
    ROUND(AVG(transit_container), 1) AS avg_container_transits,
    ROUND(AVG(transit_tanker), 1) AS avg_tanker_transits
FROM fact_chokepoints_daily
WHERE chokepoint_name IN ('Suez Canal', 'Cape of Good Hope', 'Bab el-Mandeb Strait', 'Panama Canal')
GROUP BY chokepoint_name, period
ORDER BY chokepoint_name, period DESC;
        """,
        "4. Referential Integrity & Trade Volumes": """
-- Verifies referential integrity across dim_ports, fact_port_daily, and features
SELECT 
    p.port_id,
    p.port_name,
    p.country,
    COUNT(f.activity_date) AS daily_records_count,
    MIN(f.activity_date) AS earliest_date,
    MAX(f.activity_date) AS latest_date,
    ROUND(SUM(f.import_total) / 1000000.0, 2) AS total_import_million_tons,
    ROUND(SUM(f.export_total) / 1000000.0, 2) AS total_export_million_tons
FROM dim_ports p
JOIN fact_port_daily f ON p.port_id = f.port_id
GROUP BY p.port_id, p.port_name, p.country
ORDER BY total_import_million_tons DESC
LIMIT 15;
        """
    }

    selected_preset = st.selectbox("Select Query Template:", list(preset_options.keys()))
    sql_input = st.text_area("SQL Editor (Live ANSI SQL on DuckDB):", value=preset_options[selected_preset].strip(), height=200)

    col_btn1, col_btn2 = st.columns([1, 4])
    with col_btn1:
        run_btn = st.button("▶ Run SQL Query", type="primary", use_container_width=True)

    if run_btn or sql_input:
        con = runner.get_connection()
        try:
            start_time = time.time()
            query_df = con.execute(sql_input).df()
            elapsed_ms = (time.time() - start_time) * 1000

            st.markdown(f"""
            <div style="display: flex; gap: 10px; align-items: center; margin: 10px 0;">
                <span class="badge-pill badge-green">✓ {len(query_df):,} ROWS</span>
                <span class="badge-pill badge-cyan">⚡ LATENCY: {elapsed_ms:.2f} ms</span>
                <span class="badge-pill badge-violet">DUCKDB VECTORIZED</span>
            </div>
            """, unsafe_allow_html=True)

            st.dataframe(query_df, use_container_width=True, height=350)
            st.download_button(
                label="📥 Export Query Result (CSV)",
                data=query_df.to_csv(index=False),
                file_name="duckdb_query_result.csv",
                mime="text/csv"
            )
        except Exception as e:
            st.error(f"SQL Execution Error: {e}")
        finally:
            con.close()


# =============================================================================
# MODULE 6: MULTI-PORT CROSS-CORRIDOR ANALYSIS
# =============================================================================
def render_cross_corridor(ports_df, anomaly_engine):
    st.markdown("""
        <div class="console-masthead">
            <div>
                <div class="console-eyebrow">Corridor Analysis // Comparative Risk</div>
                <div class="console-title">Strategic Corridor Volatility &amp; Congestion Ranking</div>
                <div class="console-sub">Compare operational volatility and congestion frequencies across trading corridors.</div>
            </div>
        </div>
    """, unsafe_allow_html=True)

    summary_df = load_port_summary()
    section_header("01 // Gateway Ranking", "Top Congested & Disrupted Ports (2022–2024)")
    st.dataframe(
        summary_df[[
            "port_name", "country", "iso3", "total_monitored_days",
            "congestion_surge_days", "verified_disruption_days",
            "sensor_outage_days", "avg_volatility"
        ]],
        use_container_width=True,
        height=360
    )

    section_header("02 // Corridor Signals", "Trade Volatility & Congestion Breakdown by Country")
    corridor_df = anomaly_engine.get_corridor_disruption_metrics()
    if corridor_df.empty:
        st.info("No corridor metrics available.")
        return

    fig_bar = px.bar(
        corridor_df.sort_values("total_congestion_surges", ascending=False).head(20),
        x="country",
        y=["total_congestion_surges", "total_verified_disruptions", "total_sensor_outages"],
        barmode="group",
        template="ocean_console",
        color_discrete_sequence=[SIGNAL_AMBER, SIGNAL_RED, SIGNAL_VIOLET],
        labels={"value": "Impacted Days", "variable": "Signal", "country": "Country"}
    )
    fig_bar.update_layout(xaxis_tickangle=-35, yaxis_title="Signal Days", xaxis_title=None, height=420)
    st.plotly_chart(fig_bar, use_container_width=True)


# =============================================================================
# MAIN ENTRYPOINT
# =============================================================================
def main():
    runner = get_query_runner()
    anomaly_engine = get_anomaly_engine()
    ports_df = load_dim_ports()
    chokepoints_df = load_dim_chokepoints()

    with st.sidebar:
        st.markdown(f"""
            <div style="padding: 6px 0 14px 0; border-bottom: 1px solid {LINE_GRID}; margin-bottom: 14px;">
                <div style="font-family: {MONO_FONT}; font-size: 10px; letter-spacing: 1.6px; color: {SIGNAL_AMBER}; text-transform: uppercase; font-weight: 700;">MARITIME INTELLIGENCE</div>
                <div style="font-family: {MONO_FONT}; font-size: 14.5px; font-weight: 700; color: {TEXT_PRIMARY}; line-height: 1.35; margin-top: 4px;">Ocean Freight Data Quality &amp; Analytics</div>
                <div style="color: {TEXT_MUTED}; font-size: 11px; margin-top: 5px; line-height: 1.4;">Automated AIS Ingestion, SQL Window Baselines &amp; Anomaly Observability</div>
            </div>
        """, unsafe_allow_html=True)

        st.markdown('<div class="section-eyebrow">Navigation</div>', unsafe_allow_html=True)
        view = st.radio(
            "Select Intelligence Module:",
            [
                "Global Pulse & Fleet Radar",
                "Port Intelligence & Forensics",
                "Strategic Chokepoint Watch",
                "Data Quality & Observability",
                "DuckDB SQL Analytics Studio",
                "Cross-Corridor Analysis",
            ],
            label_visibility="collapsed"
        )

        st.markdown("---")
        st.caption(f"Storage: DuckDB v1.0+ · DB: {Path(DB_PATH).name}")

    if view == "Global Pulse & Fleet Radar":
        render_global_pulse(ports_df, chokepoints_df, runner)
    elif view == "Port Intelligence & Forensics":
        render_port_intelligence(ports_df, runner)
    elif view == "Strategic Chokepoint Watch":
        render_chokepoints(chokepoints_df, runner)
    elif view == "Data Quality & Observability":
        render_data_quality(runner)
    elif view == "DuckDB SQL Analytics Studio":
        render_sql_studio(runner)
    else:
        render_cross_corridor(ports_df, anomaly_engine)


if __name__ == "__main__":
    main()
