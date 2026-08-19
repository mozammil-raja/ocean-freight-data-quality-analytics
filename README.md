# 🚢 Ocean Freight Data Quality & Analytics Pipeline
### *Multi-Source AIS Telemetry Ingestion, Automated QA Auditing, DuckDB SQL Window Baselines & Port Activity Analytics*

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776AB.svg?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![Database: DuckDB](https://img.shields.io/badge/Database-DuckDB%201.5-FFF000.svg?style=flat&logo=duckdb&logoColor=black)](https://duckdb.org/)
[![UI: Streamlit](https://img.shields.io/badge/Dashboard-Streamlit%201.61-FF4B4B.svg?style=flat&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Testing: Pytest](https://img.shields.io/badge/Tests-15%2F15%20Passed%20(100%25)-brightgreen.svg?style=flat&logo=pytest&logoColor=white)](https://pytest.org/)
[![Code Style: Ruff](https://img.shields.io/badge/Code%20Style-Ruff-000000.svg?style=flat&logo=ruff&logoColor=white)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 📌 Executive Summary & Industry Motivation

Global container shipping networks transport over **80% of world trade volume**. Downstream supply chain systems—including vessel arrival prediction (ETA), container dwell-time forecasting, and port congestion tracking—rely critically on daily Automatic Identification System (AIS) vessel tracking data.

However, raw maritime telemetry is fraught with real-world data quality degradation:
1. **Upstream AIS Sensor Dropouts**: Satellite receivers and terrestrial antennas frequently lose vessel contact, resulting in sudden, unnotified zero-call days that distort rolling trendlines.
2. **Asymmetric Disruption Noise**: Natural disasters (e.g., tropical cyclones) and geopolitical crises (e.g., the Red Sea shipping diversions) trigger genuine trade collapses that should *not* be treated as sensor failures.
3. **Statistical Data Leakage**: Standard rolling baseline computations often include the current anomalous day within the rolling mean and variance, artificially damping anomaly detection sensitivity ($Z$-scores).
4. **Time-Series Date Gaps**: Non-continuous daily reporting skews row-based window queries across arbitrary temporal boundaries.

This production-grade data engineering and analytics pipeline solves these challenges by combining **multi-source ingestion (IMF PortWatch, NGA World Port Index, GDACS)**, **automated QA validation**, **continuous calendar spine imputation**, and **vectorized DuckDB SQL window functions** to deliver high-integrity telemetry and real-time observability.

---

## 🏛️ System Architecture & End-to-End Data Flow

```mermaid
flowchart TD
    subgraph Stage1["1. Multi-Source Ingestion Layer"]
        A1["IMF PortWatch REST API<br/>(47,000+ Daily Portcalls & Trade Flows)"]
        A2["NGA World Port Index<br/>(2,065 Global Port Geometries)"]
        A3["IMF PortWatch Disruptions<br/>(132 Historical Maritime Events)"]
        A4["GDACS API & GeoJSON<br/>(Global Natural Disaster Alerts)"]
    end

    subgraph Stage2["2. QA Validation & Continuous Spine Engine"]
        B1["Schema & Strict Type Enforcement"]
        B2["Composite Primary Key Deduplication<br/>(portid, date)"]
        B3["Continuous Calendar Spine Generation<br/>(Zero Temporal Gaps, 2022–2024)"]
        B4["Spatial Metadata & Event Tokenization"]
        B5[("Fused Interim Parquet Datasets<br/>data/interim/")]
    end

    subgraph Stage3["3. Embedded Analytical Warehouse (DuckDB)"]
        C1[("dim_ports<br/>(2,065 Ports)")]
        C2[("fact_port_daily<br/>(47,128 Port-Days)")]
        C3[("dim_chokepoints<br/>(28 Bottlenecks)")]
        C4[("fact_chokepoints_daily<br/>(30,688 Transits)")]
        C5[("fact_disruption_events<br/>(Disaster Feeds)")]
        C6[("dq_audit_log<br/>(1,190 Audit Entries)")]
    end

    subgraph Stage4["4. Leakage-Free SQL Window Feature Engine"]
        D1["Preceding 7d / 30d Moving Averages<br/>ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING"]
        D2["Preceding 30d Variance & Volatility (CV)"]
        D3["Prior-Period Standardized Z-Score"]
        D4["Rolling 30d IQR Outlier Bounds"]
        D5["Strict Tokenized Disruption Window Join"]
        D6[("feature_port_daily_metrics<br/>(47,128 Rows)")]
    end

    subgraph Stage5["5. Interactive Telemetry Console (Streamlit)"]
        E1["Port Activity & Baseline Tracker (±2σ Bands)"]
        E2["Dark-Matter Carto Geospatial Fleet Map"]
        E3["Real-Time Data Quality & Audit Scorecard"]
        E4["Strategic Maritime Chokepoints Monitor"]
        E5["Cross-Corridor Volatility & CV Heatmap"]
        E6["Embedded DuckDB SQL Analytics Studio"]
    end

    Stage1 --> Stage2
    Stage2 --> Stage3
    Stage3 --> Stage4
    Stage4 --> Stage5
```

---

## 📐 Mathematical & Statistical Formulations

### 1. Leakage-Free Rolling Baseline ($Z$-Score)
To ensure complete statistical independence and prevent current-day anomalies from contaminating their own benchmark, rolling moving averages ($\mu_{30\text{d}, t-1}$) and sample standard deviations ($\sigma_{30\text{d}, t-1}$) are calculated strictly over the **preceding 30 calendar days**:

$$Z_t = \frac{x_t - \mu_{30\text{d}, t-1}}{\sigma_{30\text{d}, t-1}}$$

Where:
$$\mu_{30\text{d}, t-1} = \frac{1}{30}\sum_{i=1}^{30} x_{t-i}$$

$$\sigma_{30\text{d}, t-1} = \sqrt{\frac{1}{29}\sum_{i=1}^{30} \left(x_{t-i} - \mu_{30\text{d}, t-1}\right)^2}$$

#### DuckDB SQL Implementation:
```sql
AVG(portcalls_total) OVER (
    PARTITION BY port_id 
    ORDER BY activity_date 
    ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
) AS portcalls_ma_30d,

STDDEV(portcalls_total) OVER (
    PARTITION BY port_id 
    ORDER BY activity_date 
    ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
) AS portcalls_std_30d
```

---

### 2. Scale-Invariant Trade Volatility (Coefficient of Variation)
Absolute standard deviation scales with port throughput. To fairly compare mega-hubs against regional feeder ports, we compute the dimensionless **Coefficient of Variation ($\text{CV}_{30\text{d}}$)**:

$$\text{CV}_{30\text{d}, t} = \frac{\sigma_{30\text{d}, t-1}}{\mu_{30\text{d}, t-1}}$$

* **Mega-Hub Example (Shanghai / Singapore)**: High volume ($\mu \approx 30$), low relative variance ($\sigma \approx 3$) $\implies \text{CV} \approx 0.10$ (stable operations).
* **Feeder Port Example (Tuticorin / Cochin)**: Low volume ($\mu \approx 2$), high relative variance ($\sigma \approx 2.5$) $\implies \text{CV} \approx 1.25$ (intermittent schedule volatility).

---

### 3. Port Traffic Activity Deviation Index ($\text{Activity Deviation}\,\%$)
Measures the percentage departure in daily berthing throughput relative to the preceding 30-day baseline, acting as a proxy for berthing demand pressure:

$$\text{Deviation}_t = \left( \frac{x_t - \mu_{30\text{d}, t-1}}{\mu_{30\text{d}, t-1}} \right) \times 100$$

---

### 4. Robust Rolling IQR Outlier Bounds
In addition to Gaussian $Z$-scores, the analytics engine computes non-parametric **Interquartile Range (IQR)** bounds over historical rolling windows:

$$\text{IQR}_{30\text{d}} = Q_{75} - Q_{25}$$

$$\text{Lower Bound} = Q_{25} - 1.5 \times \text{IQR}_{30\text{d}}, \quad \text{Upper Bound} = Q_{75} + 1.5 \times \text{IQR}_{30\text{d}}$$

---

### 5. Domain-Aware Anomaly Classification Taxonomy
The pipeline systematically isolates genuine physical disruption shocks from upstream sensor noise:

```text
                                  Daily Observation (x_t)
                                             │
                       ┌─────────────────────┴─────────────────────┐
                       ▼                                           ▼
             |Z-Score| <= 2.5                             |Z-Score| > 2.5
                     │                                             │
             ┌───────┴───────┐                             ┌───────┴───────┐
             ▼               ▼                             ▼               ▼
        portcalls > 0   portcalls = 0                 Z > +2.5        Z < -2.5
        [ NORMAL ]      & μ_30d > 3.0            [ CONGESTION_SURGE ]     │
                        [ SENSOR_OUTAGE ]                                 │
                                                        ┌─────────────────┴─────────────────┐
                                                        ▼                                   ▼
                                              Within Disruption Event?            No Disruption Linked
                                              [ VERIFIED_DISRUPTION ]             [ UNEXPLAINED_DROP ]
```

---

## 🛡️ Empirical Quality Assurance & Benchmark Scorecard

| Quality Dimension | Measured Metric | Implementation Standard | Audit Status |
| :--- | :--- | :--- | :--- |
| **Total Ingested Scope** | **47,128 rows** | Complete 2022–2024 Global Daily Scope | **100% Ingested** |
| **Statistical Leakage Check** | **Preceding Window** | `ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING` | **Verified Zero Leakage** |
| **Schema Integrity** | **PASSED (100%)** | Zero Null Primary Keys, Positive Metric Bounds | **0 Blocking Violations** |
| **Primary Key Uniqueness** | **0 collisions** | Unique `(portid, date)` Candidate PK | **0.00% Duplicate Rate** |
| **Temporal Completeness** | **0 skipped days** | Continuous Multi-Year Calendar Spine | **100% Continuity** |
| **Disruption Association** | **Exact Token Match** | Tokenized Port ID & Country Filter | **0 False Positives on NULL** |
| **SQL Window Execution Time**| **0.18 seconds** | Native DuckDB Vectorized Window Engine | **Sub-Second Execution** |
| **Automated Test Coverage** | **15 / 15 Passed** | Self-Contained In-Memory DB Fixtures | **100% Pytest Pass Rate** |

---

## 🔍 Real-World Case Studies & Analytical Findings

### 1. Cyclone Biparjoy (Arabian Sea / Mundra Port — June 2023)
* **Observed Signal**: Daily vessel calls at the Port of Mundra (`port1012`) collapsed by over **85%** ($Z < -3.2$) for consecutive days.
* **Disruption Cross-Validation**: Spatial-temporal overlap with `EVT_2023_TC_BIPARJOY`. Outer anchorage evacuations and mandatory berthing suspension occurred.
* **Classification**: Correctly isolated as **`VERIFIED_DISRUPTION`**.

```text
Port of Mundra (port1012) — June 2023 Vessel Activity:
Calls |
 25   |  *  *  *                                      *  *
 20   |           *  *                          *  *
 15   |                 *  *              *  *
 10   |                       *     *  *
  0   |                          * (Cyclone Biparjoy Collapse: Z = -3.42)
      +─────────────────────────────────────────────────────── Date
        Jun 01        Jun 10       Jun 15        Jun 20       Jun 30
```

---

### 2. Red Sea Shipping Crisis (Suez Canal Decline & Cape of Good Hope Diversions)
* **Suez Canal Volume**: Daily transits plummeted from **~48 ships/day** down to **18–20 ships/day** (**-58% structural drop**).
* **Cape of Good Hope Diversion**: Concurrently, daily vessel transits around the Cape of Good Hope surged from **~55 ships/day** to **90+ ships/day** (**+64% rerouting surge**).
* **Downstream European Hub Impact**: Caused arrival bunching at Rotterdam and Antwerp, resulting in sustained $+35\%$ activity surges.

```text
Chokepoint Daily Vessel Transits (2023–2024 Structural Shift):
Transits/Day |
    100      |                                      ▲ Cape of Good Hope (+64% Surge)
     80      |  ─── Suez Canal Baseline (~48/day) ───
     60      |                                      ▼ Suez Canal Collapse (-58% Decline)
     40      |
     20      |
             +─────────────────────────────────────────────────────── Date
               Q1 2023         Q3 2023         Q1 2024         Q4 2024
```

---

### 3. Upstream Telemetry Sensor Noise Separation
* **Observed Signal**: Major container gateway port averaging 22 calls/day drops to exactly 0 calls on a single Tuesday, then snaps back to 21 calls on Wednesday with zero recorded weather or labor events.
* **Classification**: Correctly isolated as **`SENSOR_OUTAGE`**, preserving downstream baseline stability and preventing false alarm cascades.

---

## 🖥️ Streamlit Interactive Telemetry Console

The project features a **Hybrid Telemetry & Operations Console** inspired by mission-critical operations consoles:

| Console View | Technical Capabilities |
| :--- | :--- |
| **1. Port Congestion & Baseline Tracker** | Time-series telemetry with 7d/30d moving baselines, $\pm 2\sigma$ confidence bands, surge markers, and disruption alerts. |
| **2. Global Geospatial Fleet Map** | Carto dark-matter mapbox projection visualizing strategic hubs, throughput volume, and regional status. |
| **3. Data Quality & Audit Scorecard** | Live queryable `dq_audit_log` explorer, multi-severity filters, and anomaly taxonomy breakdown. |
| **4. Strategic Maritime Chokepoints Monitor** | Suez Canal, Panama Canal, Bab el-Mandeb, and Cape of Good Hope transit analytics with rerouting volume shifts. |
| **5. Cross-Corridor Volatility Heatmap** | Trade corridor volatility comparison and country-level coefficient of variation ranking. |
| **6. Embedded DuckDB SQL Studio** | Live SQL terminal with interactive query presets for custom analytics. |

---

## ⚡ Quickstart & Installation

### 1. Clone & Setup Virtual Environment
```bash
git clone https://github.com/mozammil-raja/ocean-freight-data-quality-analytics.git
cd ocean-freight-data-quality-analytics

# Create and activate virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# Install locked dependencies
pip install -r requirements.txt
```

### 2. Execute End-to-End Pipeline
```bash
python -m src.pipeline --full
# or with Makefile:
make run
```
*Executes Ingestion $\rightarrow$ QA Validation $\rightarrow$ Parquet Spine Fusion $\rightarrow$ DuckDB Loading $\rightarrow$ SQL Feature Engineering in seconds (fast with local cache/offline mode).*

### 3. Run Automated Pytest Suite
```bash
pytest -v
# or with Makefile:
make test
# plus linting & type checking:
make lint
make typecheck
```

### 4. Launch Streamlit Telemetry Dashboard
```bash
streamlit run dashboard/app.py
# or with Makefile:
make dashboard
```

> 📐 **Architecture**: See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for a complete end-to-end system flow, statistical formulations, and anomaly classification taxonomy.

---

## 📂 Repository Layout

```text
ocean-freight-data-quality-analytics/
├── .gitignore                       # Clean repo rules (data, cache, environments)
├── LICENSE                          # Open-source MIT License
├── README.md                        # Comprehensive system documentation
├── requirements.txt                 # Exact pinned dependencies
├── .env.example                     # Environment template
│
├── config/
│   ├── __init__.py
│   └── settings.py                  # Environment-aware endpoints, ports, and thresholds
│
├── data/
│   ├── raw/                         # Raw extracts (portwatch_daily, chokepoints, WPI, GDACS)
│   ├── interim/                     # Fused Parquet datasets (fused_dataset, fused_chokepoints)
│   └── processed/                   # Embedded DuckDB database (shipment_analytics.db)
│
├── src/
│   ├── __init__.py
│   ├── pipeline.py                  # Single-command CLI orchestrator (Stages 1–5)
│   ├── ingest/                      # Multi-source fetchers (ArcGIS FeatureServer & GDACS API)
│   ├── validation/                  # SchemaValidator, DataQualityAuditor, SQL gap checks
│   │   └── sql/
│   │       ├── duplicate_check.sql  # Composite key collision detector (portid, date)
│   │       └── missing_date_gaps.sql# Time-series continuity gap detector (LAG)
│   ├── cleaning/                    # Calendar spine generator and Parquet fusion
│   ├── db/                          # DDL schemas and high-speed DuckDB loader
│   │   ├── schema.sql               # Star Schema table definitions
│   │   └── load_to_db.py            # Vectorized database loader
│   ├── features/                    # SQL window function feature engineering
│   │   └── build_features.py        # Rolling baselines (leakage-free), volatility, and Z-scores
│   └── analytics/                   # SQL analytics runner and anomaly detection
│       ├── run_queries.py           # DuckDB query executor
│       ├── anomaly_detection.py     # Statistical anomaly & IQR filtering engine
│       └── queries/                 # Version-controlled production .sql files
│           ├── rolling_baseline_deviation.sql
│           ├── port_disruption_summary.sql
│           ├── disruption_correlation.sql
│           ├── chokepoint_transit_impact.sql
│           └── data_quality_summary.sql
│
├── dashboard/
│   └── app.py                       # Hybrid Telemetry & Operations Console (Streamlit)
│
├── tests/
│   ├── conftest.py                  # Self-contained in-memory DuckDB fixture
│   ├── test_validation.py           # Unit tests for schema, spine & cleaners
│   ├── test_features.py             # Unit tests for rolling window math & leakage prevention
│   └── test_sql_queries.py          # Integration tests for SQL queries
│
├── notebooks/
│   ├── 01_exploration.ipynb         # Raw dataset exploration (executed)
│   ├── 02_data_quality_findings.ipynb # Portfolio narrative on anomalies & fixes (executed)
│   └── 03_analysis.ipynb            # Port congestion & chokepoint disruption analysis (executed)
│
└── docs/
    ├── data_quality_report.md       # Automated QA scorecard
    └── data_quality_log.md          # Chronological anomaly investigation log
```

---

## 👤 Author & Credits
**Mozammil Raja**  
*Ocean Freight Analytics & Data Quality Engineering*  
*Project Repository*: [mozammil-raja/ocean-freight-data-quality-analytics](https://github.com/mozammil-raja/ocean-freight-data-quality-analytics)
