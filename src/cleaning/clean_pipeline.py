"""
Data Cleaning & Multi-Source Fusion Pipeline.
Applies deduplication, complete calendar spine generation, sentinel value handling,
type casting, and fuses daily metrics with master spatial metadata and disruption registries
into optimized Parquet datasets.
"""

import logging
from pathlib import Path
from typing import Tuple
import pandas as pd
import numpy as np

import sys
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from config.settings import RAW_DATA_DIR, INTERIM_DATA_DIR, DEFAULT_START_DATE, DEFAULT_END_DATE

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
    Execute full data cleaning, calendar-spine normalization, and spatial/event fusion.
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
    df_ports = pd.read_csv(raw_ports_path) if raw_ports_path.exists() else pd.DataFrame()
    df_choke = pd.read_csv(raw_chokepoints_path) if raw_chokepoints_path.exists() else pd.DataFrame()
    df_meta = pd.read_csv(raw_meta_path) if raw_meta_path.exists() else pd.DataFrame()
    df_disrupt = pd.read_csv(raw_disruptions_path) if raw_disruptions_path.exists() else pd.DataFrame()

    if df_ports.empty:
        logger.warning(f"Raw ports daily file not found at {raw_ports_path}.")
        return pd.DataFrame(), df_choke, df_disrupt

    # 2. Clean Daily Ports Activity & Deduplicate on (portid, date)
    logger.info("Cleaning and deduplicating daily ports data on (portid, date)...")
    initial_len = len(df_ports)
    df_ports["date"] = pd.to_datetime(df_ports["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df_ports = df_ports.dropna(subset=["portid", "date"])
    df_ports = df_ports.drop_duplicates(subset=["portid", "date"], keep="first").copy()
    logger.info(f"Deduplication complete: {initial_len} -> {len(df_ports)} rows.")

    for col in STANDARD_METRIC_COLUMNS:
        if col in df_ports.columns:
            df_ports[col] = pd.to_numeric(df_ports[col], errors="coerce").fillna(0).clip(lower=0)

    # 3. Build Continuous Daily Calendar Spine Per Port (Preventing row-window vs date-gap distortion)
    logger.info("Constructing complete daily calendar spine per port...")
    port_meta_lookup = df_ports.groupby("portid").first().reset_index()
    
    min_date = df_ports["date"].min() or DEFAULT_START_DATE
    max_date = df_ports["date"].max() or DEFAULT_END_DATE
    all_dates = pd.date_range(min_date, max_date, freq="D").strftime("%Y-%m-%d")

    spine = pd.MultiIndex.from_product(
        [port_meta_lookup["portid"].unique(), all_dates],
        names=["portid", "date"]
    ).to_frame().reset_index(drop=True)

    # Merge port descriptive metadata onto spine
    meta_cols = [c for c in ["portname", "ISO3", "country", "locode"] if c in df_ports.columns]
    if meta_cols:
        port_attr = df_ports[["portid"] + meta_cols].drop_duplicates(subset=["portid"])
        spine = spine.merge(port_attr, on="portid", how="left")

    # Merge observed metrics onto spine
    df_spined_ports = pd.merge(
        spine,
        df_ports,
        on=["portid", "date"] + [c for c in meta_cols if c in spine.columns and c in df_ports.columns],
        how="left"
    )

    # Fill metric columns with 0 for unobserved spine dates
    for col in STANDARD_METRIC_COLUMNS:
        if col in df_spined_ports.columns:
            df_spined_ports[col] = df_spined_ports[col].fillna(0)

    # Forward fill metadata across dates if any nulls remain
    for m_col in ["portname", "ISO3", "country"]:
        if m_col in df_spined_ports.columns:
            df_spined_ports[m_col] = df_spined_ports.groupby("portid")[m_col].ffill().bfill().fillna("Unknown")

    logger.info(f"Calendar spine generated: {len(df_spined_ports):,} continuous daily port observations.")

    # 4. Fuse with Spatial Port Metadata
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
            df_spined_ports,
            df_meta_clean,
            on="portid",
            how="left"
        )
    else:
        df_fused_ports = df_spined_ports.copy()

    # 5. Clean Daily Chokepoints
    if not df_choke.empty:
        logger.info("Cleaning daily chokepoints data...")
        df_choke["date"] = pd.to_datetime(df_choke["date"], errors="coerce").dt.strftime("%Y-%m-%d")
        df_choke = df_choke.dropna(subset=["portid", "date"])
        df_choke = df_choke.drop_duplicates(subset=["portid", "date"], keep="first").copy()
        
        choke_metric_cols = [c for c in df_choke.columns if c.startswith("n_") or c in ["transit_calls", "import", "export"]]
        for col in choke_metric_cols:
            df_choke[col] = pd.to_numeric(df_choke[col], errors="coerce").fillna(0).clip(lower=0)

    # 6. Clean Disruptions
    if not df_disrupt.empty:
        logger.info("Normalizing disruption records...")
        if "fromdate" in df_disrupt.columns:
            df_disrupt["fromdate"] = pd.to_datetime(df_disrupt["fromdate"], errors="coerce").dt.strftime("%Y-%m-%d")
        if "todate" in df_disrupt.columns:
            df_disrupt["todate"] = pd.to_datetime(df_disrupt["todate"], errors="coerce").dt.strftime("%Y-%m-%d")

    # 7. Save Interim Parquet Datasets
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
