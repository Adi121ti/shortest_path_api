import os
import json
import math
import ssl
import time
import urllib3
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.ssl_ import create_urllib3_context

# Disable SSL warnings for development
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Custom adapter to handle SSL issues on macOS
class SSLAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        ctx = create_urllib3_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        kwargs['ssl_context'] = ctx
        return super().init_poolmanager(*args, **kwargs)

BASE_DIR = Path(__file__).resolve().parent.parent
FUEL_PRICE_FILE = BASE_DIR / "data" / "fuel_prices.json"
TRUCKSTOP_COORDS_FILE = BASE_DIR / "data" / "truckstop_coords.json"
GEOCODE_CACHE_FILE = BASE_DIR / "data" / "geocode_cache.json"

DEFAULT_FUEL_PRICE = 3.85
VEHICLE_RANGE_MILES = 500
FUEL_EFFICIENCY_MPG = 10

# Default to real API usage; enable demo for local testing only
DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"

DEMO_ROUTES = {
    ("chicago", "detroit"): {
        "distance_miles": 283,
        "duration_minutes": 270,
        "start_lat": 41.8755616,
        "start_lon": -87.6244212,
        "end_lat": 42.3315509,
        "end_lon": -83.0466403,
        "geometry": {
            "type": "LineString",
            "coordinates": [
                [-87.6244212, 41.8755616],
                [-85.0000, 42.0000],
                [-83.0466403, 42.3315509]
            ]
        }
    },
    ("new york", "los angeles"): {
        "distance_miles": 2789,
        "duration_minutes": 2640,
        "start_lat": 40.7127837,
        "start_lon": -74.0059413,
        "end_lat": 34.0522342,
        "end_lon": -118.2436849,
        "geometry": {
            "type": "LineString",
            "coordinates": [
                [-74.0059413, 40.7127837],
                [-100, 39],
                [-118.2436849, 34.0522342]
            ]
        }
    }
}


def load_fuel_price():
    """Load default fuel price from data file."""
    if FUEL_PRICE_FILE.exists():
        try:
            with open(FUEL_PRICE_FILE, "r", encoding="utf-8") as fp:
                data = json.load(fp)
            # Support both old format and new format
            if "default_price" in data:
                return float(data.get("default_price", DEFAULT_FUEL_PRICE))
            elif "regular_gas_per_gallon" in data:
                return float(data.get("regular_gas_per_gallon", DEFAULT_FUEL_PRICE))
        except (ValueError, OSError):
            pass
    return DEFAULT_FUEL_PRICE


def load_truckstops():
    """Load truckstop data with location-specific prices."""
    if FUEL_PRICE_FILE.exists():
        try:
            with open(FUEL_PRICE_FILE, "r", encoding="utf-8") as fp:
                data = json.load(fp)
            return data.get("truckstops", [])
        except (ValueError, OSError):
            pass
    return []


_truckstops_cache = None
_truckstop_coords_cache = None
_geocode_cache = {}

FALLBACK_GEOCODES = {
    "chicago,il": (41.8755616, -87.6244212),
    "detroit,mi": (42.3315509, -83.0466403),
    "new york,ny": (40.7127837, -74.0059413),
    "los angeles,ca": (34.0522342, -118.2436849),
    "ashley,in": (40.3095, -86.0614),
}


def load_geocode_cache():
    global _geocode_cache
    if _geocode_cache:
        return _geocode_cache

    if GEOCODE_CACHE_FILE.exists():
        try:
            with open(GEOCODE_CACHE_FILE, "r", encoding="utf-8") as fp:
                _geocode_cache = json.load(fp)
                return _geocode_cache
        except (ValueError, OSError):
            pass

    _geocode_cache = {}
    return _geocode_cache


def save_geocode_cache():
    try:
        with open(GEOCODE_CACHE_FILE, "w", encoding="utf-8") as fp:
            json.dump(_geocode_cache, fp, indent=2)
    except OSError:
        pass


