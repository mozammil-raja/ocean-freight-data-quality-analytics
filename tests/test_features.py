"""
Unit Tests for Feature Engineering & Mathematical Correctness.
Verifies rolling baseline independence (leakage prevention), Z-scores, and strict disruption window joins.
"""

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pytest

from config.settings import DB_PATH
from src.analytics.anomaly_detection import AnomalyDetectionEngine
from src.features.build_features import compute_and_load_features


def test_feature_table_exists_and_populated(sample_test_db):
    """Test that feature_port_daily_metrics exists and is non-empty."""
    con = duckdb.connect(str(sample_test_db), read_only=True)
    try:
        count = con.execute("SELECT COUNT(*) FROM feature_port_daily_metrics").fetchone()[0]
        assert count > 0, "feature_port_daily_metrics table is empty."
    finally:
        con.close()


def test_rolling_baseline_excludes_current_day(sample_test_db):
    """
    Mathematical Rigor Test:
    Verifies that the rolling 30-day baseline strictly uses historical preceding observations
    (ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING) and does NOT include the current observation.
    """
    con = duckdb.connect(str(sample_test_db), read_only=True)
    try:
        # Check a port with at least 35 days of data
        df = con.execute("""
            SELECT activity_date, portcalls_total, portcalls_ma_30d, portcalls_std_30d
            FROM feature_port_daily_metrics
            WHERE port_id = 'port1012'
            ORDER BY activity_date ASC
        """).df()

        if len(df) >= 32:
            # Baseline at index 30 should be the exact mean of indices 0 to 29 (30 prior days)
            expected_mean = df["portcalls_total"].iloc[0:30].mean()
            actual_baseline = df["portcalls_ma_30d"].iloc[30]
            assert np.isclose(actual_baseline, expected_mean, atol=0.05), (
                f"Expected prior 30d mean {expected_mean:.2f}, got {actual_baseline:.2f} (leakage detected!)"
            )
    finally:
        con.close()


def test_zscore_formula_correctness(sample_test_db):
    """Verify that Z-scores accurately reflect (calls - baseline) / std."""
    con = duckdb.connect(str(sample_test_db), read_only=True)
    try:
        df = con.execute("""
            SELECT portcalls_total, portcalls_ma_30d, portcalls_std_30d, portcalls_zscore_30d
            FROM feature_port_daily_metrics
            WHERE portcalls_std_30d > 0
            LIMIT 100
        """).df()

        expected_z = (df["portcalls_total"] - df["portcalls_ma_30d"]) / df["portcalls_std_30d"]
        assert np.allclose(df["portcalls_zscore_30d"], expected_z.round(2), atol=0.05)
    finally:
        con.close()


def test_disruption_matching_strictness(sample_test_db):
    """
    Verifies that disruption windows match only explicitly affected ports or countries,
    and never match all global ports when affected_ports is NULL.
    """
    con = duckdb.connect(str(sample_test_db), read_only=True)
    try:
        # Disruption EVT001 only affects port1012 in India
        df_unaffected = con.execute("""
            SELECT is_active_disruption_window
            FROM feature_port_daily_metrics
            WHERE port_id = 'port615' -- Rotterdam (Netherlands)
              AND activity_date BETWEEN '2024-01-15' AND '2024-01-20'
        """).df()

        assert not df_unaffected["is_active_disruption_window"].any(), (
            "Rotterdam falsely tagged with Indian Cyclone disruption!"
        )
    finally:
        con.close()


def test_iqr_outlier_computation(sample_test_db):
    """Verifies that AnomalyDetectionEngine calculates valid IQR bounds and categories."""
    engine = AnomalyDetectionEngine(db_path=sample_test_db)
    iqr_df = engine.get_iqr_outliers()
    assert not iqr_df.empty
    assert "iqr_lower_proxy" in iqr_df.columns
    assert "iqr_upper_proxy" in iqr_df.columns
    assert "iqr_outlier_status" in iqr_df.columns
