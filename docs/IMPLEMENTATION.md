# Route Fuel API — Implementation Details

This document explains the implementation of the Route Fuel API included in this repository.
It describes architecture, key modules, algorithms, and important implementation decisions.

## High-level overview

- The project is a small Django application exposing a single API to compute a driving route between two USA locations, estimate fuel needed, and recommend fuel stops (every 500 miles) using truckstop price data.
- External services used (when not in demo mode):
  - Nominatim (OpenStreetMap) for geocoding
  - OSRM (router.project-osrm.org) for routing
- A demo mode is provided to avoid external network calls during development and tests.

## Project layout (important files)

- `api/views.py` — Main HTTP handler (`route_view`) that accepts `GET` and `POST` (JSON body) requests and returns a JSON response.
- `api/urls.py` — URL routing for the API endpoint (`/api/route/`).
- `api/utils.py` — Core logic: geocoding, routing, distance calculations, fuel cost estimation, and fuel stop placement.
- `data/fuel_prices.json` — Fuel price data and truckstop metadata. The code supports the older flat `regular_gas_per_gallon` format and the newer `truckstops` list format.
- `route_fuel_api/settings.py` — Django settings for local development.

## Key modules & functions

### `api/views.py` (route_view)
- Accepts `GET` query parameters `start` and `end` or `POST` JSON payload with `start` and `end`.
- Uses the following utils in sequence:
  1. `geocode_location(start)` & `geocode_location(end)` — get coordinates.
  2. `query_route(start_lat, start_lon, end_lat, end_lon)` — obtain route geometry, distance (miles), and duration (minutes).
  3. `load_fuel_price()` — load base/default price from `data/fuel_prices.json`.
  4. `estimate_fuel_cost(distance_miles, fuel_price)` — compute gallons and cost.
  5. `build_fuel_stops(distance_miles, geometry)` — compute stop points and attach nearest truckstops and their retail prices.
- Returns a JSON object with coordinates, distance, duration, fuel details, `fuel_stops`, and `route` geometry.
- The view is decorated with `@csrf_exempt` for API use-cases (development). In production, consider using token-based auth or adding CSRF protections for browser requests.

### `api/utils.py` (detailed)
- `load_fuel_price()` / `load_truckstops()`
  - Reads `data/fuel_prices.json` and supports both:
    - Old format: `{ "regular_gas_per_gallon": 3.85 }`
    - New format: `{ "default_price": 3.85, "truckstops": [...] }`
- `geocode_location(location)`
  - Uses Nominatim API to resolve `location` strings (e.g. `"Chicago, IL"`) to `(lat, lon)`.
  - Implements an in-memory cache `_geocode_cache` to avoid repeated network calls.
  - In DEMO mode the function returns hard-coded coordinates for common cities.
- `query_route(start_lat, start_lon, end_lat, end_lon)`
  - Calls OSRM and returns distance (meters converted to miles), duration (seconds to minutes), and the route geometry (GeoJSON LineString).
  - DEMO mode returns pre-built route objects for quick testing (no external calls).
- `haversine(a, b)` and `route_distance_segments(coordinates)`
  - `haversine` computes great-circle distance between two lat/lon pairs (miles) using Earth radius ~3958.756 miles.
  - `route_distance_segments` computes distances between adjacent route coordinates (OSRM returns coordinates as [lon, lat]).
- `interpolate_route_stops(geometry, stop_miles)`
  - Given a list of cumulative target distances (miles) and the route geometry, this function interpolates along the route segments to compute exact lat/lon for each stop.
- `build_fuel_stops(distance_miles, geometry)`
  - If `distance_miles <= VEHICLE_RANGE_MILES` (500) returns empty list.
  - Computes stops at multiples of `VEHICLE_RANGE_MILES` (500, 1000, ...).
  - For each stop coordinate, finds nearest truckstop (`find_nearest_truckstop(lat, lon)`) and attaches truckstop meta including `retail_price`.
  - `recommended_fuel_gallons` is computed as `VEHICLE_RANGE_MILES / FUEL_EFFICIENCY_MPG` (50 gallons for 10 MPG and 500 miles).
- `estimate_fuel_cost(distance_miles, fuel_price)`
  - Returns `{ fuel_needed_gallons, fuel_price_per_gallon, total_fuel_cost_usd }`.

## Caching & performance
- `_geocode_cache` caches city -> `(lat, lon)` mappings in memory for the lifetime of the process.
- `_truckstop_coords_cache` caches geocoded coordinates for truckstops (city+state) to avoid geocoding the entire truckstop list on every request.

## External networks & SSL notes
- During development on macOS with a LibreSSL-linked Python, we observed SSL handshake issues contacting `router.project-osrm.org` and `nominatim.openstreetmap.org`.
- The code includes mitigations for development only:
  - `DEMO_MODE` to bypass external calls
  - A `SSLAdapter` and using `requests.Session()` with `verify=False` for development convenience
- Important: These workarounds are strictly for local development. For production, remove `verify=False` and the SSLAdapter and ensure your environment supports proper TLS (OpenSSL 1.1.1+).

## Data format — `data/fuel_prices.json`
- New format:
  {
    "default_price": 3.85,
    "truckstops": [
      { "id": 7, "name": "...", "city": "...", "state": "...", "address": "...", "rack_id": 307, "retail_price": 3.00733333 },
      ...
    ]
  }
- The code will use `default_price` as the fallback base fuel price and will attach `retail_price` from nearby truckstops when available.

## Limitations & future improvements
- Truckstop geocoding currently uses city+state (not full address) which can be imprecise; storing exact lat/lon in `fuel_prices.json` would be more accurate and efficient.
- Production readiness:
  - Remove `@csrf_exempt` and add proper authentication and rate limiting.
  - Remove `verify=False` and SSLAdapter; ensure TLS compatibility or use a proxy that handles TLS.
- Caching: enhance with persistent cache (Redis) for geocoding and truckstop coordinates.
- Routing API: consider using an API key-enabled service and batch requests to reduce latency.

