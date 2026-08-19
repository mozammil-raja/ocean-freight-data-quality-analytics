"""
Optimized PortWatch ArcGIS REST API Ingestion Module.
Pulls daily port activity and chokepoint transit volumes for focal strategic trade corridors.
"""

import logging
import sys
import time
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
    PORTWATCH_DAILY_CHOKEPOINTS_URL,
    PORTWATCH_DAILY_PORTS_URL,
    RAW_DATA_DIR,
    TARGET_PORTS,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


@retry(
    stop=stop_after_attempt(API_MAX_RETRIES),
    wait=wait_exponential(multiplier=API_BACKOFF_FACTOR, min=2, max=10),
    retry=retry_if_exception_type((requests.RequestException, ConnectionError, TimeoutError)),
    reraise=True,
)
def _fetch_arcgis_batch(url: str, where_clause: str, offset: int, limit: int) -> dict:
    """Fetch a single paginated batch from ArcGIS FeatureServer."""
    params = {
        "where": where_clause,
        "outFields": "*",
        "returnGeometry": "false",
        "f": "json",
        "resultOffset": offset,
        "resultRecordCount": limit,
    }
    response = requests.get(url, params=params, timeout=API_TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def _has_more_records(payload: dict, batch_size: int, current_batch_features: list[dict]) -> bool:
    """
    Safely determine whether additional paginated records remain.
    Uses ArcGIS 'exceededTransferLimit' metadata flag when available,
    otherwise compares the current batch feature count against the requested limit.
    """
    if payload.get("exceededTransferLimit", False):
        return True
    # Some ArcGIS FeatureServers don't set exceededTransferLimit; fall back
    # to comparing returned count against the requested batch limit.
    return len(current_batch_features) >= batch_size


def _extract_features(payload: dict) -> list[dict]:
    """Safely extract feature attributes from an ArcGIS JSON response."""
    features = payload.get("features", [])
    return [item.get("attributes", {}) for item in features if isinstance(item, dict)]


def fetch_portwatch_daily_ports(
    target_ports: list[dict] | None = None,
    start_year: int = 2022,
    end_year: int = 2024,
    output_path: Path | None = None,
) -> pd.DataFrame:
    """
    Fetch daily port calls and trade metrics for focal ports + strategic corridors (2022-2024).
    """
    if target_ports is None:
        target_ports = TARGET_PORTS

    if output_path is None:
        output_path = RAW_DATA_DIR / "portwatch_daily.csv"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    port_ids = [p["portid"] for p in target_ports]
    port_ids_str = ", ".join([f"'{pid}'" for pid in port_ids])

    # Query all Indian ports (full national corridor) PLUS all focal global hub ports
    where_clause = f"(ISO3 = 'IND' OR portid IN ({port_ids_str})) AND year >= {start_year} AND year <= {end_year}"
    logger.info(f"Querying PortWatch Daily Ports: {where_clause}")

    all_records = []
    offset = 0
    batch_size = API_BATCH_SIZE

    while True:
        logger.info(f"Fetching ports batch offset {offset}...")
        try:
            payload = _fetch_arcgis_batch(
                PORTWATCH_DAILY_PORTS_URL, where_clause, offset=offset, limit=batch_size
            )
        except Exception as e:
            logger.error(f"Error fetching batch at offset {offset}: {e}")
            break

        features = _extract_features(payload)
        if not features:
            logger.info("No more records returned from API.")
            break

        all_records.extend(features)
        logger.info(f"Fetched {len(features)} records. Total: {len(all_records)}")

        if not _has_more_records(payload, batch_size, features):
            break

        offset += len(features)
        time.sleep(0.1)

    if not all_records:
        logger.warning("No records returned from PortWatch API query.")
        df = pd.DataFrame()
    else:
        df = pd.DataFrame(all_records)
        if "date" in df.columns:
            sample_val = df["date"].dropna().iloc[0] if not df["date"].dropna().empty else None
            if isinstance(sample_val, (int, float)) and sample_val > 10000000000:
                df["date"] = pd.to_datetime(df["date"], unit="ms").dt.strftime("%Y-%m-%d")
            else:
                df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")

        df.to_csv(output_path, index=False)
        logger.info(f"Successfully saved {len(df)} records to {output_path}")

    return df


def fetch_portwatch_daily_chokepoints(
    start_year: int = 2022,
    end_year: int = 2024,
    output_path: Path | None = None,
) -> pd.DataFrame:
    """Fetch daily transit calls and volume across major maritime chokepoints."""
    if output_path is None:
        output_path = RAW_DATA_DIR / "portwatch_chokepoints.csv"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    where_clause = f"year >= {start_year} AND year <= {end_year}"
    logger.info(f"Querying PortWatch Daily Chokepoints: {where_clause}")

    all_records = []
    offset = 0
    batch_size = API_BATCH_SIZE

    while True:
        logger.info(f"Fetching chokepoints batch offset {offset}...")
        try:
            payload = _fetch_arcgis_batch(
                PORTWATCH_DAILY_CHOKEPOINTS_URL, where_clause, offset=offset, limit=batch_size
            )
        except Exception as e:
            logger.error(f"Error fetching chokepoints at offset {offset}: {e}")
            break

        features = _extract_features(payload)
        if not features:
            break

        all_records.extend(features)

        logger.info(f"Fetched {len(features)} chokepoint records. Total: {len(all_records)}")

        if not _has_more_records(payload, batch_size, features):
            break

        offset += len(features)
        time.sleep(0.1)

    if not all_records:
        logger.warning("No chokepoint records returned.")
        df = pd.DataFrame()
    else:
        df = pd.DataFrame(all_records)
        if "date" in df.columns:
            sample_val = df["date"].dropna().iloc[0] if not df["date"].dropna().empty else None
            if isinstance(sample_val, (int, float)) and sample_val > 10000000000:
                df["date"] = pd.to_datetime(df["date"], unit="ms").dt.strftime("%Y-%m-%d")
            else:
                df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")

        df.to_csv(output_path, index=False)
        logger.info(f"Successfully saved {len(df)} chokepoint records to {output_path}")

    return df


if __name__ == "__main__":
    logger.info("Starting optimized PortWatch data ingestion...")
    ports_df = fetch_portwatch_daily_ports()
    chokepoints_df = fetch_portwatch_daily_chokepoints()
    logger.info("PortWatch ingestion complete.")
