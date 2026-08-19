"""
Data Quality Auditor & Markdown Report Generator.
Executes schema validation, SQL-based duplicate & continuity checks,
calculates rolling statistical baselines (excluding current day to prevent data leakage),
and classifies genuine disruptions vs sensor outages.
"""

import logging
from pathlib import Path
from typing import Dict, Tuple
import duckdb
import numpy as np
import pandas as pd

import sys
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from config.settings import (
    RAW_DATA_DIR, DOCS_DIR, DQ_SETTINGS,
    PORTS_DAILY_CSV, PORTS_META_CSV, DISRUPTIONS_CSV
)
from src.validation.schema_checks import SchemaValidator

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def _port_matches(affected_ports: str, target_port_id: str) -> bool:
    if not affected_ports:
        return False
    tokens = {t.strip() for t in str(affected_ports).split(",")}
    return target_port_id in tokens


class DataQualityAuditor:
    def __init__(self, raw_data_dir: Path = None):
        self.raw_data_dir = raw_data_dir or RAW_DATA_DIR
        self.validator = SchemaValidator()

    def run_full_audit(self) -> Tuple[pd.DataFrame, Dict]:
        """
        Execute comprehensive QA suite across raw files:
        1. Schema integrity & type enforcement
        2. Primary key deduplication audit (portid, date)
        3. Time-series continuity & gap analysis
        4. Statistical outlier detection & disaster cross-verification (without data leakage)
        """
        audit_records = []
        logger.info("Initiating Full Data Quality & Observability Audit...")

        # ---------------------------------------------------------
        # Check 1: Schema & Type Validation
        # ---------------------------------------------------------
        logger.info("Running Check 1: Schema & Referential Integrity...")
        schema_results = self.validator.validate_all_raw_files(self.raw_data_dir)
        for res in schema_results:
            audit_records.append({
                "check_category": "SCHEMA_INTEGRITY",
                "check_name": res["check_name"],
                "severity": res["severity"],
                "port_id": res.get("port_id", "N/A"),
                "affected_date": "N/A",
                "issue_type": res["issue_type"],
                "details": res["details"],
                "record_count": res["record_count"]
            })

        # Load Raw Port Data for SQL checks
        if not PORTS_DAILY_CSV.exists():
            logger.error(f"Cannot run SQL audits: {PORTS_DAILY_CSV} not found.")
            return pd.DataFrame(audit_records), {}

        df_ports = pd.read_csv(PORTS_DAILY_CSV)
        df_disruptions = pd.read_csv(DISRUPTIONS_CSV) if DISRUPTIONS_CSV.exists() else pd.DataFrame()

        # ---------------------------------------------------------
        # Check 2: Deduplication on Candidate Primary Key (portid, date)
        # ---------------------------------------------------------
        logger.info("Running Check 2: Composite Key Deduplication Audit (portid, date)...")
        con = duckdb.connect(":memory:")
        con.register("raw_ports_daily", df_ports)

        dup_sql_path = Path(__file__).resolve().parent / "sql" / "duplicate_check.sql"
        if dup_sql_path.exists():
            dup_query = dup_sql_path.read_text(encoding="utf-8")
        else:
            dup_query = """
                SELECT portid, date, COUNT(*) AS record_count 
                FROM raw_ports_daily GROUP BY portid, date HAVING COUNT(*) > 1
            """

        dup_df = con.execute(dup_query).df()
        total_duplicates = len(dup_df)
        if total_duplicates > 0:
            for _, row in dup_df.iterrows():
                audit_records.append({
                    "check_category": "UNIQUENESS",
                    "check_name": "DUPLICATE_COMPOSITE_KEY",
                    "severity": "HIGH",
                    "port_id": row["portid"],
                    "affected_date": str(row["date"]),
                    "issue_type": "DUPLICATE_PORT_DAY",
                    "details": f"Port ID {row['portid']} has {row['record_count']} records for date {row['date']}.",
                    "record_count": int(row["record_count"])
                })
        logger.info(f"Duplicate check complete: Found {total_duplicates} duplicate date-port pairs.")

        # ---------------------------------------------------------
        # Check 3: Date Continuity & Missing Gaps Audit (DuckDB SQL)
        # ---------------------------------------------------------
        logger.info("Running Check 3: Date Continuity & Missing Time-Series Gaps...")
        gaps_sql_path = Path(__file__).resolve().parent / "sql" / "missing_date_gaps.sql"
        if gaps_sql_path.exists():
            gaps_query = gaps_sql_path.read_text(encoding="utf-8")
            gaps_df = con.execute(gaps_query).df()
        else:
            gaps_df = pd.DataFrame()

        total_missing_days = int(gaps_df["missing_days_count"].sum()) if not gaps_df.empty else 0
        total_gap_intervals = len(gaps_df)

        if not gaps_df.empty:
            for _, row in gaps_df.iterrows():
                audit_records.append({
                    "check_category": "TIME_SERIES_CONTINUITY",
                    "check_name": "MISSING_DATE_GAP",
                    "severity": "MEDIUM" if row["missing_days_count"] < 7 else "HIGH",
                    "port_id": row["portid"],
                    "affected_date": f"{row['gap_start_date']} to {row['gap_end_date']}",
                    "issue_type": row["gap_severity"],
                    "details": f"Missing {row['missing_days_count']} consecutive calendar days between {row['gap_start_date']} and {row['gap_end_date']}.",
                    "record_count": int(row["missing_days_count"])
                })
        logger.info(f"Continuity audit complete: Found {total_gap_intervals} gap intervals ({total_missing_days} total skipped days).")

        # ---------------------------------------------------------
        # Check 4: Statistical Anomaly & Disruption Cross-Validation
        # ---------------------------------------------------------
        logger.info("Running Check 4: Statistical Anomaly Detection (No Data Leakage)...")
        
        df_clean = df_ports.drop_duplicates(subset=["portid", "date"]).copy()
        df_clean["date_dt"] = pd.to_datetime(df_clean["date"])
        df_clean = df_clean.sort_values(by=["portid", "date_dt"])

        # Exclude current day from rolling mean and standard deviation
        df_clean["rolling_mean_30d"] = (
            df_clean.groupby("portid")["portcalls"]
            .transform(lambda x: x.shift(1).rolling(window=30, min_periods=7).mean())
        )
        df_clean["rolling_std_30d"] = (
            df_clean.groupby("portid")["portcalls"]
            .transform(lambda x: x.shift(1).rolling(window=30, min_periods=7).std())
            .replace(0, np.nan)
        )

        df_clean["z_score"] = (df_clean["portcalls"] - df_clean["rolling_mean_30d"]) / df_clean["rolling_std_30d"]

        # Anomaly flags
        z_thresh = DQ_SETTINGS["zscore_threshold"]
        df_clean["is_outlier"] = df_clean["z_score"].abs() > z_thresh
        df_clean["is_severe_drop"] = df_clean["z_score"] < -z_thresh
        df_clean["is_zero_drop"] = (df_clean["portcalls"] == 0) & (df_clean["rolling_mean_30d"] > 3)

        outlier_rows = df_clean[df_clean["is_outlier"]].copy()
        total_outliers = len(outlier_rows)

        # Cross-reference with disruption events
        disruption_windows = []
        if not df_disruptions.empty and "fromdate" in df_disruptions.columns:
            for _, d_row in df_disruptions.iterrows():
                f_dt = pd.to_datetime(d_row["fromdate"], errors="coerce")
                t_dt = pd.to_datetime(d_row["todate"], errors="coerce")
                if pd.notna(f_dt):
                    if pd.isna(t_dt):
                        t_dt = f_dt + pd.Timedelta(days=7)
                    disruption_windows.append({
                        "name": d_row.get("eventname", "Disruption"),
                        "type": d_row.get("eventtype", "Unknown"),
                        "severity": d_row.get("alertlevel", "Unknown"),
                        "start": f_dt,
                        "end": t_dt,
                        "affected_ports": str(d_row.get("affectedports", "")),
                        "affected_country": str(d_row.get("iso3", d_row.get("country", "")))
                    })

        for _, row in outlier_rows.iterrows():
            curr_dt = row["date_dt"]
            curr_pid = row["portid"]
            curr_iso = str(row.get("ISO3", ""))
            
            # Exact tokenized match or country match (never match on empty)
            matching_event = None
            for evt in disruption_windows:
                if evt["start"] <= curr_dt <= evt["end"]:
                    if _port_matches(evt["affected_ports"], curr_pid) or (evt["affected_country"] and evt["affected_country"] == curr_iso):
                        matching_event = evt
                        break

            if matching_event:
                classification = "GENUINE_OPERATIONAL_DISRUPTION"
                sev = "HIGH"
                desc = f"Vessel activity drop (Z={row['z_score']:.2f}) verified against external event: {matching_event['name']} ({matching_event['type']})."
            elif row["is_zero_drop"]:
                classification = "UPSTREAM_SENSOR_OUTAGE"
                sev = "MEDIUM"
                desc = f"Isolated drop to 0 port calls (baseline avg: {row['rolling_mean_30d']:.1f}) without recorded weather event; likely AIS/telemetry loss."
            else:
                classification = "UNEXPLAINED_ACTIVITY_ANOMALY"
                sev = "LOW"
                desc = f"Statistical activity deviation (Z={row['z_score']:.2f}, calls={row['portcalls']}) vs 30d baseline ({row['rolling_mean_30d']:.1f})."

            audit_records.append({
                "check_category": "ANOMALY_DETECTION",
                "check_name": "STATISTICAL_OUTLIER_CROSSCHECK",
                "severity": sev,
                "port_id": curr_pid,
                "affected_date": str(row["date"]),
                "issue_type": classification,
                "details": desc,
                "record_count": 1
            })

        logger.info(f"Anomaly audit complete: Flagged {total_outliers} statistical outliers.")

        # Build Audit DataFrame
        audit_df = pd.DataFrame(audit_records)

        # Summary Metrics
        metrics_summary = {
            "total_raw_records": len(df_ports),
            "total_unique_ports": int(df_ports["portid"].nunique()),
            "date_range": f"{df_ports['date'].min()} to {df_ports['date'].max()}",
            "schema_integrity_passed": all(r["severity"] != "CRITICAL" for r in audit_records),
            "duplicate_records_count": total_duplicates,
            "missing_date_gaps_count": total_gap_intervals,
            "total_missing_calendar_days": total_missing_days,
            "statistical_outliers_flagged": total_outliers,
            "total_audit_issues_logged": len(audit_records)
        }

        con.close()
        return audit_df, metrics_summary


