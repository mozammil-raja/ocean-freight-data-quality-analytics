"""
Feature Engineering Engine.
Computes rolling baselines (with statistical leakage prevention), traffic activity deviation indices,
week-over-week volatility, rolling IQR outlier bounds, and strict disruption window overlaps
using high-performance DuckDB SQL window functions.
"""

import logging
from pathlib import Path
import duckdb
import pandas as pd

import sys
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from config.settings import DB_PATH, DQ_SETTINGS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def compute_and_load_features(db_path: Path = None) -> pd.DataFrame:
    """
    Execute DuckDB SQL window functions to build feature_port_daily_metrics table.
    Ensures mathematical rigor: excludes current day from rolling baseline to prevent statistical leakage,
    and applies strict tokenized disruption matching to eliminate global false positives.
    """
    db_path = db_path or DB_PATH
    logger.info(f"Connecting to DuckDB at {db_path} for feature engineering...")
    con = duckdb.connect(str(db_path))

    feature_query = """
    WITH base_metrics AS (
        SELECT 
            port_id,
            activity_date,
            port_name,
            country,
            iso3,
            portcalls_total,
            import_total,
            export_total,
            -- 7-Day Rolling Moving Average (excluding current day to prevent data leakage)
            AVG(portcalls_total) OVER (
                PARTITION BY port_id 
                ORDER BY activity_date 
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) AS portcalls_ma_7d,
            -- 30-Day Rolling Moving Average (excluding current day to prevent data leakage)
            AVG(portcalls_total) OVER (
                PARTITION BY port_id 
                ORDER BY activity_date 
                ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
            ) AS portcalls_ma_30d,
            -- 30-Day Rolling Standard Deviation (excluding current day)
            STDDEV(portcalls_total) OVER (
                PARTITION BY port_id 
                ORDER BY activity_date 
                ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
            ) AS portcalls_std_30d,
            -- 7-Day Lag for Week-over-Week Calculation
            LAG(portcalls_total, 7) OVER (
                PARTITION BY port_id 
                ORDER BY activity_date
            ) AS portcalls_lag_7d
        FROM fact_port_daily
    ),
    calculated_features AS (
        SELECT 
            b.*,
            -- 30-Day Rolling Z-Score
            CASE 
                WHEN portcalls_std_30d IS NOT NULL AND portcalls_std_30d > 0 
                THEN (portcalls_total - portcalls_ma_30d) / portcalls_std_30d 
                ELSE 0.0 
            END AS portcalls_zscore_30d,
            -- 30-Day Rolling Volatility (Coefficient of Variation)
            CASE 
                WHEN portcalls_ma_30d > 0 AND portcalls_std_30d IS NOT NULL 
                THEN portcalls_std_30d / portcalls_ma_30d 
                ELSE 0.0 
            END AS volatility_30d,
            -- Week-over-Week Growth Rate (%)
            CASE 
                WHEN portcalls_lag_7d IS NOT NULL AND portcalls_lag_7d > 0 
                THEN ((portcalls_total - portcalls_lag_7d) / CAST(portcalls_lag_7d AS DOUBLE)) * 100.0 
                ELSE 0.0 
            END AS wow_growth_pct,
            -- Port Traffic Activity Deviation (%) vs 30d Baseline (Traffic Pressure Proxy)
            CASE 
                WHEN portcalls_ma_30d > 0 
                THEN ((portcalls_total - portcalls_ma_30d) / portcalls_ma_30d) * 100.0 
                ELSE 0.0 
            END AS congestion_index
        FROM base_metrics b
    ),
    disruption_overlap AS (
        SELECT 
            c.*,
            -- Strict Disruption Window Matching: Exact token match or Country match (NEVER match on NULL)
            CASE 
                WHEN EXISTS (
                    SELECT 1 
                    FROM fact_disruption_events d
                    WHERE c.activity_date BETWEEN d.date_start AND COALESCE(d.date_end, d.date_start + INTERVAL 7 DAYS)
                      AND (
                          (d.affected_ports IS NOT NULL AND d.affected_ports != '' AND (
                              list_contains(string_split(d.affected_ports, ','), c.port_id) OR
                              regexp_matches(d.affected_ports, '(^|,)[ ]*' || c.port_id || '[ ]*(,|$)')
                          ))
                          OR (d.affected_country IS NOT NULL AND d.affected_country != '' AND d.affected_country = c.iso3)
                      )
                ) THEN TRUE 
                ELSE FALSE 
            END AS is_active_disruption_window
        FROM calculated_features c
    )
    SELECT 
        port_id,
        activity_date,
        portcalls_total,
        ROUND(COALESCE(portcalls_ma_7d, portcalls_total), 2) AS portcalls_ma_7d,
        ROUND(COALESCE(portcalls_ma_30d, portcalls_total), 2) AS portcalls_ma_30d,
        ROUND(COALESCE(portcalls_std_30d, 0.0), 2) AS portcalls_std_30d,
        ROUND(portcalls_zscore_30d, 2) AS portcalls_zscore_30d,
        ROUND(volatility_30d, 3) AS volatility_30d,
        ROUND(wow_growth_pct, 2) AS wow_growth_pct,
        ROUND(congestion_index, 2) AS congestion_index,
        is_active_disruption_window,
        CASE 
            WHEN portcalls_zscore_30d < -2.5 AND is_active_disruption_window THEN 'VERIFIED_DISRUPTION'
            WHEN portcalls_total = 0 AND COALESCE(portcalls_ma_30d, 0) > 3.0 THEN 'SENSOR_OUTAGE'
            WHEN portcalls_zscore_30d > 2.5 THEN 'CONGESTION_SURGE'
            WHEN portcalls_zscore_30d < -2.5 THEN 'UNEXPLAINED_DROP'
            ELSE 'NORMAL'
        END AS anomaly_category
    FROM disruption_overlap;
    """

    logger.info("Executing feature engineering SQL pipeline...")
    con.execute("DELETE FROM feature_port_daily_metrics")
    con.execute(f"INSERT INTO feature_port_daily_metrics {feature_query}")

    count = con.execute("SELECT COUNT(*) FROM feature_port_daily_metrics").fetchone()[0]
    logger.info(f"feature_port_daily_metrics table populated with {count:,} records.")

    # Return sample summary
    df_sample = con.execute("""
        SELECT 
            anomaly_category, 
            COUNT(*) AS occurrence_count,
            ROUND(AVG(congestion_index), 2) AS avg_congestion_index,
            ROUND(AVG(volatility_30d), 3) AS avg_volatility
        FROM feature_port_daily_metrics
        GROUP BY anomaly_category
        ORDER BY occurrence_count DESC
    """).df()

    logger.info("Feature engineering distribution summary:\n" + df_sample.to_string(index=False))
    con.close()
    return df_sample


if __name__ == "__main__":
    compute_and_load_features()
