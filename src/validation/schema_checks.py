"""
Schema & Data Integrity Validation Module.
Enforces type constraints, foreign key linkage, date integrity, and metric range assertions.
"""

import logging
from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd
import numpy as np

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

MANDATORY_DAILY_COLUMNS = [
    "date", "portid", "portname", "ISO3",
    "portcalls", "import", "export"
]

METRIC_COLUMNS = [
    "portcalls_container", "portcalls_dry_bulk", "portcalls_general_cargo",
    "portcalls_roro", "portcalls_tanker", "portcalls_cargo", "portcalls",
    "import_container", "import_dry_bulk", "import_general_cargo",
    "import_roro", "import_tanker", "import_cargo", "import",
    "export_container", "export_dry_bulk", "export_general_cargo",
    "export_roro", "export_tanker", "export_cargo", "export"
]


class SchemaValidator:
    def __init__(self, ports_meta_df: pd.DataFrame = None):
        self.ports_meta_df = ports_meta_df
        self.valid_port_ids = (
            set(ports_meta_df["portid"].unique()) if ports_meta_df is not None and "portid" in ports_meta_df.columns else set()
        )

    def validate_schema(self, df: pd.DataFrame) -> Tuple[bool, List[Dict]]:
        """
        Execute full schema validation suite on the daily dataset.
        Returns (is_valid: bool, issues: List[Dict]).
        """
        issues = []

        # 1. Check mandatory columns presence
        missing_cols = [c for c in MANDATORY_DAILY_COLUMNS if c not in df.columns]
        if missing_cols:
            issues.append({
                "check_name": "MANDATORY_COLUMNS_CHECK",
                "severity": "CRITICAL",
                "issue_type": "MISSING_COLUMNS",
                "details": f"Missing required columns: {missing_cols}",
                "affected_count": len(missing_cols),
                "record_count": len(missing_cols)
            })

        # 2. Check for null values in primary keys (date, portid)
        for pk_col in ["date", "portid"]:
            if pk_col in df.columns:
                null_count = int(df[pk_col].isna().sum())
                if null_count > 0:
                    issues.append({
                        "check_name": "PRIMARY_KEY_NULL_CHECK",
                        "severity": "CRITICAL",
                        "issue_type": "NULL_KEY",
                        "details": f"Column '{pk_col}' has {null_count} null values.",
                        "affected_count": null_count,
                        "record_count": null_count
                    })

        # 3. Check date parsing & format (ISO-8601 YYYY-MM-DD)
        if "date" in df.columns:
            date_series = pd.to_datetime(df["date"], errors="coerce")
            invalid_dates = int(date_series.isna().sum() - df["date"].isna().sum())
            if invalid_dates > 0:
                issues.append({
                    "check_name": "DATE_FORMAT_CHECK",
                    "severity": "CRITICAL",
                    "issue_type": "INVALID_DATE_FORMAT",
                    "details": f"Found {invalid_dates} unparseable date values.",
                    "affected_count": invalid_dates,
                    "record_count": invalid_dates
                })

        # 4. Check ISO3 country code format
        if "ISO3" in df.columns:
            invalid_iso = df["ISO3"].dropna().astype(str).str.len() != 3
            invalid_iso_count = int(invalid_iso.sum())
            if invalid_iso_count > 0:
                issues.append({
                    "check_name": "ISO3_FORMAT_CHECK",
                    "severity": "WARNING",
                    "issue_type": "INVALID_ISO3",
                    "details": f"Found {invalid_iso_count} rows with invalid ISO3 length.",
                    "affected_count": invalid_iso_count,
                    "record_count": invalid_iso_count
                })

        # 5. Non-negative value assertion on vessel counts and volumes
        for col in METRIC_COLUMNS:
            if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
                neg_count = int((df[col] < 0).sum())
                if neg_count > 0:
                    issues.append({
                        "check_name": "NON_NEGATIVE_METRIC_CHECK",
                        "severity": "HIGH",
                        "issue_type": "NEGATIVE_VALUES",
                        "details": f"Column '{col}' has {neg_count} negative entries.",
                        "affected_count": neg_count,
                        "record_count": neg_count
                    })

        # 6. Foreign key linkage vs master port index
        if "portid" in df.columns and self.valid_port_ids:
            incoming_ports = set(df["portid"].dropna().unique())
            unmatched_ports = incoming_ports - self.valid_port_ids
            if unmatched_ports:
                issues.append({
                    "check_name": "FOREIGN_KEY_PORTID_CHECK",
                    "severity": "WARNING",
                    "issue_type": "UNMATCHED_PORT_ID",
                    "details": f"Found {len(unmatched_ports)} port IDs not present in master ports index.",
                    "affected_count": len(unmatched_ports),
                    "record_count": len(unmatched_ports)
                })

        is_valid = len([i for i in issues if i["severity"] == "CRITICAL"]) == 0
        return is_valid, issues

    def validate_all_raw_files(self, raw_data_dir: Path) -> List[Dict]:
        """Validate all raw CSV files in the target data directory."""
        all_issues = []
        ports_path = raw_data_dir / "portwatch_daily.csv"
        meta_path = raw_data_dir / "portwatch_ports_meta.csv"

        if meta_path.exists() and not self.valid_port_ids:
            df_m = pd.read_csv(meta_path)
            if "portid" in df_m.columns:
                self.valid_port_ids = set(df_m["portid"].dropna().unique())

        if ports_path.exists():
            df_p = pd.read_csv(ports_path)
            _, issues = self.validate_schema(df_p)
            all_issues.extend(issues)

        return all_issues


if __name__ == "__main__":
    import os
    ports_path = Path("data/raw/portwatch_daily.csv")
    meta_path = Path("data/raw/portwatch_ports_meta.csv")

    if ports_path.exists() and meta_path.exists():
        df_p = pd.read_csv(ports_path)
        df_m = pd.read_csv(meta_path)
        validator = SchemaValidator(df_m)
        valid, report = validator.validate_schema(df_p)
        print(f"Schema Valid: {valid}")
        print("Issues found:")
        for issue in report:
            print(" -", issue)
