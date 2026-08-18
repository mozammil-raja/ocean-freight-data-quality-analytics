"""
Unit Tests for Feature Engineering & Mathematical Correctness.
"""

import duckdb
import pytest
import numpy as np
import pandas as pd
from pathlib import Path

from config.settings import DB_PATH
from src.features.build_features import compute_and_load_features


def test_feature_table_exists_and_populated():
    """Test that feature_port_daily_metrics exists and is non-empty."""
    assert DB_PATH.exists(), "shipment_analytics.db does not exist."
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        count = con.execute("SELECT COUNT(*) FROM feature_port_daily_metrics").fetchone()[0]
        assert count > 0, "feature_port_daily_metrics table is empty."
    finally:
        con.close()


def test_feature_math_bounds():
    """Verify that moving averages and standard deviations satisfy mathematical properties."""
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        df = con.execute("""
            SELECT 
                portcalls_total,
                portcalls_ma_7d,
                portcalls_ma_30d,
                portcalls_std_30d,
                portcalls_zscore_30d,
                volatility_30d,
                congestion_index
            FROM feature_port_daily_metrics
            WHERE portcalls_ma_30d IS NOT NULL
            LIMIT 1000
        """).df()

        # Moving averages must be non-negative
        assert (df["portcalls_ma_7d"] >= 0).all()
        assert (df["portcalls_ma_30d"] >= 0).all()
        assert (df["portcalls_std_30d"] >= 0).all()
        assert (df["volatility_30d"] >= 0).all()
        # Ensure Z-scores are computed
        assert not df["portcalls_zscore_30d"].isna().all()
    finally:
        con.close()


def test_anomaly_classification_labels():
    """Verify that anomaly categories belong to valid taxonomy set."""
    valid_categories = {
        "NORMAL", "CONGESTION_SURGE", "SENSOR_OUTAGE",
        "VERIFIED_DISRUPTION", "UNEXPLAINED_DROP"
    }
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        distinct_categories = set(
            con.execute("SELECT DISTINCT anomaly_category FROM feature_port_daily_metrics")
            .df()["anomaly_category"].tolist()
        )
        assert distinct_categories.issubset(valid_categories)
    finally:
        con.close()
