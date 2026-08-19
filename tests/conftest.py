"""
Pytest Fixtures and Mock Environment for Ocean Freight Analytics Test Suite.
Ensures tests run reliably both against local live databases and on fresh repository clones.
"""

import sys
import tempfile
from pathlib import Path

import duckdb
import pandas as pd
import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config.settings import DB_PATH, PROJECT_ROOT


@pytest.fixture(scope="session")
def sample_test_db(tmp_path_factory):
    """
    Creates an isolated, complete DuckDB fixture database with realistic synthetic data
    for hermetic, self-contained unit and integration testing in CI and locally.
    """
    temp_dir = tmp_path_factory.mktemp("db")
    temp_db = temp_dir / "test_shipment_analytics.db"
    con = duckdb.connect(str(temp_db))

    # 1. Load schema
    schema_path = PROJECT_ROOT / "src" / "db" / "schema.sql"
    if schema_path.exists():
        con.execute(schema_path.read_text(encoding="utf-8"))

    # 2. Insert sample ports
    con.execute("""
        INSERT INTO dim_ports VALUES 
        ('port1012', 'Mundra', 'India', 'IND', 'Asia & Pacific', 'INMUN', 22.7, 69.7, 500, 'Container', 'Dry Bulk', 'Oil', 0.15, 0.12),
        ('port857', 'Shanghai', 'China', 'CHN', 'Asia & Pacific', 'CNSHA', 31.2, 121.5, 1200, 'Container', 'Manufacturing', 'Electronics', 0.35, 0.40),
        ('port615', 'Rotterdam', 'Netherlands', 'NLD', 'Europe', 'NLRTM', 51.9, 4.4, 800, 'Container', 'Chemicals', 'Energy', 0.25, 0.20)
    """)

    # 3. Insert sample chokepoints
    con.execute("""
        INSERT INTO dim_chokepoints VALUES 
        ('chokepoint1', 'Suez Canal', 'Africa', 30.6, 32.4, 1500, 'Transit', 'Canal', 'Global'),
        ('chokepoint7', 'Cape of Good Hope', 'Africa', -34.3, 18.5, 800, 'Transit', 'Cape', 'Global')
    """)

    # 4. Insert continuous 60-day daily records per port (26 columns)
    dates = pd.date_range("2024-01-01", "2024-03-01", freq="D").strftime("%Y-%m-%d")
    records = []
    for pid, pname, pcountry, piso in [
        ("port1012", "Mundra", "India", "IND"),
        ("port857", "Shanghai", "China", "CHN"),
        ("port615", "Rotterdam", "Netherlands", "NLD")
    ]:
        for i, d in enumerate(dates):
            calls_tot = 20 + (i % 5)
            records.append((
                pid, d, pname, pcountry, piso,
                10, 5, 2, 3, 0, 15, calls_tot,
                200.0, 300.0, 100.0, 400.0, 0.0, 500.0, 1000.0,
                100.0, 200.0, 50.0, 150.0, 0.0, 300.0, 500.0
            ))

    con.executemany("""
        INSERT INTO fact_port_daily VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, records)

    # 5. Insert daily chokepoints
    choke_records = []
    for cid, cname in [("chokepoint1", "Suez Canal"), ("chokepoint7", "Cape of Good Hope")]:
        for i, d in enumerate(dates):
            choke_records.append((cid, d, cname, 40 + (i % 8), 20, 10, 5, 15, 50 + (i % 10), 90 + (i % 10), 500000.0))
    con.executemany("""
        INSERT INTO fact_chokepoints_daily VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, choke_records)

    # 6. Insert sample disruptions
    con.execute("""
        INSERT INTO fact_disruption_events VALUES 
        ('EVT001', 'Cyclone', 'Cyclone Biparjoy', 'High', '2024-01-15', '2024-01-20', 'IND', 'port1012', 1, '500k', 'Tropical storm')
    """)

    # 7. Insert sample audit log
    con.execute("""
        INSERT INTO dq_audit_log VALUES 
        (1, 'SCHEMA_INTEGRITY', 'NULL_VALUE_CHECK', 'LOW', 'port1012', '2024-01-01', 'NULL_VALUES', 'Cleaned null values', 1, CURRENT_TIMESTAMP),
        (2, 'ANOMALY_DETECTION', 'STATISTICAL_OUTLIER_CROSSCHECK', 'HIGH', 'port1012', '2024-01-16', 'GENUINE_OPERATIONAL_DISRUPTION', 'Verified storm drop', 1, CURRENT_TIMESTAMP)
    """)

    # 8. Compute features
    from src.features.build_features import compute_and_load_features
    compute_and_load_features(db_path=temp_db)

    con.close()
    yield temp_db
