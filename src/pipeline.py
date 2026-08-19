"""
Unified End-to-End Pipeline CLI Orchestrator.
Provides single-command automated execution from raw API ingestion to analytics and DB loading.
"""

import argparse
import logging
import sys
import time
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_ROOT))

from src.ingest.fetch_portwatch import fetch_portwatch_daily_ports, fetch_portwatch_daily_chokepoints
from src.ingest.fetch_port_index import fetch_world_port_index
from src.ingest.fetch_disruptions import fetch_disruptions_data
from src.validation.data_quality_report import DataQualityAuditor, generate_markdown_dq_report
from src.cleaning.clean_pipeline import clean_and_fuse_datasets
from src.db.load_to_db import init_and_load_db
from src.features.build_features import compute_and_load_features
from src.analytics.run_queries import AnalyticsQueryRunner

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("OceanFreightPipeline")


def run_pipeline(full: bool = True, ingest: bool = False, validate: bool = False, load_db: bool = False, features: bool = False):
    start_time = time.time()
    logger.info("====================================================================")
    logger.info("       STARTING OCEAN FREIGHT DATA QUALITY & ANALYTICS PIPELINE     ")
    logger.info("====================================================================")

    # 1. Ingestion Phase
    if full or ingest:
        logger.info("\n>>> [STAGE 1/5] Executing Multi-Source Data Ingestion Engine...")
        try:
            fetch_portwatch_daily_ports()
            fetch_portwatch_daily_chokepoints()
            fetch_world_port_index()
            fetch_disruptions_data()
            logger.info(">>> Stage 1 Ingestion Complete.")
        except Exception as e:
            logger.warning(f">>> Note on Stage 1 Ingestion (falling back to existing raw cache if offline): {e}")

    # 2. Validation & QA Audit Phase
    if full or validate:
        logger.info("\n>>> [STAGE 2/5] Executing QA Validation & Continuity Gap Auditing...")
        auditor = DataQualityAuditor()
        audit_df, summary = auditor.run_full_audit()
        generate_markdown_dq_report(audit_df, summary)
        logger.info(">>> Stage 2 QA Validation Complete.")

    # 3. Data Cleaning & Multi-Source Fusion Phase
    if full or validate:
        logger.info("\n>>> [STAGE 3/5] Executing Data Cleaning, Calendar Spine & Parquet Fusion...")
        clean_and_fuse_datasets()
        logger.info(">>> Stage 3 Cleaning & Fusion Complete.")

    # 4. DuckDB Database Loading Phase
    if full or load_db:
        logger.info("\n>>> [STAGE 4/5] Populating Relational DuckDB Database (shipment_analytics.db)...")
        init_and_load_db()
        logger.info(">>> Stage 4 Database Loading Complete.")

    # 5. Feature Engineering & Analytics Phase
    if full or features:
        logger.info("\n>>> [STAGE 5/5] Engineering Rolling Baselines, Volatility & Anomaly Indices...")
        compute_and_load_features()
        logger.info(">>> Stage 5 Feature Engineering Complete.")

    elapsed = time.time() - start_time
    logger.info("====================================================================")
    logger.info(f"       PIPELINE EXECUTION COMPLETED SUCCESSFULLY IN {elapsed:.2f} SECONDS!   ")
    logger.info("====================================================================")


def main():
    parser = argparse.ArgumentParser(description="Ocean Freight Data Quality & Analytics Pipeline CLI")
    parser.add_argument("--full", action="store_true", help="Execute complete end-to-end pipeline (Stages 1-5)")
    parser.add_argument("--ingest", action="store_true", help="Run ingestion only")
    parser.add_argument("--validate", action="store_true", help="Run validation and cleaning only")
    parser.add_argument("--load-db", action="store_true", help="Run DuckDB loader only")
    parser.add_argument("--features", action="store_true", help="Run feature engineering only")

    args = parser.parse_args()
    is_any_flag = args.ingest or args.validate or args.load_db or args.features

    if not is_any_flag or args.full:
        run_pipeline(full=True)
    else:
        run_pipeline(
            full=False,
            ingest=args.ingest,
            validate=args.validate,
            load_db=args.load_db,
            features=args.features
        )


if __name__ == "__main__":
    main()
