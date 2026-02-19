"""Data fetching module for real-time US power prices and grid data."""

import asyncio
import logging
import time
from datetime import datetime, timezone, timedelta
from typing import Any

import aiohttp

from config import EIA_API_KEY, EIA_BASE_URL, ISO_REGIONS

logger = logging.getLogger(__name__)

# Cache for API responses
_cache: dict[str, Any] = {}
_cache_timestamps: dict[str, float] = {}
CACHE_TTL = 300  # 5 minutes


def _is_cache_valid(key: str) -> bool:
    if key not in _cache_timestamps:
        return False
    return (time.time() - _cache_timestamps[key]) < CACHE_TTL


def _set_cache(key: str, data: Any) -> None:
    _cache[key] = data
    _cache_timestamps[key] = time.time()


def _get_cache(key: str) -> Any | None:
    if _is_cache_valid(key):
        return _cache[key]
    return None


async def fetch_eia_rto_region_data(session: aiohttp.ClientSession) -> list[dict]:
    """Fetch hourly demand and generation data from EIA API for all RTO regions."""
    cache_key = "eia_rto_region_data"
    cached = _get_cache(cache_key)
    if cached is not None:
        return cached

    if not EIA_API_KEY:
        logger.warning("No EIA API key configured. Using demo data.")
        return []

    url = f"{EIA_BASE_URL}/electricity/rto/region-data/data/"
    params = {
        "api_key": EIA_API_KEY,
        "frequency": "hourly",
        "data[0]": "value",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": "500",
    }

    try:
        async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=30)) as resp:
            if resp.status == 200:
                data = await resp.json()
                results = data.get("response", {}).get("data", [])
                _set_cache(cache_key, results)
                return results
            else:
                logger.error("EIA API returned status %d", resp.status)
                return []
    except Exception as e:
        logger.error("Error fetching EIA RTO region data: %s", e)
        return []


async def fetch_eia_interchange_data(session: aiohttp.ClientSession) -> list[dict]:
    """Fetch hourly interchange data from EIA API."""
    cache_key = "eia_interchange_data"
    cached = _get_cache(cache_key)
    if cached is not None:
        return cached

    if not EIA_API_KEY:
        return []

    url = f"{EIA_BASE_URL}/electricity/rto/interchange-data/data/"
    params = {
        "api_key": EIA_API_KEY,
        "frequency": "hourly",
        "data[0]": "value",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": "200",
    }

    try:
        async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=30)) as resp:
            if resp.status == 200:
                data = await resp.json()
                results = data.get("response", {}).get("data", [])
                _set_cache(cache_key, results)
                return results
            else:
                return []
    except Exception as e:
        logger.error("Error fetching EIA interchange data: %s", e)
        return []


async def fetch_eia_fuel_type_data(session: aiohttp.ClientSession) -> list[dict]:
    """Fetch hourly generation by fuel type from EIA API."""
    cache_key = "eia_fuel_type_data"
    cached = _get_cache(cache_key)
    if cached is not None:
        return cached

    if not EIA_API_KEY:
        return []

    url = f"{EIA_BASE_URL}/electricity/rto/fuel-type-data/data/"
    params = {
        "api_key": EIA_API_KEY,
        "frequency": "hourly",
        "data[0]": "value",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": "500",
    }

    try:
        async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=30)) as resp:
            if resp.status == 200:
                data = await resp.json()
                results = data.get("response", {}).get("data", [])
                _set_cache(cache_key, results)
                return results
            else:
                return []
    except Exception as e:
        logger.error("Error fetching EIA fuel type data: %s", e)
        return []


async def fetch_eia_spot_prices(session: aiohttp.ClientSession) -> list[dict]:
    """Fetch wholesale spot prices from EIA (ICE data)."""
    cache_key = "eia_spot_prices"
    cached = _get_cache(cache_key)
    if cached is not None:
        return cached

    if not EIA_API_KEY:
        return []

    url = f"{EIA_BASE_URL}/electricity/rto/daily-region-data/data/"
    params = {
        "api_key": EIA_API_KEY,
        "frequency": "daily",
        "data[0]": "value",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": "200",
    }

    try:
        async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=30)) as resp:
            if resp.status == 200:
                data = await resp.json()
                results = data.get("response", {}).get("data", [])
                _set_cache(cache_key, results)
                return results
            else:
                return []
    except Exception as e:
        logger.error("Error fetching EIA spot prices: %s", e)
        return []