def load_truckstop_coords():
    global _truckstop_coords_cache
    if _truckstop_coords_cache is not None:
        return _truckstop_coords_cache

    load_geocode_cache()
    if TRUCKSTOP_COORDS_FILE.exists():
        try:
            with open(TRUCKSTOP_COORDS_FILE, "r", encoding="utf-8") as fp:
                _truckstop_coords_cache = json.load(fp)
                return _truckstop_coords_cache
        except (ValueError, OSError):
            pass

    coords = {}
    truckstops = load_truckstops()
    for stop in truckstops:
        stop_key = f"{stop['city']}, {stop['state']}".strip()
        cache_key = stop_key.lower()
        if cache_key in _geocode_cache:
            coords[stop_key] = _geocode_cache[cache_key]
        elif cache_key in FALLBACK_GEOCODES:
            coords[stop_key] = list(FALLBACK_GEOCODES[cache_key])

    _truckstop_coords_cache = coords
    return _truckstop_coords_cache


def find_nearest_truckstop(lat, lon):
    """Find the nearest truckstop to the given coordinates."""
    truckstops = load_truckstops()
    if not truckstops:
        return None

    coords = load_truckstop_coords()
    if not coords:
        return None

    min_distance = float("inf")
    nearest = None

    for stop in truckstops:
        stop_key = f"{stop['city']}, {stop['state']}"
        if stop_key not in coords:
            continue

        stop_lat, stop_lon = coords[stop_key]
        distance = haversine((lat, lon), (stop_lat, stop_lon))
        if distance < min_distance:
            min_distance = distance
            nearest = stop

    return nearest


_geocode_cache = {}


def geocode_location(location):
    load_geocode_cache()
    normalized = location.strip().lower()
    if normalized in _geocode_cache:
        return tuple(_geocode_cache[normalized])

    if DEMO_MODE:
        demo_coords = {
            "chicago": (41.8755616, -87.6244212),
            "detroit": (42.3315509, -83.0466403),
            "new york": (40.7127837, -74.0059413),
            "los angeles": (34.0522342, -118.2436849),
        }
        location_lower = normalized.split(",")[0].strip()
        if location_lower in demo_coords:
            lat, lon = demo_coords[location_lower]
            _geocode_cache[normalized] = [lat, lon]
            save_geocode_cache()
            return lat, lon

    # Try Photon geocoding first, which is often more reliable for free usage.
    photon_url = "https://photon.komoot.io/api/"
    photon_params = {
        "q": location,
        "limit": 1,
    }
    headers = {"User-Agent": "route-fuel-api/1.0"}
    try:
        response = requests.get(photon_url, params=photon_params, headers=headers, timeout=15)
        if response.status_code == 200:
            data = response.json()
            features = data.get("features", [])
            if features:
                lon, lat = features[0]["geometry"]["coordinates"]
                _geocode_cache[normalized] = [lat, lon]
                save_geocode_cache()
                return lat, lon
        elif response.status_code == 429:
            # Avoid Nominatim fallback on rate limit; use local fallback instead.
            if normalized in FALLBACK_GEOCODES:
                lat, lon = FALLBACK_GEOCODES[normalized]
                _geocode_cache[normalized] = [lat, lon]
                save_geocode_cache()
                return lat, lon
            raise ValueError("Rate limited by Photon geocoding service")
    except requests.RequestException:
        pass

    # Fallback to Nominatim only if Photon fails for non-rate-limit reasons.
    nominatim_url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": location,
        "format": "json",
        "limit": 1,
        "countrycodes": "us",
    }
    session = requests.Session()
    session.mount("https://", SSLAdapter())
    try:
        response = session.get(nominatim_url, params=params, headers=headers, timeout=15, verify=False)
        response.raise_for_status()
        results = response.json()
        if results:
            first = results[0]
            lat, lon = float(first["lat"]), float(first["lon"])
            _geocode_cache[normalized] = [lat, lon]
            save_geocode_cache()
            return lat, lon
    except requests.RequestException:
        pass

    if normalized in FALLBACK_GEOCODES:
        lat, lon = FALLBACK_GEOCODES[normalized]
        _geocode_cache[normalized] = [lat, lon]
        save_geocode_cache()
        return lat, lon

    raise ValueError(f"Could not geocode location: {location}")


