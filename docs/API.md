# Route Fuel API — API Reference

Base URL (development): `http://127.0.0.1:8000/`

## Endpoint: `/api/route/`

- Methods: `GET`, `POST`
- Purpose: Compute route between two USA locations, estimate total fuel required and cost, and recommend fuel stops along the route.

### Query parameters (GET)
- `start` (required): start location string, e.g. `Chicago,IL` or `"New York, NY"`.
- `end` (required): end location string.

Example GET:
```bash
curl "http://127.0.0.1:8000/api/route/?start=Chicago,IL&end=Detroit,MI"
```

### JSON body (POST)
- `start` (string): start location
- `end` (string): end location

Example POST:
```bash
curl -X POST http://127.0.0.1:8000/api/route/ \
  -H "Content-Type: application/json" \
  -d '{"start": "New York, NY", "end": "Los Angeles, CA"}'
```

### Success response (200)
JSON object with fields:
- `start`, `end` — provided input strings
- `start_coordinates`, `end_coordinates` — `{ "lat": <float>, "lon": <float> }`
- `distance_miles` — float (rounded in view)
- `duration_minutes` — float (rounded)
- `fuel` — object with `fuel_needed_gallons`, `fuel_price_per_gallon`, `total_fuel_cost_usd`
- `fuel_stops` — list of stops (may be empty). Each stop contains:
  - `index` — 1-based stop index
  - `distance_from_start_miles` — cumulative miles where stop occurs
  - `location` — `{ lat, lon }` interpolated on route
  - `recommended_fuel_gallons` — gallons to fully refill for next leg (default 50)
  - `nearby_truckstop` (optional) — information from `data/fuel_prices.json` with `retail_price`
- `route` — GeoJSON LineString geometry (coordinates as `[lon, lat]`)
- `source` — text string describing services used (e.g., `osrm + nominatim`)

Example snippet (short route):
```json
{
  "start": "Chicago,IL",
  "end": "Detroit,MI",
  "distance_miles": 283,
  "fuel": {
    "fuel_needed_gallons": 28.3,
    "fuel_price_per_gallon": 3.85,
    "total_fuel_cost_usd": 108.95
  },
  "fuel_stops": []
}
```

Example snippet (long route with stops):
```json
{
  "distance_miles": 2789,
  "fuel_stops": [
    {
      "index": 1,
      "distance_from_start_miles": 500,
      "location": { "lat": 40.09, "lon": -83.43 },
      "recommended_fuel_gallons": 50.0,
      "nearby_truckstop": {
        "name": "TA SEYMOUR TRAVEL CENTER",
        "city": "Seymour",
        "state": "IN",
        "fuel_price_per_gallon": 3.959
      }
    }
  ]
}
```

### Errors
- `400` — Missing parameters or geocoding failures, e.g. `{ "error": "Please provide both 'start' and 'end' locations." }` or geocoding message.
- `403` — CSRF issues for browser POSTs; the view is `@csrf_exempt` for API convenience.
- `500` — Server-side failures; the response may include `"details"` when running in development.

