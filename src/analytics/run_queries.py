"""
SQL Analytics Query Runner.
Executes version-controlled .sql analytics files against shipment_analytics.db.
"""

import logging
from pathlib import Path
from typing import Dict, Optional
import duckdb
import pandas as pd

import sys
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from config.settings import DB_PATH

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

QUERIES_DIR = Path(__file__).resolve().parent / "queries"


class AnalyticsQueryRunner:
    def __init__(self, db_path: Path = None):
        self.db_path = db_path or DB_PATH

    def get_connection(self) -> duckdb.DuckDBPyConnection:
        """Create read-only connection to DuckDB."""
        return duckdb.connect(str(self.db_path), read_only=True)

    def run_query_file(self, query_filename: str) -> pd.DataFrame:
        """
        Load and execute a named .sql file from src/analytics/queries/.
        """
        query_path = QUERIES_DIR / query_filename
        if not query_path.exists():
            raise FileNotFoundError(f"Query file '{query_filename}' not found in {QUERIES_DIR}")

        sql_text = query_path.read_text(encoding="utf-8")
        con = self.get_connection()
        try:
            logger.info(f"Executing query '{query_filename}'...")
            df = con.execute(sql_text).df()
            logger.info(f"Query '{query_filename}' returned {len(df):,} rows.")
            return df
        finally:
            con.close()

    def get_port_time_series(self, port_id: str) -> pd.DataFrame:
        """Fetch full chronological daily metrics and features for a specific port."""
        con = self.get_connection()
        try:
            query = """
                SELECT 
                    f.activity_date,
                    f.port_id,
                    p.port_name,
                    p.country,
                    f.portcalls_total,
                    f.portcalls_ma_7d,
                    f.portcalls_ma_30d,
                    f.portcalls_zscore_30d,
                    f.volatility_30d,
                    f.congestion_index,
                    f.is_active_disruption_window,
                    f.anomaly_category,
                    p.latitude,
                    p.longitude
                FROM feature_port_daily_metrics f
                JOIN dim_ports p ON f.port_id = p.port_id
                WHERE f.port_id = ?
                ORDER BY f.activity_date ASC
            """
            return con.execute(query, [port_id]).df()
        finally:
            con.close()

    def get_chokepoint_time_series(self, chokepoint_id: str) -> pd.DataFrame:
        """Fetch daily transit time-series for a specific chokepoint."""
        con = self.get_connection()
        try:
            query = """
                SELECT 
                    activity_date,
                    chokepoint_id,
                    chokepoint_name,
                    transit_container,
                    transit_tanker,
                    transit_dry_bulk,
                    transit_total,
                    capacity_total
                FROM fact_chokepoints_daily
                WHERE chokepoint_id = ?
                ORDER BY activity_date ASC
            """
            return con.execute(query, [chokepoint_id]).df()
        finally:
            con.close()


if __name__ == "__main__":
    runner = AnalyticsQueryRunner()
    print("\n--- Testing port_disruption_summary.sql ---")
    summary_df = runner.run_query_file("port_disruption_summary.sql")
    print(summary_df.head(10).to_string(index=False))

    print("\n--- Testing chokepoint_transit_impact.sql ---")
    choke_df = runner.run_query_file("chokepoint_transit_impact.sql")
    print(choke_df.head(5).to_string(index=False))
