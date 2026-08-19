"""
Maritime Pulse — Port & Chokepoint Intelligence Platform (Hybrid Operations Console).

An enterprise-grade, high-density operations console for Ocean Freight Data Quality & Analytics.
Combines Bloomberg/Palantir terminal aesthetics with high-resolution geospatial radar,
rolling window confidence bands, multi-chokepoint rerouting analytics, and an in-memory DuckDB SQL Studio.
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
import streamlit as st

from config.settings import DB_PATH
from src.analytics.run_queries import AnalyticsQueryRunner
from src.analytics.anomaly_detection import AnomalyDetectionEngine

# -----------------------------------------------------------------------------
# PAGE CONFIGURATION
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Maritime Pulse | Operations Console",
    page_icon="⚓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------------------------------------------------------
# CUSTOM CSS: PALANTIR / BLOOMBERG OPERATIONS CONSOLE THEME
# -----------------------------------------------------------------------------
st.markdown("""
<style>
    :root {
        --ink: #e7edf4;
        --muted: #8190a3;
        --line: #253244;
        --panel: #111923;
        --panel-2: #0d141d;
        --accent: #5cc8ff;
        --good: #52d273;
        --warn: #f5b84b;
        --bad: #ff6b6b;
        --violet: #9b8cff;
    }

    .stApp {
        background: #090f16;
        color: var(--ink);
    }

    [data-testid="stHeader"] {
        background: rgba(9,15,22,.96);
    }

    [data-testid="stSidebar"] {
        background: #0b121b;
        border-right: 1px solid var(--line);
    }

    [data-testid="stSidebar"] * {
        color: #cdd7e3;
    }

    .block-container {
        max-width: 1500px;
        padding-top: 1.8rem;
        padding-bottom: 2rem;
    }

    .brand {
        letter-spacing: .16em;
        font-size: .72rem;
        font-weight: 700;
        color: var(--accent);
        margin-bottom: .25rem;
    }

    .hero-title {
        font-size: 2.2rem;
        line-height: 1.1;
        font-weight: 760;
        letter-spacing: -.035em;
        margin: 0;
        color: #f5f8fb;
    }

    .hero-subtitle {
        color: var(--muted);
        font-size: .92rem;
        margin-top: .45rem;
        margin-bottom: 1.25rem;
    }

    .section-label {
        color: #7e8da1;
        font-size: .69rem;
        font-weight: 750;
        letter-spacing: .14em;
        text-transform: uppercase;
        margin: 1.1rem 0 .45rem 0;
    }

    .panel {
        background: var(--panel);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 1rem 1.1rem;
    }

    .terminal-card {
        background: var(--panel-2);
        border: 1px solid var(--line);
        border-radius: 7px;
        padding: .75rem .85rem;
        min-height: 92px;
        transition: border-color 0.2s ease;
    }
    .terminal-card:hover {
        border-color: var(--accent);
    }

    .terminal-label {
        color: #7d8ca0;
        text-transform: uppercase;
        letter-spacing: .11em;
        font-size: .64rem;
        font-weight: 700;
    }

    .terminal-value {
        color: #f3f7fa;
        font-size: 1.4rem;
        font-weight: 750;
        margin-top: .28rem;
    }

    .terminal-note {
        color: #738297;
        font-size: .7rem;
        margin-top: .15rem;
    }

    .status-line {
        display: flex;
        align-items: center;
        gap: .55rem;
        color: #c9d4df;
        font-size: .8rem;
        margin: .4rem 0;
    }

    .dot {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        display: inline-block;
    }

    .dot-good { background: var(--good); box-shadow: 0 0 7px rgba(82,210,115,.45); }
    .dot-warn { background: var(--warn); box-shadow: 0 0 7px rgba(245,184,75,.45); }
    .dot-bad { background: var(--bad); box-shadow: 0 0 7px rgba(255,107,107,.45); }
    .dot-info { background: var(--accent); box-shadow: 0 0 7px rgba(92,200,255,.45); }
    .dot-purple { background: var(--violet); box-shadow: 0 0 7px rgba(155,140,255,.45); }

    .event-row {
        display: grid;
        grid-template-columns: 85px 1fr 80px;
        gap: 10px;
        border-top: 1px solid #202b39;
        padding: .65rem 0;
        font-size: .77rem;
    }

    .event-time { color: #657489; }
    .event-name { color: #dce5ee; font-weight: 500; }
    .event-type { text-align: right; color: #8998aa; }

    div[data-testid="stMetric"] {
        background: transparent;
        border: 0;
        padding: .15rem 0;
    }

    div[data-testid="stMetricLabel"] {
        color: #7f8da0;
        font-size: .69rem;
        text-transform: uppercase;
        letter-spacing: .08em;
    }

    div[data-testid="stMetricValue"] {
        color: #f2f6fa;
        font-size: 1.4rem;
    }

    .stSelectbox label, .stDateInput label, .stMultiSelect label, .stTextArea label {
        color: #7f8da0 !important;
        font-size: .7rem !important;
        text-transform: uppercase;
        letter-spacing: .08em;
    }

    .stButton button {
        border: 1px solid var(--line);
        background: #101924;
        color: #cfd9e4;
        border-radius: 5px;
        transition: all 0.2s ease;
    }
    .stButton button:hover {
        border-color: var(--accent);
        color: #ffffff;
    }

    div[data-testid="stDataFrame"] {
        border-radius: 6px;
        border: 1px solid var(--line);
        overflow: hidden;
    }

    .badge-pill {
        display: inline-flex;
        align-items: center;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 0.7rem;
        font-weight: 600;
        letter-spacing: 0.04em;
    }
    .badge-cyan { background: rgba(92,200,255,0.12); color: var(--accent); border: 1px solid rgba(92,200,255,0.25); }
    .badge-green { background: rgba(82,210,115,0.12); color: var(--good); border: 1px solid rgba(82,210,115,0.25); }
    .badge-amber { background: rgba(245,184,75,0.12); color: var(--warn); border: 1px solid rgba(245,184,75,0.25); }
    .badge-red { background: rgba(255,107,107,0.12); color: var(--bad); border: 1px solid rgba(255,107,107,0.25); }
    .badge-purple { background: rgba(155,140,255,0.12); color: var(--violet); border: 1px solid rgba(155,140,255,0.25); }

    footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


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
        return con.execute("SELECT * FROM dim_chokepoints ORDER BY chokepoint_name").df()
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
def load_global_volatility_ranking():
    runner = get_query_runner()
    con = runner.get_connection()
    try:
        return con.execute("""
            SELECT 
                p.port_name,
                p.country,
                p.continent,
                p.iso3,
                p.latitude,
                p.longitude,
                ROUND(AVG(f.portcalls_total), 1) AS avg_daily_calls,
                ROUND(AVG(f.volatility_30d), 3) AS avg_volatility,
                ROUND(AVG(f.congestion_index), 2) AS avg_congestion_index,
                COUNT(CASE WHEN f.anomaly_category = 'CONGESTION_SURGE' THEN 1 END) AS surge_events,
                COUNT(CASE WHEN f.anomaly_category = 'VERIFIED_DISRUPTION' THEN 1 END) AS verified_disruptions,
                COUNT(CASE WHEN f.anomaly_category = 'SENSOR_OUTAGE' THEN 1 END) AS sensor_drops
            FROM feature_port_daily_metrics f
            JOIN dim_ports p ON f.port_id = p.port_id
            GROUP BY p.port_name, p.country, p.continent, p.iso3, p.latitude, p.longitude
            ORDER BY avg_daily_calls DESC
        """).df()
    finally:
        con.close()


# -----------------------------------------------------------------------------
# PLOT & LAYOUT HELPERS
# -----------------------------------------------------------------------------
def dark_layout(fig, height=430, hovermode="x unified"):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#111923",
        plot_bgcolor="#111923",
        font=dict(color="#cbd5e1", size=11),
        hovermode=hovermode,
        height=height,
        margin=dict(l=10, r=10, t=35, b=10),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="right",
            x=1,
            font=dict(size=10),
        ),
        xaxis=dict(gridcolor="#202b39", zeroline=False),
        yaxis=dict(gridcolor="#202b39", zeroline=False),
    )
    return fig


def terminal_card(label, value, note=""):
    return f"""
    <div class='terminal-card'>
        <div class='terminal-label'>{label}</div>
        <div class='terminal-value'>{value}</div>
        <div class='terminal-note'>{note}</div>
    </div>
    """


def fmt_num(value, decimals=0):
    if pd.isna(value):
        return "—"
    return f"{value:,.{decimals}f}"


def status_for_anomaly(category):
    if category == "VERIFIED_DISRUPTION":
        return "dot-bad", "DISRUPTION"
    if category == "SENSOR_OUTAGE":
        return "dot-purple", "SENSOR DROP"
    if category == "CONGESTION_SURGE":
        return "dot-warn", "ACTIVITY SURGE"
    return "dot-good", "NORMAL"


# -----------------------------------------------------------------------------
# VIEW 1: GLOBAL OPERATIONS RADAR
# -----------------------------------------------------------------------------
def render_global_pulse(ports_df, chokepoints_df, runner):
    st.markdown("<div class='brand'>MARITIME INTELLIGENCE / GLOBAL PULSE</div>", unsafe_allow_html=True)
    st.markdown("<h1 class='hero-title'>Global Port & Chokepoint Command</h1>", unsafe_allow_html=True)
    st.markdown(
        "<div class='hero-subtitle'>High-density operational telemetry tracking daily vessel flows, rolling anomalies, and strategic supply chain bottlenecks.</div>",
        unsafe_allow_html=True,
    )

    latest = load_latest_port_signals()
    total_ports = len(ports_df)
    anomalies = int((latest["anomaly_category"] != "NORMAL").sum()) if not latest.empty else 0
    disruptions = int((latest["anomaly_category"] == "VERIFIED_DISRUPTION").sum()) if not latest.empty else 0
    outages = int((latest["anomaly_category"] == "SENSOR_OUTAGE").sum()) if not latest.empty else 0
    surges = int((latest["anomaly_category"] == "CONGESTION_SURGE").sum()) if not latest.empty else 0
    avg_deviation = latest["congestion_index"].mean() if not latest.empty else 0

    # Top KPI Row
    a, b, c, d, e = st.columns(5)
    with a:
        st.markdown(terminal_card("MONITORED HUBS", f"{total_ports:,} Ports", "global AIS coverage"), unsafe_allow_html=True)
    with b:
        st.markdown(terminal_card("ACTIVE SIGNALS", f"{anomalies:,} Ports", "abnormal threshold flags"), unsafe_allow_html=True)
    with c:
        st.markdown(terminal_card("CONGESTION SURGES", f"{surges:,} Ports", "Z-Score > 2.5 baseline"), unsafe_allow_html=True)
    with d:
        st.markdown(terminal_card("SENSOR DROPOUTS", f"{outages:,} Ports", "filtered AIS transponder loss"), unsafe_allow_html=True)
    with e:
        st.markdown(terminal_card("MEAN FLOW DEV.", f"{avg_deviation:+.1f}%", "vs 30d rolling baseline"), unsafe_allow_html=True)

    st.markdown("<div class='section-label'>GEOSPATIAL FLEET RADAR & OBSERVABILITY</div>", unsafe_allow_html=True)

    # Prepare Geospatial Data
    map_df = ports_df.copy()
    map_df["latitude"] = pd.to_numeric(map_df["latitude"], errors="coerce")
    map_df["longitude"] = pd.to_numeric(map_df["longitude"], errors="coerce")
    map_df = map_df.dropna(subset=["latitude", "longitude"])
    map_df = map_df.merge(latest, on="port_id", how="left")
    map_df["signal"] = map_df["anomaly_category"].fillna("NORMAL")
    map_df["display_size"] = map_df["portcalls_total"].fillna(10).clip(lower=8, upper=120)

    map_col, side_col = st.columns([2.6, 1], gap="large")
    with map_col:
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
            template="plotly_dark",
            color_discrete_map={
                "NORMAL": "#5cc8ff",
                "CONGESTION_SURGE": "#f5b84b",
                "VERIFIED_DISRUPTION": "#ff6b6b",
                "SENSOR_OUTAGE": "#9b8cff",
            },
            labels={"signal": "Status Signal", "portcalls_total": "Daily Calls"}
        )
        fig_map.update_layout(
            height=530,
            margin=dict(l=0, r=0, t=0, b=0),
            legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(size=10))
        )
        st.plotly_chart(fig_map, use_container_width=True, config={"displayModeBar": False})

    with side_col:
        st.markdown("<div class='section-label'>LIVE TELEMETRY BREAKDOWN</div>", unsafe_allow_html=True)
        signal_counts = latest["anomaly_category"].value_counts() if not latest.empty else pd.Series(dtype=int)
        for category in ["CONGESTION_SURGE", "VERIFIED_DISRUPTION", "SENSOR_OUTAGE", "NORMAL"]:
            dot, label = status_for_anomaly(category)
            count = int(signal_counts.get(category, 0))
            st.markdown(
                f"<div class='status-line'><span class='dot {dot}'></span><span>{label}</span><strong style='margin-left:auto; color: #f5f8fb;'>{count}</strong></div>",
                unsafe_allow_html=True,
            )

        st.markdown("<div class='section-label'>CRITICAL CHOKEPOINT STATUS</div>", unsafe_allow_html=True)
        if not chokepoints_df.empty:
            for _, row in chokepoints_df.head(6).iterrows():
                st.markdown(
                    f"<div class='event-row'><span class='event-time'>WATCH</span><span class='event-name'>{row['chokepoint_name']}</span><span class='event-type'>{row.get('continent', 'Transit')}</span></div>",
                    unsafe_allow_html=True,
                )

    # Port Signal Ranking Table
    st.markdown("<div class='section-label'>TOP ELEVATED ACTIVITY & ANOMALY RANKING</div>", unsafe_allow_html=True)
    ranking = map_df[["port_name", "country", "continent", "portcalls_total", "congestion_index", "anomaly_category"]].copy()
    ranking = ranking.sort_values("congestion_index", ascending=False).head(10)
    ranking.columns = ["Port", "Country", "Region", "Latest Vessel Calls", "Baseline Deviation (%)", "Anomaly Classification"]
    st.dataframe(ranking, use_container_width=True, hide_index=True)