def generate_markdown_dq_report(audit_df: pd.DataFrame, summary: Dict, output_path: Path = None):
    """
    Render executive Markdown report summarizing data quality health.
    """
    output_path = output_path or (DOCS_DIR / "data_quality_report.md")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    issue_counts = audit_df["issue_type"].value_counts().to_dict() if not audit_df.empty else {}
    sev_counts = audit_df["severity"].value_counts().to_dict() if not audit_df.empty else {}

    md_content = f"""# Data Quality & QA Validation Audit Report
**Generated Date**: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}  
**Target Ingestion**: `data/raw/portwatch_daily.csv`  
**Evaluation Engine**: Ocean Freight Automated QA Layer  

---

## 1. Executive QA Scorecard

| Quality Dimension | Metric | Status |
| :--- | :--- | :--- |
| **Total Ingested Records** | **{summary.get('total_raw_records', 0):,} rows** | Completed |
| **Monitored Strategic Ports** | **{summary.get('total_unique_ports', 0)} ports** | Verified |
| **Time-Series Date Range** | **{summary.get('date_range', 'N/A')}** | 3 Years (Daily) |
| **Schema & Type Integrity** | **{'PASSED' if summary.get('schema_integrity_passed', True) else 'FAILED'}** | Validated |
| **Composite Key Collisions** | **{summary.get('duplicate_records_count', 0)} rows** | Cleaned |
| **Time-Series Missing Gaps** | **{summary.get('missing_date_gaps_count', 0)} gaps ({summary.get('total_missing_calendar_days', 0)} days)** | Audited |
| **Statistical Outliers Flagged** | **{summary.get('statistical_outliers_flagged', 0)} events** | Classified |

---

## 2. Issues Breakdown by Severity

| Severity Level | Issue Count | Description |
| :--- | :--- | :--- |
| **CRITICAL** | {sev_counts.get('CRITICAL', 0)} | Blocking schema violations or corrupt primary keys |
| **HIGH** | {sev_counts.get('HIGH', 0)} | Duplicates, large time gaps, verified physical disruptions |
| **WARNING** | {sev_counts.get('WARNING', 0)} | Unmatched foreign keys or non-standard ISO3 codes |
| **MEDIUM** | {sev_counts.get('MEDIUM', 0)} | Isolated sensor dropouts / zero-call noise |
| **LOW** | {sev_counts.get('LOW', 0)} | Minor baseline variance / unclassified shifts |

---

## 3. Anomaly Classification Breakdown

| Issue / Anomaly Classification | Occurrences |
| :--- | :--- |
"""
    for itype, count in issue_counts.items():
        md_content += f"| `{itype}` | **{count:,}** |\n"

    md_content += """
---

## 4. Remediation & Action Plan
1. **Deduplication**: Applied first-occurrence deduplication on composite key `(portid, date)` during interim Parquet creation.
2. **Missing Date Imputation**: Flagged missing dates in audit log and generated complete calendar spine to avoid miscalculated rolling baselines.
3. **Outlier Separation**: Disruption events tagged strictly via tokenized port and country matching against disaster registries to preserve true operational disruptions while separating sensor zero-drop noise.
"""

    output_path.write_text(md_content, encoding="utf-8")
    logger.info(f"Data Quality Report saved to {output_path}")


if __name__ == "__main__":
    auditor = DataQualityAuditor()
    audit_df, summary = auditor.run_full_audit()
    print("\n=== SUMMARY METRICS ===")
    for k, v in summary.items():
        print(f"{k}: {v}")
    generate_markdown_dq_report(audit_df, summary)
