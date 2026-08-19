"""
Unit and Integration Tests for Data Quality Validation & Cleaning Layer.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from config.settings import INTERIM_DATA_DIR, RAW_DATA_DIR
from src.cleaning.clean_pipeline import clean_and_fuse_datasets
from src.validation.schema_checks import SchemaValidator


def test_schema_validator_mandatory_columns():
    """Test validator catches missing required columns."""
    sample_df = pd.DataFrame({
        "date": ["2024-01-01"],
        "portid": ["port1014"],
        # Missing portname, ISO3, portcalls, import, export
    })
    validator = SchemaValidator()
    is_valid, issues = validator.validate_schema(sample_df)
    assert not is_valid
    missing_issue = [i for i in issues if i["issue_type"] == "MISSING_COLUMNS"]
    assert len(missing_issue) > 0


def test_schema_validator_negative_values():
    """Test validator catches negative vessel metric entries."""
    sample_df = pd.DataFrame({
        "date": ["2024-01-01"],
        "portid": ["port1014"],
        "portname": ["Nhava Sheva"],
        "ISO3": ["IND"],
        "portcalls": [-5],  # Invalid negative count
        "import": [100.0],
        "export": [50.0],
    })
    validator = SchemaValidator()
    _, issues = validator.validate_schema(sample_df)
    neg_issues = [i for i in issues if i["issue_type"] == "NEGATIVE_VALUES"]
    assert len(neg_issues) > 0


def test_schema_validator_valid_dataframe():
    """Test validator passes on a clean dataset."""
    sample_df = pd.DataFrame({
        "date": ["2024-01-01", "2024-01-02"],
        "portid": ["port1014", "port1014"],
        "portname": ["Nhava Sheva", "Nhava Sheva"],
        "ISO3": ["IND", "IND"],
        "portcalls": [12, 14],
        "import": [50000.0, 52000.0],
        "export": [48000.0, 49000.0],
    })
    meta_df = pd.DataFrame({
        "portid": ["port1014"],
        "portname": ["Nhava Sheva"],
    })
    validator = SchemaValidator(meta_df)
    is_valid, issues = validator.validate_schema(sample_df)
    assert is_valid
    critical_issues = [i for i in issues if i["severity"] == "CRITICAL"]
    assert len(critical_issues) == 0


def test_calendar_spine_generation(tmp_path):
    """Test that clean_and_fuse_datasets creates a complete calendar spine with 0 date gaps."""
    raw_ports = tmp_path / "raw_ports.csv"
    pd.DataFrame({
        "portid": ["port1", "port1"],
        "portname": ["Port One", "Port One"],
        "ISO3": ["IND", "IND"],
        "date": ["2024-01-01", "2024-01-04"], # Gap of 2 days
        "portcalls": [10, 20],
        "import": [100, 200],
        "export": [50, 100]
    }).to_csv(raw_ports, index=False)

    out_dir = tmp_path / "interim"
    fused_df, _, _ = clean_and_fuse_datasets(raw_ports_path=raw_ports, output_dir=out_dir)

    # Spine should have 4 consecutive days: Jan 1, 2, 3, 4
    assert len(fused_df) == 4
    dates = fused_df["date"].tolist()
    assert dates == ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
    # Imputed missing days should have 0 portcalls
    assert fused_df.loc[fused_df["date"] == "2024-01-02", "portcalls"].iloc[0] == 0


def test_interim_fused_parquet_integrity(tmp_path):
    """Verify that fused_dataset.parquet is generated with valid schema and non-negative counts."""
    raw_ports = tmp_path / "raw_ports.csv"
    pd.DataFrame({
        "portid": ["port1", "port1"],
        "portname": ["Port One", "Port One"],
        "ISO3": ["IND", "IND"],
        "date": ["2024-01-01", "2024-01-02"],
        "portcalls": [10, 20],
        "import": [100.0, 200.0],
        "export": [50.0, 100.0]
    }).to_csv(raw_ports, index=False)

    out_dir = tmp_path / "interim"
    clean_and_fuse_datasets(raw_ports_path=raw_ports, output_dir=out_dir)

    fused_path = out_dir / "fused_dataset.parquet"
    assert fused_path.exists(), "fused_dataset.parquet does not exist."
    df = pd.read_parquet(fused_path)
    assert len(df) > 0, "fused_dataset.parquet is empty."
    assert "date" in df.columns
    assert "portid" in df.columns
    assert df["portcalls"].min() >= 0