def query_route(start_lat, start_lon, end_lat, end_lon):
    # Check for demo data first
    if DEMO_MODE:
        for (start_city, end_city), demo_data in DEMO_ROUTES.items():
            # Simple match based on coordinates proximity
            if (abs(demo_data["start_lat"] - start_lat) < 1 and 
                abs(demo_data["start_lon"] - start_lon) < 1):
                return {
                    "distance_miles": demo_data["distance_miles"],
                    "duration_minutes": demo_data["duration_minutes"],
                    "geometry": demo_data["geometry"],
                }
    
    source = f"{start_lon},{start_lat}"
    target = f"{end_lon},{end_lat}"
    # Use HTTP for OSRM to avoid macOS/LibreSSL HTTPS handshake failures in local Python.
    url = f"http://router.project-osrm.org/route/v1/driving/{source};{target}"
    params = {
        "overview": "full",
        "geometries": "geojson",
        "annotations": "distance,duration",
    }
    
    session = requests.Session()
    response = session.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()
    if data.get("code") != "Ok" or not data.get("routes"):
        raise ValueError("Routing service returned no valid route.")
    route = data["routes"][0]
    geometry = route["geometry"]
    return {
        "distance_miles": route["distance"] * 0.000621371,
        "duration_minutes": route["duration"] / 60.0,
        "geometry": geometry,
    }


def haversine(a, b):
    lat1, lon1 = a
    lat2, lon2 = b
    radius = 3958.756
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    sin_lat = math.sin(dlat / 2.0)
    sin_lon = math.sin(dlon / 2.0)
    h = sin_lat ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * sin_lon ** 2
    return 2 * radius * math.asin(math.sqrt(h))


def route_distance_segments(coordinates):
    distances = []
    for i in range(len(coordinates) - 1):
        lon_a, lat_a = coordinates[i]
        lon_b, lat_b = coordinates[i + 1]
        distances.append(haversine((lat_a, lon_a), (lat_b, lon_b)))
    return distances


def interpolate_route_stops(geometry, stop_miles):
    coordinates = geometry["coordinates"]
    segment_lengths = route_distance_segments(coordinates)
    total_distance = sum(segment_lengths)
    if total_distance < 0.1:
        return []

    stops = []
    target_distances = sorted(stop_miles)
    current_target = 0
    cumulative = 0.0
    coord_index = 0

    while current_target < len(target_distances) and coord_index < len(segment_lengths):
        segment = segment_lengths[coord_index]
        next_cumulative = cumulative + segment
        while (
            current_target < len(target_distances)
            and target_distances[current_target] <= next_cumulative
        ):
            ratio = (target_distances[current_target] - cumulative) / segment
            lon_a, lat_a = coordinates[coord_index]
            lon_b, lat_b = coordinates[coord_index + 1]
            lat = lat_a + (lat_b - lat_a) * ratio
            lon = lon_a + (lon_b - lon_a) * ratio
            stops.append({"lat": lat, "lon": lon})
            current_target += 1
        cumulative = next_cumulative
        coord_index += 1

    return stops


def build_fuel_stops(distance_miles, geometry):
    if distance_miles <= VEHICLE_RANGE_MILES:
        return []
    stop_count = math.floor(distance_miles / VEHICLE_RANGE_MILES)
    stop_distances = [VEHICLE_RANGE_MILES * i for i in range(1, stop_count + 1)]
    stops = interpolate_route_stops(geometry, stop_distances)
    
    result = []
    for idx, stop in enumerate(stops):
        stop_info = {
            "index": idx + 1,
            "distance_from_start_miles": stop_distances[idx],
            "location": stop,
            "recommended_fuel_gallons": VEHICLE_RANGE_MILES / FUEL_EFFICIENCY_MPG,
        }
        
        # Find nearby truckstop with pricing
        nearby_stop = find_nearest_truckstop(stop["lat"], stop["lon"])
        if nearby_stop:
            stop_info["nearby_truckstop"] = {
                "name": nearby_stop["name"],
                "city": nearby_stop["city"],
                "state": nearby_stop["state"],
                "address": nearby_stop["address"],
                "fuel_price_per_gallon": nearby_stop["retail_price"],
            }
        
        result.append(stop_info)
    
    return result


def estimate_fuel_cost(distance_miles, fuel_price):
    gallons = distance_miles / FUEL_EFFICIENCY_MPG
    return {
        "fuel_needed_gallons": round(gallons, 2),
        "fuel_price_per_gallon": fuel_price,
        "total_fuel_cost_usd": round(gallons * fuel_price, 2),
    }
