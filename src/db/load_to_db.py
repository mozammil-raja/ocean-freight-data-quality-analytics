"""
DuckDB Database Loader Module.
Initializes relational schemas and bulk loads cleaned interim datasets into shipment_analytics.db.
"""

import logging
import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from config.settings import (
    DB_PATH,
    INTERIM_DATA_DIR,
    RAW_DATA_DIR,
)
from src.validation.data_quality_report import DataQualityAuditor

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def init_and_load_db(db_path: Path = None) -> duckdb.DuckDBPyConnection:
    """
    Initialize relational schema and load all fact, dimension, and audit tables into DuckDB.
    """
    db_path = db_path or DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    logger.info(f"Connecting to DuckDB analytical database at {db_path}...")

    con = duckdb.connect(str(db_path))

    # 1. Execute DDL Schema
    schema_sql_path = Path(__file__).resolve().parent / "schema.sql"
    logger.info(f"Executing DDL definitions from {schema_sql_path}...")
    ddl_statements = schema_sql_path.read_text(encoding="utf-8")
    con.execute(ddl_statements)

    # 2. Populate dim_ports (from portwatch_ports_meta.csv)
    ports_meta_path = RAW_DATA_DIR / "portwatch_ports_meta.csv"
    if ports_meta_path.exists():
        logger.info(f"Loading dim_ports from {ports_meta_path}...")
        df_ports_meta = pd.read_csv(ports_meta_path)
        con.execute("DELETE FROM dim_ports")
        con.register("temp_ports_meta", df_ports_meta)
        con.execute("""
            INSERT INTO dim_ports (
                port_id, port_name, country, iso3, continent, locode,
                latitude, longitude, vessel_count_total,
                industry_top1, industry_top2, industry_top3,
                share_country_maritime_import, share_country_maritime_export
            )
            SELECT 
                portid AS port_id,
                COALESCE(portname, 'Unknown') AS port_name,
                COALESCE(country, 'Unknown') AS country,
                COALESCE(ISO3, 'UNK') AS iso3,
                continent,
                LOCODE AS locode,
                CAST(lat AS DOUBLE) AS latitude,
                CAST(lon AS DOUBLE) AS longitude,
                CAST(vessel_count_total AS INTEGER) AS vessel_count_total,
                industry_top1,
                industry_top2,
                industry_top3,
                CAST(share_country_maritime_import AS DOUBLE) AS share_country_maritime_import,
                CAST(share_country_maritime_export AS DOUBLE) AS share_country_maritime_export
            FROM temp_ports_meta
            WHERE portid IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (PARTITION BY portid ORDER BY ObjectId) = 1
        """)
        port_count = con.execute("SELECT COUNT(*) FROM dim_ports").fetchone()[0]
        logger.info(f"dim_ports loaded with {port_count:,} records.")

    # 3. Populate dim_chokepoints (from portwatch_chokepoints_meta.csv)
    choke_meta_path = RAW_DATA_DIR / "portwatch_chokepoints_meta.csv"
    if choke_meta_path.exists():
        logger.info(f"Loading dim_chokepoints from {choke_meta_path}...")
        df_choke_meta = pd.read_csv(choke_meta_path)
        con.execute("DELETE FROM dim_chokepoints")
        con.register("temp_choke_meta", df_choke_meta)
        con.execute("""
            INSERT INTO dim_chokepoints (
                chokepoint_id, chokepoint_name, continent, latitude, longitude,
                vessel_count_total, industry_top1, industry_top2, industry_top3
            )
            SELECT 
                portid AS chokepoint_id,
                COALESCE(portname, 'Unknown') AS chokepoint_name,
                continent,
                CAST(lat AS DOUBLE) AS latitude,
                CAST(lon AS DOUBLE) AS longitude,
                CAST(vessel_count_total AS INTEGER) AS vessel_count_total,
                industry_top1,
                industry_top2,
                industry_top3
            FROM temp_choke_meta
            WHERE portid IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (PARTITION BY portid ORDER BY ObjectId) = 1
        """)
        choke_dim_count = con.execute("SELECT COUNT(*) FROM dim_chokepoints").fetchone()[0]
        logger.info(f"dim_chokepoints loaded with {choke_dim_count:,} records.")

    # 4. Populate fact_port_daily (from fused_dataset.parquet)
    fused_ports_path = INTERIM_DATA_DIR / "fused_dataset.parquet"
    if fused_ports_path.exists():
        logger.info(f"Loading fact_port_daily from {fused_ports_path}...")
        con.execute("DELETE FROM fact_port_daily")
        con.execute(f"""
            INSERT INTO fact_port_daily (
                port_id, activity_date, port_name, country, iso3,
                portcalls_container, portcalls_dry_bulk, portcalls_general_cargo,
                portcalls_roro, portcalls_tanker, portcalls_cargo, portcalls_total,
                import_container, import_dry_bulk, import_general_cargo,
                import_roro, import_tanker, import_cargo, import_total,
                export_container, export_dry_bulk, export_general_cargo,
                export_roro, export_tanker, export_cargo, export_total
            )
            SELECT 
                portid AS port_id,
                CAST(date AS DATE) AS activity_date,
                COALESCE(portname, 'Unknown') AS port_name,
                COALESCE(country, 'Unknown') AS country,
                COALESCE(ISO3, 'UNK') AS iso3,
                CAST(COALESCE(portcalls_container, 0) AS INTEGER) AS portcalls_container,
                CAST(COALESCE(portcalls_dry_bulk, 0) AS INTEGER) AS portcalls_dry_bulk,
                CAST(COALESCE(portcalls_general_cargo, 0) AS INTEGER) AS portcalls_general_cargo,
                CAST(COALESCE(portcalls_roro, 0) AS INTEGER) AS portcalls_roro,
                CAST(COALESCE(portcalls_tanker, 0) AS INTEGER) AS portcalls_tanker,
                CAST(COALESCE(portcalls_cargo, 0) AS INTEGER) AS portcalls_cargo,
                CAST(COALESCE(portcalls, 0) AS INTEGER) AS portcalls_total,
                CAST(COALESCE(import_container, 0) AS DOUBLE) AS import_container,
                CAST(COALESCE(import_dry_bulk, 0) AS DOUBLE) AS import_dry_bulk,
                CAST(COALESCE(import_general_cargo, 0) AS DOUBLE) AS import_general_cargo,
                CAST(COALESCE(import_roro, 0) AS DOUBLE) AS import_roro,
                CAST(COALESCE(import_tanker, 0) AS DOUBLE) AS import_tanker,
                CAST(COALESCE(import_cargo, 0) AS DOUBLE) AS import_cargo,
                CAST(COALESCE(import, 0) AS DOUBLE) AS import_total,
                CAST(COALESCE(export_container, 0) AS DOUBLE) AS export_container,
                CAST(COALESCE(export_dry_bulk, 0) AS DOUBLE) AS export_dry_bulk,
                CAST(COALESCE(export_general_cargo, 0) AS DOUBLE) AS export_general_cargo,
                CAST(COALESCE(export_roro, 0) AS DOUBLE) AS export_roro,
                CAST(COALESCE(export_tanker, 0) AS DOUBLE) AS export_tanker,
                CAST(COALESCE(export_cargo, 0) AS DOUBLE) AS export_cargo,
                CAST(COALESCE(export, 0) AS DOUBLE) AS export_total
            FROM read_parquet('{fused_ports_path.as_posix()}')
            QUALIFY ROW_NUMBER() OVER (PARTITION BY portid, date ORDER BY date) = 1
        """)
        fact_port_count = con.execute("SELECT COUNT(*) FROM fact_port_daily").fetchone()[0]
        logger.info(f"fact_port_daily loaded with {fact_port_count:,} records.")

    # 5. Populate fact_chokepoints_daily (from fused_chokepoints.parquet)
    fused_choke_path = INTERIM_DATA_DIR / "fused_chokepoints.parquet"
    if fused_choke_path.exists():
        logger.info(f"Loading fact_chokepoints_daily from {fused_choke_path}...")
        con.execute("DELETE FROM fact_chokepoints_daily")
        con.execute(f"""
            INSERT INTO fact_chokepoints_daily (
                chokepoint_id, activity_date, chokepoint_name,
                transit_container, transit_dry_bulk, transit_general_cargo,
                transit_roro, transit_tanker, transit_cargo, transit_total, capacity_total
            )
            SELECT 
                portid AS chokepoint_id,
                CAST(date AS DATE) AS activity_date,
                COALESCE(portname, 'Unknown') AS chokepoint_name,
                CAST(COALESCE(n_container, 0) AS INTEGER) AS transit_container,
                CAST(COALESCE(n_dry_bulk, 0) AS INTEGER) AS transit_dry_bulk,
                CAST(COALESCE(n_general_cargo, 0) AS INTEGER) AS transit_general_cargo,
                CAST(COALESCE(n_roro, 0) AS INTEGER) AS transit_roro,
                CAST(COALESCE(n_tanker, 0) AS INTEGER) AS transit_tanker,
                CAST(COALESCE(n_cargo, 0) AS INTEGER) AS transit_cargo,
                CAST(COALESCE(n_total, 0) AS INTEGER) AS transit_total,
                CAST(COALESCE(capacity, 0) AS DOUBLE) AS capacity_total
            FROM read_parquet('{fused_choke_path.as_posix()}')
            QUALIFY ROW_NUMBER() OVER (PARTITION BY portid, date ORDER BY date) = 1
        """)
        fact_choke_count = con.execute("SELECT COUNT(*) FROM fact_chokepoints_daily").fetchone()[0]
        logger.info(f"fact_chokepoints_daily loaded with {fact_choke_count:,} records.")

    # 6. Populate fact_disruption_events (from fused_disruptions.parquet)
    fused_disrupt_path = INTERIM_DATA_DIR / "fused_disruptions.parquet"
    if fused_disrupt_path.exists():
        logger.info(f"Loading fact_disruption_events from {fused_disrupt_path}...")
        con.execute("DELETE FROM fact_disruption_events")
        con.execute(f"""
            INSERT INTO fact_disruption_events (
                event_id, event_type, event_name, severity,
                date_start, date_end, affected_country, affected_ports,
                n_affected_ports, affected_population, description
            )
            SELECT 
                CAST(eventid AS VARCHAR) AS event_id,
                COALESCE(eventtype, 'Disruption') AS event_type,
                COALESCE(eventname, htmlname, 'Event') AS event_name,
                COALESCE(alertlevel, 'MEDIUM') AS severity,
                CAST(fromdate AS DATE) AS date_start,
                CAST(todate AS DATE) AS date_end,
                country AS affected_country,
                affectedports AS affected_ports,
                CAST(COALESCE(n_affectedports, 1) AS INTEGER) AS n_affected_ports,
                affectedpopulation AS affected_population,
                htmldescription AS description
            FROM read_parquet('{fused_disrupt_path.as_posix()}')
            WHERE eventid IS NOT NULL AND fromdate IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (PARTITION BY eventid ORDER BY fromdate) = 1
        """)
        disrupt_count = con.execute("SELECT COUNT(*) FROM fact_disruption_events").fetchone()[0]
        logger.info(f"fact_disruption_events loaded with {disrupt_count:,} records.")

    # 7. Populate dq_audit_log
    logger.info("Executing Data Quality Audit and populating dq_audit_log...")
    auditor = DataQualityAuditor()
    audit_df, _ = auditor.run_full_audit()
    if not audit_df.empty:
        audit_df["log_id"] = range(1, len(audit_df) + 1)
        con.execute("DELETE FROM dq_audit_log")
        con.register("temp_audit_df", audit_df)
        con.execute("""
            INSERT INTO dq_audit_log (log_id, check_category, check_name, severity, port_id, affected_date, issue_type, details, record_count)
            SELECT 
                log_id,
                check_category,
                check_name,
                severity,
                port_id,
                affected_date,
                issue_type,
                details,
                record_count
            FROM temp_audit_df
        """)
        log_count = con.execute("SELECT COUNT(*) FROM dq_audit_log").fetchone()[0]
        logger.info(f"dq_audit_log populated with {log_count:,} entries.")

    logger.info("All tables successfully initialized and loaded into DuckDB!")
    return con


if __name__ == "__main__":
    init_and_load_db()
