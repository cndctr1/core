"""Configuration for the Power Prices Dashboard."""

import os

# EIA API Configuration
# Get a free API key at https://www.eia.gov/opendata/register.php
EIA_API_KEY = os.environ.get("EIA_API_KEY", "")
EIA_BASE_URL = "https://api.eia.gov/v2"

# Server Configuration
HOST = os.environ.get("DASHBOARD_HOST", "0.0.0.0")
PORT = int(os.environ.get("DASHBOARD_PORT", "8050"))

# Data refresh interval in seconds
REFRESH_INTERVAL = int(os.environ.get("REFRESH_INTERVAL", "300"))  # 5 minutes

# Major US ISO/RTO regions
ISO_REGIONS = {
    "CISO": {"name": "CAISO", "full_name": "California ISO", "state": "CA", "lat": 37.0, "lon": -119.5},
    "ERCO": {"name": "ERCOT", "full_name": "Electric Reliability Council of Texas", "state": "TX", "lat": 31.0, "lon": -97.5},
    "ISNE": {"name": "ISO-NE", "full_name": "ISO New England", "state": "MA", "lat": 42.5, "lon": -71.5},
    "MISO": {"name": "MISO", "full_name": "Midcontinent ISO", "state": "MN", "lat": 40.0, "lon": -89.0},
    "NYIS": {"name": "NYISO", "full_name": "New York ISO", "state": "NY", "lat": 42.5, "lon": -75.5},
    "PJM": {"name": "PJM", "full_name": "PJM Interconnection", "state": "PA", "lat": 40.0, "lon": -77.5},
    "SWPP": {"name": "SPP", "full_name": "Southwest Power Pool", "state": "OK", "lat": 36.0, "lon": -97.0},
    "NW": {"name": "Northwest", "full_name": "Northwest Power Pool", "state": "OR", "lat": 44.0, "lon": -120.5},
    "SE": {"name": "Southeast", "full_name": "Southeast Region", "state": "GA", "lat": 33.0, "lon": -84.0},
    "FLA": {"name": "Florida", "full_name": "Florida Region", "state": "FL", "lat": 28.5, "lon": -82.0},
    "CAR": {"name": "Carolinas", "full_name": "Carolinas Region", "state": "NC", "lat": 35.5, "lon": -79.5},
    "TEN": {"name": "Tennessee", "full_name": "Tennessee Valley Authority", "state": "TN", "lat": 35.5, "lon": -86.5},
}
