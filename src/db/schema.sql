-- ====================================================================
-- OCEAN FREIGHT ANALYTICS RELATIONAL DDL (DuckDB / ANSI SQL)
-- Database: data/processed/shipment_analytics.db
-- ====================================================================

-- 1. DIMENSION: Master Ports Reference Table
CREATE TABLE IF NOT EXISTS dim_ports (
    port_id VARCHAR PRIMARY KEY,
    port_name VARCHAR NOT NULL,
    country VARCHAR NOT NULL,
    iso3 VARCHAR(3) NOT NULL,
    continent VARCHAR,
    locode VARCHAR,
    latitude DOUBLE,
    longitude DOUBLE,
    vessel_count_total INTEGER,
    industry_top1 VARCHAR,
    industry_top2 VARCHAR,
    industry_top3 VARCHAR,
    share_country_maritime_import DOUBLE,
    share_country_maritime_export DOUBLE
);

-- 2. DIMENSION: Strategic Maritime Chokepoints
CREATE TABLE IF NOT EXISTS dim_chokepoints (
    chokepoint_id VARCHAR PRIMARY KEY,
    chokepoint_name VARCHAR NOT NULL,
    continent VARCHAR,
    latitude DOUBLE,
    longitude DOUBLE,
    vessel_count_total INTEGER,
    industry_top1 VARCHAR,
    industry_top2 VARCHAR,
    industry_top3 VARCHAR
);

-- 3. FACT: Daily Port Vessel Activity & Trade Metrics
CREATE TABLE IF NOT EXISTS fact_port_daily (
    port_id VARCHAR NOT NULL,
    activity_date DATE NOT NULL,
    port_name VARCHAR NOT NULL,
    country VARCHAR NOT NULL,
    iso3 VARCHAR(3) NOT NULL,
    portcalls_container INTEGER DEFAULT 0,
    portcalls_dry_bulk INTEGER DEFAULT 0,
    portcalls_general_cargo INTEGER DEFAULT 0,
    portcalls_roro INTEGER DEFAULT 0,
    portcalls_tanker INTEGER DEFAULT 0,
    portcalls_cargo INTEGER DEFAULT 0,
    portcalls_total INTEGER NOT NULL,
    import_container DOUBLE DEFAULT 0,
    import_dry_bulk DOUBLE DEFAULT 0,
    import_general_cargo DOUBLE DEFAULT 0,
    import_roro DOUBLE DEFAULT 0,
    import_tanker DOUBLE DEFAULT 0,
    import_cargo DOUBLE DEFAULT 0,
    import_total DOUBLE DEFAULT 0,
    export_container DOUBLE DEFAULT 0,
    export_dry_bulk DOUBLE DEFAULT 0,
    export_general_cargo DOUBLE DEFAULT 0,
    export_roro DOUBLE DEFAULT 0,
    export_tanker DOUBLE DEFAULT 0,
    export_cargo DOUBLE DEFAULT 0,
    export_total DOUBLE DEFAULT 0,
    PRIMARY KEY (port_id, activity_date)
);

-- 4. FACT: Daily Chokepoint Transit Volumes
CREATE TABLE IF NOT EXISTS fact_chokepoints_daily (
    chokepoint_id VARCHAR NOT NULL,
    activity_date DATE NOT NULL,
    chokepoint_name VARCHAR NOT NULL,
    transit_container INTEGER DEFAULT 0,
    transit_dry_bulk INTEGER DEFAULT 0,
    transit_general_cargo INTEGER DEFAULT 0,
    transit_roro INTEGER DEFAULT 0,
    transit_tanker INTEGER DEFAULT 0,
    transit_cargo INTEGER DEFAULT 0,
    transit_total INTEGER NOT NULL,
    capacity_total DOUBLE DEFAULT 0,
    PRIMARY KEY (chokepoint_id, activity_date)
);

-- 5. FACT: Validated Disruption & Crisis Events
CREATE TABLE IF NOT EXISTS fact_disruption_events (
    event_id VARCHAR PRIMARY KEY,
    event_type VARCHAR NOT NULL,
    event_name VARCHAR NOT NULL,
    severity VARCHAR,
    date_start DATE NOT NULL,
    date_end DATE,
    affected_country VARCHAR,
    affected_ports VARCHAR,
    n_affected_ports INTEGER,
    affected_population VARCHAR,
    description TEXT
);

-- 6. AUDIT: Data Quality Audit Log
CREATE TABLE IF NOT EXISTS dq_audit_log (
    log_id INTEGER PRIMARY KEY,
    check_category VARCHAR NOT NULL,
    check_name VARCHAR NOT NULL,
    severity VARCHAR NOT NULL,
    port_id VARCHAR,
    affected_date VARCHAR,
    issue_type VARCHAR NOT NULL,
    details TEXT,
    record_count INTEGER DEFAULT 1,
    logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 7. FEATURE: Precomputed Rolling Baselines & Congestion Indices
CREATE TABLE IF NOT EXISTS feature_port_daily_metrics (
    port_id VARCHAR NOT NULL,
    activity_date DATE NOT NULL,
    portcalls_total INTEGER NOT NULL,
    portcalls_ma_7d DOUBLE,
    portcalls_ma_30d DOUBLE,
    portcalls_std_30d DOUBLE,
    portcalls_zscore_30d DOUBLE,
    volatility_30d DOUBLE,
    wow_growth_pct DOUBLE,
    congestion_index DOUBLE,
    is_active_disruption_window BOOLEAN DEFAULT FALSE,
    anomaly_category VARCHAR,
    PRIMARY KEY (port_id, activity_date)
);
