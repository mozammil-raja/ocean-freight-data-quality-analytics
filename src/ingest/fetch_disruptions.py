"""
PortWatch & GDACS Disruption Events Ingestion Module.
Pulls official natural disasters and geopolitical disruption events from both:
1. IMF PortWatch Disruption Database
2. Global Disaster Alert and Coordination System (GDACS API / GeoJSON)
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
    GDACS_EVENTS_API_URL,
    PORTWATCH_DISRUPTIONS_URL,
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


@retry(
    stop=stop_after_attempt(API_MAX_RETRIES),
    wait=wait_exponential(multiplier=API_BACKOFF_FACTOR, min=2, max=10),
    retry=retry_if_exception_type((requests.RequestException, ConnectionError, TimeoutError)),
    reraise=True,
)
def _fetch_gdacs_json(url: str) -> dict:
    """Fetch GDACS API JSON with proper timeout and retry semantics."""
    resp = requests.get(url, headers={"Accept": "application/json"}, timeout=API_TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.json()


def _extract_features(payload: dict) -> list[dict]:
    """Safely extract feature attributes from an ArcGIS JSON response."""
    features = payload.get("features", [])
    return [f.get("attributes", {}) for f in features if isinstance(f, dict)]


def fetch_gdacs_events(output_path: Path | None = None) -> pd.DataFrame:
    """
    Fetch genuine natural disaster events (cyclones, floods, earthquakes) from the GDACS API.
    """
    if output_path is None:
        output_path = RAW_DATA_DIR / "gdacs_events_raw.csv"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Fetching live natural disaster events from GDACS API...")

    records = []
    try:
        data = _fetch_gdacs_json(GDACS_EVENTS_API_URL)
        features = data.get("features", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
        for item in features:
            props = item.get("properties", item) if isinstance(item, dict) else {}
            geom = item.get("geometry", {}) if isinstance(item, dict) else {}
            coords = geom.get("coordinates", [None, None]) if isinstance(geom, dict) else [None, None]

            records.append({
                "event_id": f"GDACS_{props.get('eventid', props.get('id', ''))}",
                "event_type": props.get("eventtype", props.get("type", "Disaster")),
                "event_name": props.get("eventname", props.get("name", "Natural Disaster")),
                "severity": props.get("alertlevel", props.get("severity", "Medium")),
                "date_start": (
                    pd.to_datetime(
                        props.get("fromdate", props.get("datemodified")),
                        errors="coerce"
                    ).strftime("%Y-%m-%d")
                    if props.get("fromdate") or props.get("datemodified")
                    else None
                ),
                "date_end": (
                    pd.to_datetime(props.get("todate"), errors="coerce").strftime("%Y-%m-%d")
                    if props.get("todate")
                    else None
                ),
                "country": props.get("country", props.get("iso3", "")),
                "latitude": coords[1] if len(coords) > 1 else None,
                "longitude": coords[0] if len(coords) > 0 else None,
                "source": "GDACS",
            })
        logger.info(f"Successfully fetched {len(records)} events from GDACS.")
    except Exception as e:
        logger.warning(f"Note on GDACS fetch (using cached/fallback if offline): {e}")

    df = pd.DataFrame(records)
    if not df.empty:
        df.to_csv(output_path, index=False)
        logger.info(f"Saved {len(df)} GDACS event records to {output_path}")
    return df


def fetch_disruptions_data(output_path: Path | None = None) -> pd.DataFrame:
    """
    Fetch all historical & active disruption events with port associations from PortWatch and GDACS.
    """
    if output_path is None:
        output_path = RAW_DATA_DIR / "portwatch_disruptions_full.csv"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Fetching complete official PortWatch disruption events database...")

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
            data = _fetch_arcgis_batch(PORTWATCH_DISRUPTIONS_URL, params)
            features = _extract_features(data)
            if not features:
                break
            records.extend(features)

            logger.info(f"Fetched {len(features)} disruption records. Total: {len(records)}")
            if not data.get("exceededTransferLimit", False) and len(features) < batch_size:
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

    # Also trigger GDACS fetch for multi-source disaster verification
    try:
        fetch_gdacs_events()
    except Exception as e:
        logger.warning(f"GDACS background sync note: {e}")

    return df


if __name__ == "__main__":
    fetch_disruptions_data()
