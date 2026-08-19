"""
Global Configuration & Settings for Ocean Freight Data Quality & Analytics Pipeline.
Supports live environment variable loading (.env) with robust defaults.
"""

import os
from pathlib import Path

# Try loading .env if python-dotenv is installed
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Base Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", PROJECT_ROOT / "data"))
RAW_DATA_DIR = Path(os.getenv("RAW_DATA_DIR", DATA_DIR / "raw"))
INTERIM_DATA_DIR = Path(os.getenv("INTERIM_DATA_DIR", DATA_DIR / "interim"))
PROCESSED_DATA_DIR = Path(os.getenv("PROCESSED_DATA_DIR", DATA_DIR / "processed"))
DOCS_DIR = PROJECT_ROOT / "docs"

# Database Configuration
DB_PATH = Path(os.getenv("DB_PATH", PROCESSED_DATA_DIR / "shipment_analytics.db"))

# Ingestion Configuration: IMF PortWatch ArcGIS REST API FeatureServers
PORTWATCH_DAILY_PORTS_URL = os.getenv(
    "PORTWATCH_DAILY_PORTS_URL",
    "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/ArcGIS/rest/services/Daily_Ports_Data/FeatureServer/0/query"
)

PORTWATCH_DAILY_CHOKEPOINTS_URL = os.getenv(
    "PORTWATCH_DAILY_CHOKEPOINTS_URL",
    "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/ArcGIS/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query"
)

PORTWATCH_PORTS_DB_URL = os.getenv(
    "PORTWATCH_PORTS_DB_URL",
    "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/ArcGIS/rest/services/PortWatch_ports_database/FeatureServer/0/query"
)

PORTWATCH_CHOKEPOINTS_DB_URL = os.getenv(
    "PORTWATCH_CHOKEPOINTS_DB_URL",
    "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/ArcGIS/rest/services/PortWatch_chokepoints_database/FeatureServer/0/query"
)

PORTWATCH_DISRUPTIONS_URL = os.getenv(
    "PORTWATCH_DISRUPTIONS_URL",
    "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/ArcGIS/rest/services/portwatch_disruptions_database/FeatureServer/0/query"
)

# Global Disaster Alert and Coordination System (GDACS) API Endpoint
GDACS_EVENTS_API_URL = os.getenv(
    "GDACS_EVENTS_API_URL",
    "https://www.gdacs.org/gdacsapi/api/events/geteventlist/MET"
)

# Raw Data Artifacts
PORTS_DAILY_CSV = RAW_DATA_DIR / "portwatch_daily.csv"
CHOKEPOINTS_DAILY_CSV = RAW_DATA_DIR / "portwatch_chokepoints.csv"
PORTS_META_CSV = RAW_DATA_DIR / "portwatch_ports_meta.csv"
CHOKEPOINTS_META_CSV = RAW_DATA_DIR / "portwatch_chokepoints_meta.csv"
DISRUPTIONS_CSV = RAW_DATA_DIR / "portwatch_disruptions_full.csv"
GDACS_EVENTS_CSV = RAW_DATA_DIR / "gdacs_events_raw.csv"

# Ingestion Parameters & Filters
DEFAULT_START_DATE = os.getenv("DEFAULT_START_DATE", "2022-01-01")
DEFAULT_END_DATE = os.getenv("DEFAULT_END_DATE", "2024-12-31")

# Target Strategic Corridor Countries (ISO3 codes)
TARGET_ISO3_COUNTRIES = [
    "IND",  # India
    "CHN",  # China
    "NLD",  # Netherlands
    "BEL",  # Belgium
    "DEU",  # Germany
    "SGP",  # Singapore
    "ARE",  # UAE
    "USA",  # United States
]