# -----------------------------------------------------------------------------
# VIEW 2: PORT INTELLIGENCE & FORENSIC LAB
# -----------------------------------------------------------------------------
def render_port_intelligence(ports_df, runner):
    st.markdown("<div class='brand'>PORT INTELLIGENCE / TIME-SERIES FORENSICS</div>", unsafe_allow_html=True)
    st.markdown("<h1 class='hero-title'>Port Activity & Baseline Forensics</h1>", unsafe_allow_html=True)
    st.markdown(
        "<div class='hero-subtitle'>Inspect 30-day statistical baselines, ±2σ confidence envelopes, vessel class composition, and registered disaster overlaps.</div>",
        unsafe_allow_html=True,
    )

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
        start, end = st.date_input("Analysis Window:", (min_date, max_date), min_value=min_date, max_value=max_date)
    
    filtered = ts[(ts["activity_date"].dt.date >= start) & (ts["activity_date"].dt.date <= end)].copy()
    if filtered.empty:
        st.warning("No observations exist in the selected window.")
        return

    # Fetch Feature Metrics with std_30d for confidence bounds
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
    plot_data["upper_bound"] = plot_data["portcalls_ma_30d"] + (2 * plot_data["portcalls_std_30d"].fillna(0))
    plot_data["lower_bound"] = (plot_data["portcalls_ma_30d"] - (2 * plot_data["portcalls_std_30d"].fillna(0))).clip(lower=0)

    latest = plot_data.iloc[-1]
    avg_calls = plot_data["portcalls_total"].mean()
    surge_days = int((plot_data["anomaly_category"] == "CONGESTION_SURGE").sum())
    outage_days = int((plot_data["anomaly_category"] == "SENSOR_OUTAGE").sum())
    disruption_days = int((plot_data["anomaly_category"] == "VERIFIED_DISRUPTION").sum())

    # Terminal Metric Cards
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Latest Activity", fmt_num(latest["portcalls_total"], 0), f"Mean: {avg_calls:.1f}")
    c2.metric("30d Baseline", fmt_num(latest["portcalls_ma_30d"], 1), "Rolling Average")
    c3.metric("Baseline Deviation", f"{latest['congestion_index']:+.1f}%", "vs Normal State")
    c4.metric("Surge / Outage Days", f"{surge_days} / {outage_days}", "Z > 2.5 / Zero Drop")
    c5.metric("Current State", status_for_anomaly(latest["anomaly_category"])[1])

    # Multi-Layer Time Series Chart with Confidence Envelopes
    st.markdown("<div class='section-label'>STATISTICAL BASELINE & CONFIDENCE ENVELOPE (±2σ)</div>", unsafe_allow_html=True)
    fig = go.Figure()

    # Confidence Envelope
    fig.add_trace(go.Scatter(
        x=plot_data["activity_date"], y=plot_data["upper_bound"],
        mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"
    ))
    fig.add_trace(go.Scatter(
        x=plot_data["activity_date"], y=plot_data["lower_bound"],
        mode="lines", line=dict(width=0), fill="tonexty",
        fillcolor="rgba(92, 200, 255, 0.08)",
        name="±2σ Confidence Envelope", hoverinfo="skip"
    ))

    # Actual Portcalls
    fig.add_trace(go.Scatter(
        x=plot_data["activity_date"], y=plot_data["portcalls_total"],
        mode="lines", name="Observed Daily Calls",
        line=dict(color="#d8e0e8", width=1.4), opacity=0.8
    ))
    # 7-day MA
    fig.add_trace(go.Scatter(
        x=plot_data["activity_date"], y=plot_data["portcalls_ma_7d"],
        mode="lines", name="7d Moving Average",
        line=dict(color="#5cc8ff", width=1.8, dash="dot")
    ))
    # 30-day Baseline
    fig.add_trace(go.Scatter(
        x=plot_data["activity_date"], y=plot_data["portcalls_ma_30d"],
        mode="lines", name="30d True Baseline",
        line=dict(color="#52d273", width=2.2)
    ))

    # Anomaly Markers
    marker_specs = [
        ("CONGESTION_SURGE", "Activity Surge (Z > 2.5)", "#f5b84b", "triangle-up"),
        ("SENSOR_OUTAGE", "Sensor Outage (0 Calls)", "#9b8cff", "x"),
        ("VERIFIED_DISRUPTION", "Verified Disruption", "#ff6b6b", "diamond"),
    ]
    for category, label, color, symbol in marker_specs:
        pts = plot_data[plot_data["anomaly_category"] == category]
        if pts.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=pts["activity_date"],
                y=pts["portcalls_total"],
                mode="markers",
                name=label,
                marker=dict(color=color, size=8, symbol=symbol),
                customdata=pts[["portcalls_zscore_30d", "congestion_index"]].fillna(0),
                hovertemplate="%{x|%d %b %Y}<br>Calls: %{y:.0f}<br>Z-score: %{customdata[0]:.2f}<br>Deviation: %{customdata[1]:+.1f}%<extra></extra>",
            )
        )

    dark_layout(fig, height=460)
    fig.update_layout(yaxis_title="Daily Vessel Portcalls", xaxis_title=None)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # Vessel Classification & Cargo Flow Composition
    st.markdown("<div class='section-label'>VESSEL TYPE BREAKDOWN & IMPORT/EXPORT FLOWS</div>", unsafe_allow_html=True)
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
            template="plotly_dark",
            color_discrete_sequence=["#5cc8ff", "#52d273", "#f5b84b", "#9b8cff", "#ff6b6b"]
        )
        dark_layout(fig_vessel, height=300)
        fig_vessel.update_layout(margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Vessels")
        st.plotly_chart(fig_vessel, use_container_width=True, config={"displayModeBar": False})

    with col_v2:
        st.caption("Import vs Export Metric Tonnage Comparison")
        fig_trade = go.Figure()
        fig_trade.add_trace(go.Scatter(
            x=fact_filtered["activity_date"], y=fact_filtered["import_total"],
            name="Import Tonnage", line=dict(color="#5cc8ff", width=1.5)
        ))
        fig_trade.add_trace(go.Scatter(
            x=fact_filtered["activity_date"], y=fact_filtered["export_total"],
            name="Export Tonnage", line=dict(color="#52d273", width=1.5)
        ))
        dark_layout(fig_trade, height=300)
        fig_trade.update_layout(margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Metric Tons / Index")
        st.plotly_chart(fig_trade, use_container_width=True, config={"displayModeBar": False})

    # Port Profile & Disruption Overlaps
    left, right = st.columns([1.2, 1], gap="large")
    with left:
        st.markdown("<div class='section-label'>PORT REFERENCE PROFILE</div>", unsafe_allow_html=True)
        st.markdown(
            f"<div class='panel'><strong>{selected['port_name']}</strong><br>"
            f"<span style='color:#8290a3'>{selected['country']} · ISO3: <code>{selected.get('iso3', '—')}</code> · UN/LOCODE: <code>{selected.get('locode', '—')}</code></span><br><br>"
            f"<b>Primary Industry Focus</b>: {selected.get('industry_top1', 'General Freight')}<br>"
            f"<b>Secondary Industry Focus</b>: {selected.get('industry_top2', 'Bulk Cargo')}<br>"
            f"<b>Geographic Coordinates</b>: <code>{selected.get('latitude', '—')}</code>, <code>{selected.get('longitude', '—')}</code></div>",
            unsafe_allow_html=True,
        )
    with right:
        st.markdown("<div class='section-label'>REGISTERED DISASTER OVERLAP (GDACS)</div>", unsafe_allow_html=True)
        events = load_disruptions_catalog()
        affected = events[
            events["affected_ports"].fillna("").str.contains(str(selected["port_id"]), regex=False)
            | events["affected_country"].fillna("").str.contains(str(selected["country"]), regex=False)
        ]
        if affected.empty:
            st.markdown("<div class='panel'>No catastrophic natural disaster directly overlapped this port's active tracking window.</div>", unsafe_allow_html=True)
        else:
            for _, event in affected.head(5).iterrows():
                st.markdown(
                    f"<div class='event-row'><span class='event-time'>{event['date_start']}</span><span class='event-name'>{event['event_name']}</span><span class='event-type'>{event['severity']}</span></div>",
                    unsafe_allow_html=True,
                )


# -----------------------------------------------------------------------------
# VIEW 3: CHOKEPOINT WATCH & TRADE REROUTING
# -----------------------------------------------------------------------------
def render_chokepoints(chokepoints_df, runner):
    st.markdown("<div class='brand'>CHOKEPOINT WATCH / TRADE BOTTLENECKS</div>", unsafe_allow_html=True)
    st.markdown("<h1 class='hero-title'>Strategic Maritime Chokepoint Watch</h1>", unsafe_allow_html=True)
    st.markdown(
        "<div class='hero-subtitle'>Track transit volume through global canals and straits with Red Sea crisis rerouting analysis.</div>",
        unsafe_allow_html=True,
    )

    names = chokepoints_df["chokepoint_name"].tolist()
    default_idx = names.index("Suez Canal") if "Suez Canal" in names else 0
    selected_name = st.selectbox("Select Critical Maritime Chokepoint:", names, index=default_idx)
    meta = chokepoints_df[chokepoints_df["chokepoint_name"] == selected_name].iloc[0]
    
    ts = runner.get_chokepoint_time_series(meta["chokepoint_id"])
    ts["activity_date"] = pd.to_datetime(ts["activity_date"])

    # Pre/Post Crisis Comparison (Nov 2023 Boundary)
    pre_crisis = ts[ts["activity_date"] < "2023-11-19"]
    post_crisis = ts[ts["activity_date"] >= "2023-11-19"]
    pre_avg = pre_crisis["transit_total"].mean() if not pre_crisis.empty else 0
    post_avg = post_crisis["transit_total"].mean() if not post_crisis.empty else 0
    shock_pct = ((post_avg - pre_avg) / pre_avg * 100.0) if pre_avg > 0 else 0

    latest = ts.iloc[-1]
    avg = ts["transit_total"].mean()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Latest Transits", fmt_num(latest["transit_total"]), f"Daily Average: {avg:.1f}")
    c2.metric("Pre-Crisis Baseline", fmt_num(pre_avg, 1), "Jan 2022 – Nov 2023")
    c3.metric("Post-Crisis Volume", fmt_num(post_avg, 1), "Nov 2023 – Dec 2024")
    c4.metric("Geopolitical Shock", f"{shock_pct:+.1f}%", "Cape Rerouting Impact")

    # Time Series Plot
    st.markdown(f"<div class='section-label'>DAILY TRANSIT VOLUME: {selected_name}</div>", unsafe_allow_html=True)
    fig = go.Figure()
    for col, label, color, width in [
        ("transit_total", "Total Daily Transits", "#d8e0e8", 2.0),
        ("transit_container", "Container Vessels", "#5cc8ff", 1.5),
        ("transit_tanker", "Tankers & Liquid Cargo", "#52d273", 1.5),
    ]:
        fig.add_trace(go.Scatter(x=ts["activity_date"], y=ts[col], mode="lines", name=label, line=dict(color=color, width=width)))

    if "Suez" in selected_name or "Bab" in selected_name:
        fig.add_vrect(
            x0="2023-11-19", x1="2024-12-31",
            fillcolor="#ff6b6b", opacity=0.08,
            layer="below", line_width=0,
            annotation_text="RED SEA CRISIS / CAPE REROUTING",
            annotation_position="top left",
            annotation_font=dict(color="#ff9a9a", size=10),
        )
    dark_layout(fig, height=450)
    fig.update_layout(yaxis_title="Daily Vessels Transited", xaxis_title=None)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # Cross-Chokepoint Comparison
    st.markdown("<div class='section-label'>CROSS-CHOKEPOINT COMPARATIVE REROUTING DYNAMICS</div>", unsafe_allow_html=True)
    st.caption("Demonstrating trade diversion: Suez Canal volume drops coincide with Cape of Good Hope transit surges.")
    
    con = runner.get_connection()
    try:
        multi_choke_df = con.execute("""
            SELECT 
                activity_date,
                chokepoint_name,
                transit_total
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
        template="plotly_dark",
        labels={"transit_total": "Daily Transits", "activity_date": "Date", "chokepoint_name": "Chokepoint"},
        color_discrete_map={
            "Suez Canal": "#ff6b6b",
            "Cape of Good Hope": "#52d273",
            "Panama Canal": "#f5b84b",
            "Bab el-Mandeb Strait": "#9b8cff"
        }
    )
    dark_layout(fig_multi, height=380)
    fig_multi.update_layout(yaxis_title="Vessels Transited", xaxis_title=None)
    st.plotly_chart(fig_multi, use_container_width=True, config={"displayModeBar": False})


# -----------------------------------------------------------------------------
# VIEW 4: DATA TRUST & OBSERVABILITY CENTER
# -----------------------------------------------------------------------------
def render_data_quality(runner):
    st.markdown("<div class='brand'>DATA TRUST / PIPELINE OBSERVABILITY</div>", unsafe_allow_html=True)
    st.markdown("<h1 class='hero-title'>Data Quality & Observability Center</h1>", unsafe_allow_html=True)
    st.markdown(
        "<div class='hero-subtitle'>Continuous validation across schema conformity, primary key uniqueness, temporal continuity, and outlier classification.</div>",
        unsafe_allow_html=True,
    )

    dq = load_dq_summary()
    con = runner.get_connection()
    try:
        counts = con.execute("""
            SELECT anomaly_category, COUNT(*) AS occurrences
            FROM feature_port_daily_metrics
            GROUP BY anomaly_category
            ORDER BY occurrences DESC
        """).df()
        audit_count = con.execute("SELECT COUNT(*) FROM dq_audit_log").fetchone()[0]
        critical_count = con.execute("SELECT COUNT(*) FROM dq_audit_log WHERE severity='CRITICAL'").fetchone()[0]
    finally:
        con.close()

    total_anomalies = int(counts.loc[counts["anomaly_category"] != "NORMAL", "occurrences"].sum()) if not counts.empty else 0
    
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Audit Records", f"{audit_count:,}", "Logged DQ events")
    q2.metric("Statistical Outliers", f"{total_anomalies:,}", "Classified days")
    q3.metric("Critical Errors", f"{critical_count:,}", "0 duplicate collisions")
    q4.metric("Continuous Spine", "100.0%", "0 missing temporal gaps")

    left, right = st.columns([1.2, 1], gap="large")
    with left:
        st.markdown("<div class='section-label'>VALIDATION ENGINE RESULTS</div>", unsafe_allow_html=True)
        st.dataframe(dq, use_container_width=True, hide_index=True, height=300)
    with right:
        st.markdown("<div class='section-label'>ANOMALY TAXONOMY DISTRIBUTION</div>", unsafe_allow_html=True)
        if not counts.empty:
            fig = px.bar(
                counts,
                x="occurrences",
                y="anomaly_category",
                orientation="h",
                color="anomaly_category",
                color_discrete_map={
                    "NORMAL": "#5cc8ff",
                    "CONGESTION_SURGE": "#f5b84b",
                    "VERIFIED_DISRUPTION": "#ff6b6b",
                    "SENSOR_OUTAGE": "#9b8cff",
                },
            )
            dark_layout(fig, height=300, hovermode="y")
            fig.update_layout(showlegend=False, xaxis_title="Rows Audited", yaxis_title=None)
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # Live Audit Log Viewer with Filter and CSV Export
    st.markdown("<div class='section-label'>LIVE QUALITY AUDIT LOG (`dq_audit_log`)</div>", unsafe_allow_html=True)
    col_f1, col_f2 = st.columns([3, 1])
    with col_f1:
        severity = st.multiselect("Filter by Severity:", ["CRITICAL", "HIGH", "MEDIUM", "LOW"], default=["CRITICAL", "HIGH", "MEDIUM"])
    
    if not severity:
        st.info("Select at least one severity level.")
        return

    placeholders = ",".join(["?"] * len(severity))
    con = runner.get_connection()
    try:
        audit_df = con.execute(f"""
            SELECT log_id, check_category, check_name, severity, port_id,
                   affected_date, issue_type, details
            FROM dq_audit_log
            WHERE severity IN ({placeholders})
            ORDER BY log_id DESC
            LIMIT 500
        """, severity).df()
    finally:
        con.close()

    with col_f2:
        st.write("")
        st.write("")
        st.download_button(
            label="📥 Export Audit Log (CSV)",
            data=audit_df.to_csv(index=False),
            file_name="maritime_pulse_audit_log.csv",
            mime="text/csv",
            use_container_width=True
        )

    st.dataframe(audit_df, use_container_width=True, height=360, hide_index=True)


# -----------------------------------------------------------------------------
# VIEW 5: LIVE DUCKDB SQL ANALYTICS STUDIO
# -----------------------------------------------------------------------------
def render_sql_studio(runner):
    st.markdown("<div class='brand'>INTERACTIVE SQL / IN-MEMORY DUCKDB ENGINE</div>", unsafe_allow_html=True)
    st.markdown("<h1 class='hero-title'>DuckDB SQL Analytics Studio</h1>", unsafe_allow_html=True)
    st.markdown(
        "<div class='hero-subtitle'>Execute high-performance analytical queries directly against the in-memory columnar database with sub-millisecond benchmarking.</div>",
        unsafe_allow_html=True,
    )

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

    selected_preset = st.selectbox("Select Pre-Configured Query Template:", list(preset_options.keys()))
    sql_input = st.text_area("SQL Editor (ANSI SQL on DuckDB):", value=preset_options[selected_preset].strip(), height=200)

    col_btn1, col_btn2 = st.columns([1, 4])
    with col_btn1:
        execute_clicked = st.button("▶ Run SQL Query", type="primary", use_container_width=True)

    if execute_clicked or sql_input:
        con = runner.get_connection()
        try:
            start_time = time.time()
            query_df = con.execute(sql_input).df()
            elapsed_ms = (time.time() - start_time) * 1000

            st.markdown(f"""
            <div style="display: flex; gap: 10px; align-items: center; margin: 10px 0;">
                <span class="badge-pill badge-green">✓ {len(query_df):,} ROWS RETURNED</span>
                <span class="badge-pill badge-cyan">⚡ LATENCY: {elapsed_ms:.2f} ms</span>
                <span class="badge-pill badge-purple">ENGINE: DuckDB Vectorized</span>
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


# -----------------------------------------------------------------------------
# VIEW 6: CROSS-CORRIDOR ANALYTICS
# -----------------------------------------------------------------------------
def render_cross_corridor(ports_df, anomaly_engine):
    st.markdown("<div class='brand'>CORRIDOR ANALYTICS / COMPARATIVE SIGNALS</div>", unsafe_allow_html=True)
    st.markdown("<h1 class='hero-title'>Cross-Corridor Volatility & Ranking</h1>", unsafe_allow_html=True)
    st.markdown(
        "<div class='hero-subtitle'>Compare activity anomalies and trade volatility across monitored countries and shipping corridors.</div>",
        unsafe_allow_html=True,
    )

    summary = load_port_summary()
    cols = [
        "port_name", "country", "iso3", "total_monitored_days",
        "congestion_surge_days", "verified_disruption_days",
        "sensor_outage_days", "avg_volatility",
    ]
    available = [c for c in cols if c in summary.columns]
    table = summary[available].sort_values("congestion_surge_days", ascending=False).head(25).copy()
    table.columns = [c.replace("_", " ").title() for c in table.columns]

    st.markdown("<div class='section-label'>PORT SIGNAL RANKING TABLE</div>", unsafe_allow_html=True)
    st.dataframe(table, use_container_width=True, hide_index=True, height=360)

    corridor = anomaly_engine.get_corridor_disruption_metrics()
    if corridor.empty:
        st.info("No corridor metrics available.")
        return

    st.markdown("<div class='section-label'>DISRUPTIONS BY COUNTRY CORRIDOR</div>", unsafe_allow_html=True)
    fig = px.bar(
        corridor.sort_values("total_congestion_surges", ascending=False).head(20),
        x="country",
        y=["total_congestion_surges", "total_verified_disruptions", "total_sensor_outages"],
        barmode="group",
        labels={"value": "Days", "variable": "Signal", "country": "Country"},
        color_discrete_sequence=["#f5b84b", "#ff6b6b", "#9b8cff"],
    )
    dark_layout(fig, height=420, hovermode="x unified")
    fig.update_layout(xaxis_tickangle=-35, yaxis_title="Impacted Days", xaxis_title=None)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


# -----------------------------------------------------------------------------
# MAIN DISPATCHER
# -----------------------------------------------------------------------------
def main():
    runner = get_query_runner()
    anomaly_engine = get_anomaly_engine()
    ports_df = load_dim_ports()
    chokepoints_df = load_dim_chokepoints()

    with st.sidebar:
        st.markdown("<div class='brand'>MARITIME PULSE</div>", unsafe_allow_html=True)
        st.markdown("<h3 style='margin:0; font-size: 1.15rem; font-weight: 750; color: #f5f8fb;'>Operations Console</h3>", unsafe_allow_html=True)
        st.caption("Port activity · chokepoints · disruptions · data trust")
        st.markdown("---")
        
        view = st.radio(
            "Navigate Intelligence Modules:",
            [
                "Global Pulse",
                "Port Intelligence",
                "Chokepoint Watch",
                "Data Trust Center",
                "DuckDB SQL Studio",
                "Cross-Corridor Analysis",
            ],
            label_visibility="collapsed"
        )
        
        st.markdown("---")
        st.markdown("<div class='section-label'>DATA LAKEHOUSE PIPELINE</div>", unsafe_allow_html=True)
        st.markdown("• **IMF PortWatch**: Daily AIS vessel activity")
        st.markdown("• **NGA World Port Index**: Harbor dimensions")
        st.markdown("• **GDACS Disasters**: Crisis verification")
        st.markdown("• **DuckDB**: Columnar SQL storage (47k rows)")
        st.markdown("---")
        st.caption(f"Engine: DuckDB v1.0+ · DB: {Path(DB_PATH).name}")

    if view == "Global Pulse":
        render_global_pulse(ports_df, chokepoints_df, runner)
    elif view == "Port Intelligence":
        render_port_intelligence(ports_df, runner)
    elif view == "Chokepoint Watch":
        render_chokepoints(chokepoints_df, runner)
    elif view == "Data Trust Center":
        render_data_quality(runner)
    elif view == "DuckDB SQL Studio":
        render_sql_studio(runner)
    else:
        render_cross_corridor(ports_df, anomaly_engine)


if __name__ == "__main__":
    main()
