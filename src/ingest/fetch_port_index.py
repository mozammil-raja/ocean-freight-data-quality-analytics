"""
Global Ports Metadata & World Port Index Ingestion Module.
Ingests spatial coordinates, LOCODEs, country metadata, and vessel capacities for all 2,065+ global ports.
"""

import logging
import sys
from pathlib import Path

import pandas as pd
import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from config.settings import (
    API_BACKOFF_FACTOR,
    API_BATCH_SIZE,
    API_MAX_RETRIES,
    API_TIMEOUT_SECONDS,
    PORTWATCH_PORTS_DB_URL,
    RAW_DATA_DIR,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


@retry(
    stop=stop_after_attempt(API_MAX_RETRIES),
    wait=wait_exponential(multiplier=API_BACKOFF_FACTOR, min=2, max=10),
    retry=retry_if_exception_type((requests.RequestException, ConnectionError, TimeoutError)),
    reraise=True,
)
def _fetch_arcgis_batch(url: str, params: dict) -> dict:
    """Fetch a single paginated batch from ArcGIS FeatureServer with retry."""
    resp = requests.get(url, params=params, timeout=API_TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.json()


def _extract_features(payload: dict) -> list[dict]:
    """Safely extract feature attributes from an ArcGIS JSON response."""
    features = payload.get("features", [])
    return [f.get("attributes", {}) for f in features if isinstance(f, dict)]


def fetch_world_port_index(output_path: Path | None = None) -> pd.DataFrame:
    """
    Fetch complete metadata for all 2,065+ global ports from PortWatch/World Port Index.
    """
    if output_path is None:
        output_path = RAW_DATA_DIR / "portwatch_ports_meta.csv"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Fetching complete master spatial metadata for all 2,065+ global ports...")

    records = []
    offset = 0
    batch_size = API_BATCH_SIZE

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
            data = _fetch_arcgis_batch(PORTWATCH_PORTS_DB_URL, params)
            features = _extract_features(data)
            if not features:
                break
            records.extend(features)

            logger.info(f"Fetched {len(features)} port metadata records. Total: {len(records)}")
            if not data.get("exceededTransferLimit", False) and len(features) < batch_size:
                break
            offset += len(features)
        except Exception as e:
            logger.error(f"Error fetching port database: {e}")
            break

    df = pd.DataFrame(records)
    df.to_csv(output_path, index=False)
    logger.info(f"Saved {len(df)} global port metadata records to {output_path}")
    return df


if __name__ == "__main__":
    fetch_world_port_index()
