"""
Unit and Integration Tests for Data Quality Validation & Cleaning Layer.
"""

import pandas as pd
import numpy as np
import pytest
from pathlib import Path

from src.validation.schema_checks import SchemaValidator
from src.cleaning.clean_pipeline import clean_and_fuse_datasets
from config.settings import INTERIM_DATA_DIR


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


def test_interim_fused_parquet_integrity():
    """Verify that fused_dataset.parquet exists, is non-empty, and has fused spatial coordinates."""
    fused_path = INTERIM_DATA_DIR / "fused_dataset.parquet"
    assert fused_path.exists(), "fused_dataset.parquet does not exist."
    df = pd.read_parquet(fused_path)
    assert len(df) > 0, "fused_dataset.parquet is empty."
    assert "date" in df.columns
    assert "portid" in df.columns
    assert "lat" in df.columns
    assert "lon" in df.columns
    assert df["portcalls"].min() >= 0
