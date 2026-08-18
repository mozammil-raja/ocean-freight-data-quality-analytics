"""
PortWatch & GDACS Disruption Events Ingestion Module.
Pulls official natural disasters and geopolitical disruption events linked to affected global ports.
"""

import logging
from pathlib import Path
from typing import Optional
import pandas as pd
import requests

import sys
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from config.settings import RAW_DATA_DIR, API_TIMEOUT_SECONDS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

PORTWATCH_DISRUPTIONS_URL = (
    "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/ArcGIS/rest/services/"
    "portwatch_disruptions_database/FeatureServer/0/query"
)


def fetch_disruptions_data(output_path: Optional[Path] = None) -> pd.DataFrame:
    """
    Fetch all historical & active disruption events with port associations.
    """
    if output_path is None:
        output_path = RAW_DATA_DIR / "portwatch_disruptions_full.csv"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Fetching complete official PortWatch disruption events database...")

    records = []
    offset = 0
    batch_size = 2000

    while True:
        params = {
            "where": "1=1",
            "outFields": "*",
            "returnGeometry": "false",
            "f": "json",
            "resultOffset": offset,
            "resultRecordCount": batch_size,
        }
        try:
            resp = requests.get(PORTWATCH_DISRUPTIONS_URL, params=params, timeout=API_TIMEOUT_SECONDS)
            resp.raise_for_status()
            data = resp.json()
            features = data.get("features", [])
            if not features:
                break
            for f in features:
                records.append(f["attributes"])

            logger.info(f"Fetched {len(features)} disruption records. Total: {len(records)}")
            if len(features) < batch_size and not data.get("exceededTransferLimit", False):
                break
            offset += len(features)
        except Exception as e:
            logger.error(f"Error fetching disruptions: {e}")
            break

    df = pd.DataFrame(records)
    # Parse dates
    for dt_col in ["fromdate", "todate", "editdate"]:
        if dt_col in df.columns:
            df[dt_col] = pd.to_datetime(df[dt_col], unit="ms", errors="coerce").dt.strftime("%Y-%m-%d")

    df.to_csv(output_path, index=False)
    logger.info(f"Saved {len(df)} disruption event records to {output_path}")
    return df


if __name__ == "__main__":
    fetch_disruptions_data()