# Major Monitored Strategic Ports
TARGET_PORTS = [
    {"portid": "port1014", "portname": "Jawaharlal Nehru (Nhava Sheva)", "iso3": "IND", "locode": "INNSA"},
    {"portid": "port1012", "portname": "Mundra", "iso3": "IND", "locode": "INMUN"},
    {"portid": "port1008", "portname": "Chennai (Madras)", "iso3": "IND", "locode": "INMAA"},
    {"portid": "port1016", "portname": "Kolkata (Calcutta)", "iso3": "IND", "locode": "INCCU"},
    {"portid": "port1011", "portname": "Cochin (Kochi)", "iso3": "IND", "locode": "INCOK"},
    {"portid": "port1005", "portname": "Visakhapatnam", "iso3": "IND", "locode": "INVTZ"},
    {"portid": "port1009", "portname": "Tuticorin", "iso3": "IND", "locode": "INTUT"},
    {"portid": "port1013", "portname": "Kandla (Deendayal)", "iso3": "IND", "locode": "INIXY"},
    {"portid": "port857",  "portname": "Shanghai", "iso3": "CHN", "locode": "CNSHA"},
    {"portid": "port843",  "portname": "Ningbo-Zhoushan", "iso3": "CHN", "locode": "CNNGB"},
    {"portid": "port859",  "portname": "Shenzhen", "iso3": "CHN", "locode": "CNSZX"},
    {"portid": "port836",  "portname": "Guangzhou", "iso3": "CHN", "locode": "CNGZG"},
    {"portid": "port848",  "portname": "Qingdao", "iso3": "CHN", "locode": "CNTAO"},
    {"portid": "port615",  "portname": "Rotterdam", "iso3": "NLD", "locode": "NLRTM"},
    {"portid": "port595",  "portname": "Antwerp", "iso3": "BEL", "locode": "BEANR"},
    {"portid": "port586",  "portname": "Hamburg", "iso3": "DEU", "locode": "DEHAM"},
    {"portid": "port915",  "portname": "Singapore", "iso3": "SGP", "locode": "SGSIN"},
    {"portid": "port766",  "portname": "Jebel Ali (Dubai)", "iso3": "ARE", "locode": "AEJEA"},
    {"portid": "port18",   "portname": "Los Angeles", "iso3": "USA", "locode": "USLAX"},
    {"portid": "port19",   "portname": "Long Beach", "iso3": "USA", "locode": "USLGB"},
    {"portid": "port23",   "portname": "New York / New Jersey", "iso3": "USA", "locode": "USNYC"},
]

# Strategic Maritime Chokepoints
TARGET_CHOKEPOINTS = [
    {"chokepoint_id": "chokepoint1", "name": "Suez Canal"},
    {"chokepoint_id": "chokepoint2", "name": "Panama Canal"},
    {"chokepoint_id": "chokepoint3", "name": "Bab el-Mandeb Strait"},
    {"chokepoint_id": "chokepoint4", "name": "Strait of Hormuz"},
    {"chokepoint_id": "chokepoint5", "name": "Strait of Malacca"},
    {"chokepoint_id": "chokepoint6", "name": "Cape of Good Hope"},
]

# Data Quality & Anomaly Thresholds
DQ_SETTINGS = {
    "zscore_threshold": float(os.getenv("ZSCORE_THRESHOLD", "2.5")),
    "iqr_multiplier": float(os.getenv("IQR_MULTIPLIER", "1.5")),
    "rolling_window_days_short": int(os.getenv("ROLLING_WINDOW_SHORT", "7")),
    "rolling_window_days_long": int(os.getenv("ROLLING_WINDOW_LONG", "30")),
    "min_valid_portcalls": 0,
    "max_consecutive_missing_days_alert": 3,
}

# API Fetch Settings
API_BATCH_SIZE = int(os.getenv("API_BATCH_SIZE", "2000"))
API_MAX_RETRIES = int(os.getenv("API_MAX_RETRIES", "3"))
API_BACKOFF_FACTOR = float(os.getenv("API_BACKOFF_FACTOR", "2"))
API_TIMEOUT_SECONDS = int(os.getenv("API_TIMEOUT_SECONDS", "30"))
