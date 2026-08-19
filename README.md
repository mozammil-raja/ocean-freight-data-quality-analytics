# 🚢 Ocean Freight Data Quality & Analytics Pipeline
### *Multi-Source AIS Telemetry Ingestion, Automated QA Auditing, DuckDB SQL Window Baselines & Port Activity Analytics*

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776AB.svg?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![Database: DuckDB](https://img.shields.io/badge/Database-DuckDB%201.5-FFF000.svg?style=flat&logo=duckdb&logoColor=black)](https://duckdb.org/)
[![UI: Streamlit](https://img.shields.io/badge/Dashboard-Streamlit%201.61-FF4B4B.svg?style=flat&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Testing: Pytest](https://img.shields.io/badge/Tests-15%2F15%20Passed%20(100%25)-brightgreen.svg?style=flat&logo=pytest&logoColor=white)](https://pytest.org/)
[![Code Style: Ruff](https://img.shields.io/badge/Code%20Style-Ruff-000000.svg?style=flat&logo=ruff&logoColor=white)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 📌 Executive Summary & Problem Motivation

In international maritime supply chains, containerized freight schedules depend on reliable vessel arrival forecasting. Upstream predictive models (such as ETA prediction and dwell-time trackers) are only as trustworthy as the raw telemetry feeding them. If daily port call streams suffer from **satellite AIS dropouts, duplicated timestamps, or missing calendar dates**, downstream forecasting models emit false congestion alarms and distorted trend signals.

This project delivers an enterprise-grade data engineering, validation, and analytics layer:

* **Automated Multi-Source Fusion**: Integrates **IMF PortWatch** (47,000+ daily vessel observations), **NGA World Port Index** (spatial/infrastructure metadata across global ports), and **GDACS** (natural disaster and crisis alerts) into an optimized columnar Parquet and DuckDB pipeline.
* **Automated QA Validation Engine**: Enforces schema reconciliation, continuous calendar spine generation, and statistical anomaly detection ($Z$-score and IQR outlier bounds) to reliably separate **True Operational Disruptions** from **Upstream Sensor Noise**.
* **Mathematically Rigorous Rolling SQL Baselines**: Excludes the current observation (`ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING`) to eliminate statistical data leakage, computing rolling moving averages, scale-invariant trade volatility ($\text{CV}_{30\text{d}}$), and traffic activity deviation indices in **<0.2 seconds** in DuckDB.
* **Interactive Data Observability Dashboard**: Delivers a high-throughput Streamlit telemetry console featuring dark-matter Mapbox geospatial tracking, $\pm 2\sigma$ confidence bands, multi-chokepoint rerouting analytics, and an embedded DuckDB SQL studio.

---

## 🏛️ System Architecture

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│                           1. MULTI-SOURCE INGESTION                              │
│  IMF PortWatch API (Daily Portcalls & Volume) │ NGA World Port Index (Spatial)    │
│  PortWatch Disruption Registry                │ GDACS Global Disaster Feed (API) │
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         │
                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                      2. QA VALIDATION & DATA CLEANING ENGINE                     │
│  Schema Checks & Non-Negative Bounds   │ Complete Daily Calendar Spine Per Port  │
│  Composite Key Deduplication (PK)      │ Fused Spatial Parquet Storage           │
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         │
                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                     3. EMBEDDED RELATIONAL DATABASE (DuckDB)                     │
│  dim_ports (Global Hubs)               │ fact_port_daily (47,000+ port-days)     │
│  dim_chokepoints (Strategic Corridors) │ fact_chokepoints_daily (Daily Transits) │
│  fact_disruption_events (Crisis Logs)  │ dq_audit_log (Continuous QA Ledger)     │
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         │
                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                      4. SQL WINDOW FEATURES & ANOMALY ENGINE                     │
│  Prior 7d / 30d Moving Averages        │ 30d Standard Deviation & Volatility (CV)│
│  Prior-Period Z-Scores & Activity Dev% │ Strict Tokenized Disruption Join        │
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         │
                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                   5. INTERACTIVE DASHBOARD & OBSERVABILITY UI                    │
│  Port Activity & Baseline Tracker      │ Global Geospatial Fleet Map             │
│  Data Quality & Audit Scorecard        │ Strategic Maritime Chokepoint Monitor   │
│  Cross-Corridor Volatility Heatmap     │ Embedded DuckDB SQL Analytics Studio    │
└──────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📐 Mathematical & Statistical Formulations

### 1. Rolling Standardized Baseline ($Z$-Score) — Data Leakage Prevention
To prevent the current day's anomaly from contaminating its own baseline, the rolling mean and standard deviation are computed strictly over the preceding 30 calendar days:
$$Z_t = \frac{\text{portcalls}_t - \mu_{30\text{d}, t-1}}{\sigma_{30\text{d}, t-1}}$$
Where:
$$\mu_{30\text{d}, t-1} = \frac{1}{30}\sum_{k=1}^{30} \text{portcalls}_{t-k} \quad\text{and}\quad \sigma_{30\text{d}, t-1} = \sqrt{\frac{1}{29}\sum_{k=1}^{30} (\text{portcalls}_{t-k} - \mu_{30\text{d}, t-1})^2}$$

In DuckDB SQL window syntax:
```sql
AVG(portcalls_total) OVER (
    PARTITION BY port_id 
    ORDER BY activity_date 
    ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
) AS portcalls_ma_30d
```

### 2. Scale-Invariant Trade Volatility (Coefficient of Variation)
$$\text{CV}_{30\text{d}, t} = \frac{\sigma_{30\text{d}, t-1}}{\mu_{30\text{d}, t-1}}$$
*Why this matters*: $\text{CV}$ is dimensionless, allowing fair volatility comparisons between mega-hubs (e.g., Shanghai with $\mu=25, \text{CV}=0.12$) and feeder ports (e.g., Tuticorin with $\mu=2, \text{CV}=1.50$).

### 3. Port Traffic Activity Deviation Index ($\text{Activity Deviation}\,\%$)
$$\text{Deviation}_t = \left( \frac{\text{portcalls}_t - \mu_{30\text{d}, t-1}}{\mu_{30\text{d}, t-1}} \right) \times 100$$
Provides an intuitive percentage above or below the preceding 30-day baseline traffic volume (proxy for berthing throughput pressure).

### 4. Domain-Aware Anomaly Classification Taxonomy
```python
if z_score < -2.5 and is_active_disruption_window:
    category = "VERIFIED_DISRUPTION"  # Validated physical event (Cyclone / Strike)
elif portcalls == 0 and rolling_mean_30d > 3.0:
    category = "SENSOR_OUTAGE"        # Upstream AIS telemetry dropout
elif z_score > 2.5:
    category = "CONGESTION_SURGE"     # Extreme vessel queue / traffic surge
elif z_score < -2.5:
    category = "UNEXPLAINED_DROP"     # Statistical drop requiring investigation
else:
    category = "NORMAL"               # Standard operational baseline
```

---

## 🛡️ Empirical Mathematical & Data Quality Scorecard

| Quality Dimension | Measured Metric | Implementation Standard | Audit Status |
| :--- | :--- | :--- | :--- |
| **Total Ingested Records** | **47,800+ rows** | Full 2022–2024 Daily Scope | **100% Ingested** |
| **Statistical Leakage Check** | **Preceding Window** | `ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING` | **Verified Zero Leakage** |
| **Schema Integrity** | **PASSED (100%)** | Zero Null Primary Keys / Non-Negative Bounds | **0 Blocking Errors** |
| **Primary Key Collisions** | **0 collisions** | Unique `(port_id, date)` Candidate PK | **0.00% Duplicate Rate** |
| **Time-Series Completeness** | **0 skipped days** | Continuous Multi-Year Calendar Spine | **100% Continuity** |
| **Disruption Matching** | **Exact Token Match** | Tokenized Port ID & Country Filter | **0 False Positives on NULL** |
| **Automated Test Coverage** | **15 / 15 Passed** | Fixtures, In-Memory DB & Unit Math Tests | **100% Pytest Pass Rate** |

---

## 🔍 Key Real-World Case Studies Captured

### 1. Cyclone Biparjoy (Mundra Port Suspension — June 2023)
* **Observed Signal**: Daily vessel calls at Port of Mundra (`port1012`) collapsed by over $85\%$ ($Z < -3.2$) for consecutive days.
* **Root Cause & Correlation**: Overlapped with `EVT_2023_TC_BIPARJOY` in the Arabian Sea. Mandatory berthing suspension and outer anchorage evacuations.
* **Classification**: Correctly isolated as **`VERIFIED_DISRUPTION`**.

### 2. Red Sea Shipping Crisis (Suez Canal Decline & Cape Rerouting — 2023–2024)
* **Observed Signal**: Daily container transits through the Suez Canal dropped from ~38 ships/day to 12–15 ships/day ($>55\%$ structural decline).
* **Corridor Impact**: Concurrently, daily transits around the Cape of Good Hope surged by $+64\%$, creating downstream arrival bunching at European gateway hubs (Rotterdam, Antwerp).

### 3. AIS Telemetry Dropout Separation
* **Observed Signal**: Major gateway port averaging 22 calls/day drops to exactly 0 calls for a single Tuesday, snapping back to 21 calls on Wednesday with zero recorded weather events.
* **Classification**: Correctly isolated as **`SENSOR_OUTAGE`**, preventing downstream baseline corruption.

---

## ⚡ Quickstart & Installation

### 1. Clone & Setup Environment
```bash
git clone https://github.com/mozammil-raja/ocean-freight-data-quality-analytics.git
cd ocean-freight-data-quality-analytics

# Create and activate virtual environment
python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On Linux/macOS:
source .venv/bin/activate

# Install locked dependencies
pip install -r requirements.txt
```

### 2. Execute End-to-End Pipeline CLI
```bash
python -m src.pipeline --full
```
*Runs Ingestion $\rightarrow$ QA Validation $\rightarrow$ Parquet Fusion $\rightarrow$ DuckDB Load $\rightarrow$ SQL Feature Engineering in **~5 seconds**.*

### 3. Run Automated CI/CD Test Suite
```bash
pytest -v
```

### 4. Launch Interactive Streamlit Dashboard
```bash
streamlit run dashboard/app.py
```

---

## 🖥️ Streamlit Dashboard Views

| Dashboard Tab | Key Capabilities |
| :--- | :--- |
| **1. Port Congestion & Baseline Tracker** | Time-series telemetry with 7d/30d moving baselines, $\pm 2\sigma$ confidence bands, surge markers, and disruption alerts. |
| **2. Global Geospatial Fleet Map** | Carto dark-matter mapbox projection visualizing strategic hubs, throughput volume, and regional status. |
| **3. Data Quality & Audit Scorecard** | Live queryable `dq_audit_log` explorer, multi-severity filters, and anomaly taxonomy breakdown. |
| **4. Strategic Maritime Chokepoints Monitor** | Suez Canal, Panama Canal, Bab el-Mandeb, and Cape of Good Hope transit analytics with rerouting volume shifts. |
| **5. Cross-Corridor Volatility Heatmap** | Trade corridor volatility comparison and country-level coefficient of variation ranking. |
| **6. Embedded DuckDB SQL Studio** | Live SQL terminal with interactive query presets for custom analytics. |

---

## 📂 Repository Layout

```text
ocean-freight-data-quality-analytics/
├── .gitignore                       # Ignores .plan/, *.parquet, *.db, .env, __pycache__
├── LICENSE                          # MIT License
├── README.md                        # Master documentation & architecture
├── requirements.txt                 # Locked exact dependencies
├── .env.example                     # Environment configuration template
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
│   ├── pipeline.py                  # Single-command CLI orchestrator
│   ├── ingest/                      # Ingestion fetchers for ArcGIS & GDACS feeds
│   ├── validation/                  # SchemaValidator, DataQualityAuditor, SQL gap checks
│   │   └── sql/
│   │       ├── duplicate_check.sql  # Composite key collision detector (portid, date)
│   │       └── missing_date_gaps.sql# Time-series continuity gap detector (LAG)
│   ├── cleaning/                    # Deduplication, calendar spine, and Parquet fusion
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
│   ├── conftest.py                  # In-memory fixture database and mock generators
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
