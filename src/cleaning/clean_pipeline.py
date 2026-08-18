"""
Data Cleaning & Multi-Source Fusion Pipeline.
Applies deduplication, sentinel value handling, type casting, and fuses daily metrics
with master spatial metadata and disruption registries into optimized Parquet datasets.
"""

import logging
from pathlib import Path
from typing import Tuple
import pandas as pd
import numpy as np

import sys
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from config.settings import RAW_DATA_DIR, INTERIM_DATA_DIR

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

STANDARD_METRIC_COLUMNS = [
    "portcalls_container", "portcalls_dry_bulk", "portcalls_general_cargo",
    "portcalls_roro", "portcalls_tanker", "portcalls_cargo", "portcalls",
    "import_container", "import_dry_bulk", "import_general_cargo",
    "import_roro", "import_tanker", "import_cargo", "import",
    "export_container", "export_dry_bulk", "export_general_cargo",
    "export_roro", "export_tanker", "export_cargo", "export"
]


def clean_and_fuse_datasets(
    raw_ports_path: Path = None,
    raw_chokepoints_path: Path = None,
    raw_meta_path: Path = None,
    raw_disruptions_path: Path = None,
    output_dir: Path = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Execute full data cleaning, normalization, and spatial/event fusion.
    Saves clean interim Parquet files into data/interim/.
    """
    raw_ports_path = raw_ports_path or (RAW_DATA_DIR / "portwatch_daily.csv")
    raw_chokepoints_path = raw_chokepoints_path or (RAW_DATA_DIR / "portwatch_chokepoints.csv")
    raw_meta_path = raw_meta_path or (RAW_DATA_DIR / "portwatch_ports_meta.csv")
    raw_disruptions_path = raw_disruptions_path or (RAW_DATA_DIR / "portwatch_disruptions_full.csv")
    output_dir = output_dir or INTERIM_DATA_DIR

    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Starting Data Cleaning and Fusion Pipeline...")

    # 1. Load Datasets
    logger.info(f"Loading raw datasets from {RAW_DATA_DIR}...")
    df_ports = pd.read_csv(raw_ports_path)
    df_choke = pd.read_csv(raw_chokepoints_path) if raw_chokepoints_path.exists() else pd.DataFrame()
    df_meta = pd.read_csv(raw_meta_path) if raw_meta_path.exists() else pd.DataFrame()
    df_disrupt = pd.read_csv(raw_disruptions_path) if raw_disruptions_path.exists() else pd.DataFrame()

    # 2. Clean Daily Ports Activity
    logger.info("Cleaning daily ports data...")
    initial_len = len(df_ports)
    df_ports = df_ports.drop_duplicates(subset=["portid", "date"], keep="first").copy()
    logger.info(f"Deduplication complete: {initial_len} -> {len(df_ports)} rows.")

    df_ports["date"] = pd.to_datetime(df_ports["date"]).dt.strftime("%Y-%m-%d")

    for col in STANDARD_METRIC_COLUMNS:
        if col in df_ports.columns:
            df_ports[col] = pd.to_numeric(df_ports[col], errors="coerce").fillna(0)
            df_ports[col] = df_ports[col].clip(lower=0)

    # 3. Fuse with Spatial Port Metadata
    if not df_meta.empty:
        logger.info("Fusing daily port activity with master spatial metadata...")
        meta_cols_to_keep = [
            "portid", "lat", "lon", "LOCODE", "continent",
            "vessel_count_total", "industry_top1", "industry_top2", "industry_top3",
            "share_country_maritime_import", "share_country_maritime_export"
        ]
        available_meta_cols = [c for c in meta_cols_to_keep if c in df_meta.columns]
        df_meta_clean = df_meta[available_meta_cols].drop_duplicates(subset=["portid"]).copy()
        
        df_fused_ports = pd.merge(
            df_ports,
            df_meta_clean,
            on="portid",
            how="left"
        )
    else:
        df_fused_ports = df_ports.copy()

    # 4. Clean Daily Chokepoints
    if not df_choke.empty:
        logger.info("Cleaning daily chokepoints data...")
        df_choke = df_choke.drop_duplicates(subset=["portid", "date"], keep="first").copy()
        df_choke["date"] = pd.to_datetime(df_choke["date"]).dt.strftime("%Y-%m-%d")
        choke_metric_cols = [c for c in df_choke.columns if c.startswith("n_") or c in ["transit_calls", "import", "export"]]
        for col in choke_metric_cols:
            df_choke[col] = pd.to_numeric(df_choke[col], errors="coerce").fillna(0).clip(lower=0)

    # 5. Clean Disruptions
    if not df_disrupt.empty:
        logger.info("Normalizing disruption records...")
        if "fromdate" in df_disrupt.columns:
            df_disrupt["fromdate"] = pd.to_datetime(df_disrupt["fromdate"], errors="coerce").dt.strftime("%Y-%m-%d")
        if "todate" in df_disrupt.columns:
            df_disrupt["todate"] = pd.to_datetime(df_disrupt["todate"], errors="coerce").dt.strftime("%Y-%m-%d")

    # 6. Save Interim Parquet Datasets
    fused_ports_parquet = output_dir / "fused_dataset.parquet"
    fused_choke_parquet = output_dir / "fused_chokepoints.parquet"
    fused_disrupt_parquet = output_dir / "fused_disruptions.parquet"

    df_fused_ports.to_parquet(fused_ports_parquet, index=False)
    logger.info(f"Saved fused daily ports dataset ({len(df_fused_ports):,} rows) to {fused_ports_parquet}")

    if not df_choke.empty:
        df_choke.to_parquet(fused_choke_parquet, index=False)
        logger.info(f"Saved fused chokepoints dataset ({len(df_choke):,} rows) to {fused_choke_parquet}")

    if not df_disrupt.empty:
        df_disrupt.to_parquet(fused_disrupt_parquet, index=False)
        logger.info(f"Saved normalized disruptions dataset ({len(df_disrupt):,} rows) to {fused_disrupt_parquet}")

    logger.info("Data Cleaning & Fusion Pipeline completed successfully.")
    return df_fused_ports, df_choke, df_disrupt


if __name__ == "__main__":
    clean_and_fuse_datasets()
