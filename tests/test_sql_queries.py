"""
Integration Tests for SQL Analytics Queries.
Ensures all .sql files in src/analytics/queries/ execute cleanly against the analytics database.
"""

from pathlib import Path

import duckdb
import pandas as pd
import pytest

from config.settings import DB_PATH
from src.analytics.run_queries import AnalyticsQueryRunner


@pytest.fixture
def query_runner(sample_test_db):
    return AnalyticsQueryRunner(db_path=sample_test_db)


def test_port_disruption_summary_query(query_runner):
    """Test port_disruption_summary.sql executes and returns expected columns."""
    df = query_runner.run_query_file("port_disruption_summary.sql")
    assert not df.empty
    expected_cols = ["port_id", "port_name", "country", "iso3", "total_monitored_days", "avg_congestion_index"]
    for col in expected_cols:
        assert col in df.columns
    assert (df["total_monitored_days"] > 0).all()


def test_rolling_baseline_deviation_query(query_runner):
    """Test rolling_baseline_deviation.sql returns filtered anomalies."""
    df = query_runner.run_query_file("rolling_baseline_deviation.sql")
    # Query should execute cleanly with expected columns
    assert "portcalls_zscore_30d" in df.columns
    assert "anomaly_category" in df.columns
    if not df.empty:
        assert (df["anomaly_category"] != "NORMAL").all()


def test_disruption_correlation_query(query_runner):
    """Test disruption_correlation.sql executes and contains event metadata fields."""
    df = query_runner.run_query_file("disruption_correlation.sql")
    assert "event_name" in df.columns
    assert "event_type" in df.columns
    assert "anomaly_category" in df.columns


def test_chokepoint_transit_impact_query(query_runner):
    """Test chokepoint_transit_impact.sql returns transit metrics."""
    df = query_runner.run_query_file("chokepoint_transit_impact.sql")
    assert not df.empty
    assert "transit_total" in df.columns
    assert "transit_ma_30d" in df.columns
    assert "deviation_from_30d_pct" in df.columns


def test_data_quality_summary_query(query_runner):
    """Test data_quality_summary.sql aggregates audit log."""
    df = query_runner.run_query_file("data_quality_summary.sql")
    assert not df.empty
    assert "check_category" in df.columns
    assert "total_flagged_instances" in df.columns
