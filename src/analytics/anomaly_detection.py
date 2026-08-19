"""
Statistical Anomaly Detection & Disruption Correlation Engine.
Calculates rolling Z-scores, real rolling IQR outlier bounds, and exports structured anomaly insights.
"""

import logging
import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from config.settings import DB_PATH, DQ_SETTINGS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


class AnomalyDetectionEngine:
    def __init__(self, db_path: Path = None):
        self.db_path = db_path or DB_PATH

    def get_flagged_anomalies(self, port_id: str | None = None) -> pd.DataFrame:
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

    def get_iqr_outliers(self, port_id: str | None = None, iqr_multiplier: float = None) -> pd.DataFrame:
        """
        Compute genuine Interquartile Range (IQR) bounds on rolling 30-day prior observations
        using real rolling quartiles (Q25 / Q75), and flag observations exceeding the bounds.

        This implements the statistical IQR method rather than a normal approximation:
          IQR = Q75(prior 30d) - Q25(prior 30d)
          Lower = Q25 - k * IQR
          Upper = Q75 + k * IQR
        """
        multiplier = iqr_multiplier or DQ_SETTINGS.get("iqr_multiplier", 1.5)
        con = duckdb.connect(str(self.db_path), read_only=True)
        try:
            where_clause = ""
            params = []
            if port_id:
                where_clause = "WHERE f.port_id = ?"
                params.append(port_id)

            # DuckDB SQL computing real rolling 30-day quartiles per port from fact_port_daily.
            # Uses ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING (leakage-free).
            query = f"""
                WITH base AS (
                    SELECT 
                        f.port_id,
                        f.activity_date,
                        p.port_name,
                        p.country,
                        f.portcalls_total,
                        f.portcalls_ma_30d,
                        f.portcalls_std_30d,
                        -- Real 30-day rolling Q1/Q3 computed over PRIOR rows only
                        quantile_cont(f.portcalls_total, 0.25) OVER (
                            PARTITION BY f.port_id
                            ORDER BY f.activity_date
                            ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
                        ) AS q25_raw,
                        quantile_cont(f.portcalls_total, 0.75) OVER (
                            PARTITION BY f.port_id
                            ORDER BY f.activity_date
                            ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
                        ) AS q75_raw
                    FROM feature_port_daily_metrics f
                    JOIN dim_ports p ON f.port_id = p.port_id
                    {where_clause}
                )
                SELECT 
                    port_id,
                    activity_date,
                    port_name,
                    country,
                    portcalls_total,
                    portcalls_ma_30d,
                    ROUND(COALESCE(q25_raw, portcalls_ma_30d), 2) AS iqr_lower_proxy,
                    ROUND(COALESCE(q75_raw, portcalls_ma_30d), 2) AS iqr_upper_proxy,
                    CASE 
                        WHEN portcalls_total < (COALESCE(q25_raw, portcalls_ma_30d) - ({multiplier} * (COALESCE(q75_raw, portcalls_ma_30d) - COALESCE(q25_raw, portcalls_ma_30d))))
                        THEN 'IQR_LOWER_DROP'
                        WHEN portcalls_total > (COALESCE(q75_raw, portcalls_ma_30d) + ({multiplier} * (COALESCE(q75_raw, portcalls_ma_30d) - COALESCE(q25_raw, portcalls_ma_30d))))
                        THEN 'IQR_UPPER_SURGE'
                        ELSE 'IQR_NORMAL'
                    END AS iqr_outlier_status
                FROM base
                ORDER BY activity_date DESC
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

    print("\n--- IQR Outliers Sample ---")
    iqr_df = engine.get_iqr_outliers()
    print(iqr_df.head(10).to_string(index=False))

    print("\n--- Corridor Disruption Metrics ---")
    corridor_df = engine.get_corridor_disruption_metrics()
    print(corridor_df.to_string(index=False))
