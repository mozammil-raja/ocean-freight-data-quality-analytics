# 🏛️ System Architecture — Ocean Freight Data Quality & Analytics

## 1. High-Level System Flow

```mermaid
flowchart LR
    subgraph Sources["🌐 External Data Sources"]
        A1["IMF PortWatch ArcGIS REST API<br/>Daily Port Calls & Trade"]
        A2["NGA World Port Index<br/>2,065 Global Port Geometries"]
        A3["PortWatch Disruptions DB<br/>132 Historical Events"]
        A4["GDACS API<br/>Natural Disaster Alerts"]
    end

    subgraph Ingest["1. Ingestion Layer<br><i>src/ingest/</i>"]
        B1["fetch_portwatch.py"]
        B2["fetch_port_index.py"]
        B3["fetch_disruptions.py"]
    end

    subgraph QA["2. QA & Validation Layer<br><i>src/validation/</i>"]
        C1["SchemaValidator<br>(types, PK, ISO3)"]
        C2["DataQualityAuditor<br>(duplicates, gaps, outliers)"]
        C3["SQL: duplicate_check<br>& missing_date_gaps"]
    end

    subgraph Clean["3. Cleaning & Spine Fusion<br><i>src/cleaning/</i>"]
        D1["Calendar Spine<br>Continuous 2022-2024"]
        D2["Dedup + Impute 0"]
        D3["Parquet Fused Interim"]
    end

    subgraph DB["4. Embedded Warehouse<br><i>src/db/</i>"]
        E1["DuckDB Star Schema"]
        E2["dim_ports / dim_chokepoints"]
        E3["fact_port_daily / fact_chokepoints"]
        E4["dq_audit_log"]
    end

    subgraph Features["5. Feature Engine<br><i>src/features/</i>"]
        F1["Leakage-Free Rolling Baselines<br>(ROWS 30 PRECEDING..1 PRECEDING)"]
        F2["Z-Score, CV, IQR, WoW"]
        F3["Anomaly Taxonomy"]
    end

    subgraph UI["6. Streamlit Console<br><i>dashboard/app.py</i>"]
        G1["Global Fleet Radar"]
        G2["Port Intelligence"]
        G3["Chokepoint Watch"]
        G4["DQ Observability"]
        G5["SQL Studio"]
    end

    A1 & A2 & A3 & A4 --> Ingest
    Ingest --> QA
    QA --> Clean
    Clean --> DB
    DB --> Features
    Features --> UI
```

## 2. **Mathematical Rigor: Leakage-Free Rolling Baselines**

The core analytics engine computes rolling statistics **strictly over preceding periods**, never including the current observation. This prevents a spike day from inflating its own baseline while also preventing look-ahead leakage.

```sql
AVG(portcalls_total) OVER (
    PARTITION BY port_id
    ORDER BY activity_date
    ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING   -- excludes current row
) AS portcalls_ma_30d
```

This is verified in `tests/test_features.py::test_rolling_baseline_excludes_current_day`.

## 3. **Anomaly Classification v1**

```mermaid
graph TD
    A["Daily Observation x_t<br>Z-score vs 30d prior baseline"] --> B{"|Z| > 2.5?"}
    B -->|No| C["NORMAL"]
    B -->|Yes, Z > 2.5| D["CONGESTION_SURGE"]
    B -->|Yes, Z < -2.5| E{"In registered<br>disruption window?"}
    E -->|Yes| F["VERIFIED_DISRUPTION"]
    E -->|No, portcalls=0, baseline>3| G["SENSOR_OUTAGE"]
    E -->|No| H["UNEXPLAINED_DROP"]
```

## 4. **Query/File Map**

| Concern | File |
| :--- | :--- |
| Pipeline orchestrator | `src/pipeline.py` |
| ArcGIS REST ingestion | `src/ingest/fetch_portwatch.py` |
| World Port Index ingestion | `src/ingest/fetch_port_index.py` |
| Disruptions + GDACS | `src/ingest/fetch_disruptions.py` |
| Schema validation | `src/validation/schema_checks.py` |
| Audit & Markdown report | `src/validation/data_quality_report.py` |
| Calendar spine + fusion | `src/cleaning/clean_pipeline.py` |
| DuckDB DDL | `src/db/schema.sql` |
| DB loader | `src/db/load_to_db.py` |
| Feature engineering SQL | `src/features/build_features.py` |
| Analytics query runner | `src/analytics/run_queries.py` |
| Anomaly detection / IQR | `src/analytics/anomaly_detection.py` |
| Production SQL queries | `src/analytics/queries/*.sql` |
| Streamlit console | `dashboard/app.py` |

## 5. **Portfolio-Relevant Skills Demonstrated**

- **Data Engineering**: multi-source REST ingestion, pagination, retries, idempotent DB loads.
- **Data Quality**: schema enforcement, composite-key dedup, calendar spine continuity, audit scoring.
- **Analytics / Statistics**: leakage-free rolling windows, z-tests, coefficient of variation, IQR outlier bounds, anomaly taxonomy design.
- **Embedded OLAP**: DuckDB columnar engine, window functions, parameterized SQL.
- **Production Tooling**: Makefile, ruff/mypy, pytest fixtures, Streamlit telemetry console, versioned SQL.