def process_region_data(raw_data: list[dict]) -> dict:
    """Process raw EIA region data into a structured format for the dashboard."""
    regions: dict[str, dict] = {}

    for row in raw_data:
        respondent = row.get("respondent", "")
        if respondent not in ISO_REGIONS:
            continue

        if respondent not in regions:
            region_info = ISO_REGIONS[respondent]
            regions[respondent] = {
                "id": respondent,
                "name": region_info["name"],
                "full_name": region_info["full_name"],
                "lat": region_info["lat"],
                "lon": region_info["lon"],
                "demand_mw": None,
                "generation_mw": None,
                "interchange_mw": None,
                "demand_forecast_mw": None,
                "period": None,
                "history": [],
            }

        data_type = row.get("type", "")
        value = row.get("value")
        period = row.get("period", "")

        if value is not None:
            try:
                value = float(value)
            except (ValueError, TypeError):
                continue

        region = regions[respondent]
        if region["period"] is None:
            region["period"] = period

        # Only use the latest data point for the summary
        if period == region["period"]:
            if data_type == "D":
                region["demand_mw"] = value
            elif data_type == "NG":
                region["generation_mw"] = value
            elif data_type == "TI":
                region["interchange_mw"] = value
            elif data_type == "DF":
                region["demand_forecast_mw"] = value

    return regions


def process_fuel_mix(raw_data: list[dict]) -> dict:
    """Process fuel type data into fuel mix summaries per region."""
    fuel_mix: dict[str, dict[str, float]] = {}

    for row in raw_data:
        respondent = row.get("respondent", "")
        if respondent not in ISO_REGIONS:
            continue

        fuel_type = row.get("fueltype", "")
        value = row.get("value")

        if value is None:
            continue
        try:
            value = float(value)
        except (ValueError, TypeError):
            continue

        if respondent not in fuel_mix:
            fuel_mix[respondent] = {}

        # Map fuel type codes to readable names
        fuel_names = {
            "SUN": "Solar",
            "WND": "Wind",
            "WAT": "Hydro",
            "NG": "Natural Gas",
            "NUC": "Nuclear",
            "COL": "Coal",
            "OIL": "Oil",
            "OTH": "Other",
            "UNK": "Unknown",
        }
        readable_name = fuel_names.get(fuel_type, fuel_type)

        if readable_name not in fuel_mix[respondent]:
            fuel_mix[respondent][readable_name] = 0
        fuel_mix[respondent][readable_name] += value

    return fuel_mix


def generate_demo_data() -> dict:
    """Generate realistic demo data when no API key is configured."""
    import random

    now = datetime.now(timezone.utc)
    hour = now.hour

    # Simulate price patterns based on time of day
    base_prices = {
        "CISO": 45.0, "ERCO": 35.0, "ISNE": 55.0, "MISO": 30.0,
        "NYIS": 50.0, "PJM": 40.0, "SWPP": 28.0, "NW": 25.0,
        "SE": 38.0, "FLA": 42.0, "CAR": 36.0, "TEN": 32.0,
    }

    # Time-of-day multiplier (peak hours cost more)
    if 7 <= hour <= 11:
        multiplier = 1.3  # Morning ramp
    elif 12 <= hour <= 17:
        multiplier = 1.5  # Afternoon peak
    elif 18 <= hour <= 21:
        multiplier = 1.8  # Evening peak
    else:
        multiplier = 0.7  # Off-peak

    regions = {}
    for region_id, info in ISO_REGIONS.items():
        base_price = base_prices.get(region_id, 35.0)
        price = base_price * multiplier * random.uniform(0.85, 1.15)

        # Simulate demand based on region size
        base_demands = {
            "CISO": 28000, "ERCO": 45000, "ISNE": 14000, "MISO": 62000,
            "NYIS": 18000, "PJM": 85000, "SWPP": 25000, "NW": 22000,
            "SE": 35000, "FLA": 24000, "CAR": 20000, "TEN": 16000,
        }
        base_demand = base_demands.get(region_id, 20000)
        demand = base_demand * multiplier * random.uniform(0.9, 1.1)
        generation = demand * random.uniform(0.98, 1.05)
        interchange = generation - demand

        # Generate 24-hour price history
        history = []
        for h in range(24):
            hist_time = now.replace(hour=h, minute=0, second=0, microsecond=0)
            if 7 <= h <= 11:
                h_mult = 1.3
            elif 12 <= h <= 17:
                h_mult = 1.5
            elif 18 <= h <= 21:
                h_mult = 1.8
            else:
                h_mult = 0.7
            hist_price = base_price * h_mult * random.uniform(0.9, 1.1)
            history.append({
                "time": hist_time.strftime("%Y-%m-%dT%H:00"),
                "price": round(hist_price, 2),
                "demand": round(base_demand * h_mult * random.uniform(0.92, 1.08)),
            })

        regions[region_id] = {
            "id": region_id,
            "name": info["name"],
            "full_name": info["full_name"],
            "lat": info["lat"],
            "lon": info["lon"],
            "price_per_mwh": round(price, 2),
            "demand_mw": round(demand),
            "generation_mw": round(generation),
            "interchange_mw": round(interchange),
            "demand_forecast_mw": round(demand * random.uniform(0.98, 1.02)),
            "period": now.strftime("%Y-%m-%dT%H:00"),
            "price_change_pct": round(random.uniform(-15, 15), 1),
            "history": history,
            "fuel_mix": _generate_demo_fuel_mix(region_id),
        }

    return {
        "regions": regions,
        "timestamp": now.isoformat(),
        "is_demo": True,
        "summary": _calculate_summary(regions),
    }


