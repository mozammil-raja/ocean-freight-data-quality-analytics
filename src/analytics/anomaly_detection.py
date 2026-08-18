"""
Statistical Anomaly Detection & Disruption Correlation Engine.
Calculates rolling Z-scores, IQR bounds, and exports structured anomaly insights.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional
import duckdb
import numpy as np
import pandas as pd

import sys
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from config.settings import DB_PATH, DQ_SETTINGS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


class AnomalyDetectionEngine:
    def __init__(self, db_path: Path = None):
        self.db_path = db_path or DB_PATH

    def get_flagged_anomalies(self, port_id: Optional[str] = None) -> pd.DataFrame:
        """Fetch all classified anomalous days with disruption context."""
        con = duckdb.connect(str(self.db_path), read_only=True)
        try:
            where_clause = "WHERE f.anomaly_category != 'NORMAL'"
            params = []
            if port_id:
                where_clause += " AND f.port_id = ?"
                params.append(port_id)

            query = f"""
                SELECT 
                    f.activity_date,
                    f.port_id,
                    p.port_name,
                    p.country,
                    f.portcalls_total,
                    f.portcalls_ma_30d,
                    f.portcalls_zscore_30d,
                    f.congestion_index,
                    f.anomaly_category,
                    f.is_active_disruption_window
                FROM feature_port_daily_metrics f
                JOIN dim_ports p ON f.port_id = p.port_id
                {where_clause}
                ORDER BY f.activity_date DESC, ABS(f.portcalls_zscore_30d) DESC
            """
            return con.execute(query, params).df() if params else con.execute(query).df()
        finally:
            con.close()

    def get_corridor_disruption_metrics(self) -> pd.DataFrame:
        """Compute aggregated disruption metrics grouped by country corridor."""
        con = duckdb.connect(str(self.db_path), read_only=True)
        try:
            query = """
                SELECT 
                    p.country,
                    p.iso3,
                    COUNT(DISTINCT p.port_id) AS monitored_ports_count,
                    COUNT(CASE WHEN f.anomaly_category = 'CONGESTION_SURGE' THEN 1 END) AS total_congestion_surges,
                    COUNT(CASE WHEN f.anomaly_category = 'VERIFIED_DISRUPTION' THEN 1 END) AS total_verified_disruptions,
                    COUNT(CASE WHEN f.anomaly_category = 'SENSOR_OUTAGE' THEN 1 END) AS total_sensor_outages,
                    ROUND(AVG(f.volatility_30d), 3) AS avg_trade_volatility
                FROM feature_port_daily_metrics f
                JOIN dim_ports p ON f.port_id = p.port_id
                GROUP BY p.country, p.iso3
                ORDER BY total_congestion_surges DESC
            """
            return con.execute(query).df()
        finally:
            con.close()


if __name__ == "__main__":
    engine = AnomalyDetectionEngine()
    print("--- Flagged Anomalies Sample ---")
    anomalies_df = engine.get_flagged_anomalies()
    print(anomalies_df.head(10).to_string(index=False))

    print("\n--- Corridor Disruption Metrics ---")
    corridor_df = engine.get_corridor_disruption_metrics()
    print(corridor_df.to_string(index=False))