def _generate_demo_fuel_mix(region_id: str) -> dict[str, float]:
    """Generate realistic fuel mix percentages for demo data."""
    mixes = {
        "CISO": {"Solar": 25, "Wind": 10, "Natural Gas": 35, "Hydro": 12, "Nuclear": 8, "Other": 10},
        "ERCO": {"Wind": 28, "Natural Gas": 42, "Solar": 8, "Nuclear": 10, "Coal": 10, "Other": 2},
        "ISNE": {"Natural Gas": 50, "Nuclear": 25, "Wind": 8, "Hydro": 7, "Solar": 5, "Other": 5},
        "MISO": {"Wind": 20, "Natural Gas": 30, "Coal": 22, "Nuclear": 18, "Other": 10},
        "NYIS": {"Natural Gas": 40, "Nuclear": 25, "Hydro": 20, "Wind": 8, "Other": 7},
        "PJM": {"Natural Gas": 38, "Nuclear": 30, "Coal": 15, "Wind": 8, "Solar": 4, "Other": 5},
        "SWPP": {"Wind": 40, "Natural Gas": 30, "Coal": 18, "Hydro": 5, "Other": 7},
        "NW": {"Hydro": 45, "Wind": 15, "Natural Gas": 20, "Nuclear": 8, "Coal": 7, "Other": 5},
        "SE": {"Natural Gas": 40, "Nuclear": 25, "Coal": 20, "Hydro": 8, "Solar": 4, "Other": 3},
        "FLA": {"Natural Gas": 55, "Nuclear": 20, "Solar": 12, "Coal": 8, "Other": 5},
        "CAR": {"Nuclear": 35, "Natural Gas": 30, "Coal": 15, "Hydro": 8, "Solar": 7, "Other": 5},
        "TEN": {"Nuclear": 30, "Natural Gas": 25, "Hydro": 20, "Coal": 15, "Wind": 5, "Other": 5},
    }
    return mixes.get(region_id, {"Natural Gas": 40, "Coal": 20, "Nuclear": 20, "Other": 20})


def _calculate_summary(regions: dict) -> dict:
    """Calculate national summary statistics."""
    prices = [r["price_per_mwh"] for r in regions.values() if r.get("price_per_mwh")]
    demands = [r["demand_mw"] for r in regions.values() if r.get("demand_mw")]

    return {
        "avg_price": round(sum(prices) / len(prices), 2) if prices else 0,
        "min_price": round(min(prices), 2) if prices else 0,
        "max_price": round(max(prices), 2) if prices else 0,
        "total_demand_gw": round(sum(demands) / 1000, 1) if demands else 0,
        "total_regions": len(regions),
        "cheapest_region": min(regions.values(), key=lambda r: r.get("price_per_mwh", 999))["name"] if regions else "",
        "most_expensive_region": max(regions.values(), key=lambda r: r.get("price_per_mwh", 0))["name"] if regions else "",
    }


async def fetch_all_data(session: aiohttp.ClientSession) -> dict:
    """Fetch all data sources and combine into dashboard payload."""
    if not EIA_API_KEY:
        return generate_demo_data()

    # Fetch all data concurrently
    region_data, fuel_data, spot_data = await asyncio.gather(
        fetch_eia_rto_region_data(session),
        fetch_eia_fuel_type_data(session),
        fetch_eia_spot_prices(session),
        return_exceptions=True,
    )

    # Handle errors
    if isinstance(region_data, Exception):
        logger.error("Error fetching region data: %s", region_data)
        region_data = []
    if isinstance(fuel_data, Exception):
        fuel_data = []
    if isinstance(spot_data, Exception):
        spot_data = []

    # If no data was returned, fall back to demo
    if not region_data:
        return generate_demo_data()

    regions = process_region_data(region_data)
    fuel_mix = process_fuel_mix(fuel_data) if fuel_data else {}

    # Enrich with fuel mix
    for region_id, mix in fuel_mix.items():
        if region_id in regions:
            regions[region_id]["fuel_mix"] = mix

    # Add estimated prices based on demand/supply ratio
    for region_id, region in regions.items():
        demand = region.get("demand_mw") or 0
        generation = region.get("generation_mw") or 0
        if demand > 0 and generation > 0:
            ratio = demand / generation
            # Price estimation based on supply/demand ratio
            base = 35.0
            region["price_per_mwh"] = round(base * (ratio ** 3) * 1.1, 2)
            region["price_change_pct"] = round((ratio - 1.0) * 100, 1)
        else:
            region["price_per_mwh"] = None
            region["price_change_pct"] = None

    now = datetime.now(timezone.utc)
    return {
        "regions": regions,
        "timestamp": now.isoformat(),
        "is_demo": False,
        "summary": _calculate_summary(regions),
    }
