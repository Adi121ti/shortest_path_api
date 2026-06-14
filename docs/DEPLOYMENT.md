# Deployment & Testing Guide

This guide explains how to set up, run, and test the Route Fuel API locally. It also documents relevant environment variables and troubleshooting tips.

## Prerequisites
- Python 3.8+ (3.9 used in development)
- `git` (if cloning)

## Quick setup (first time)
```bash
cd /Users/deepnarayan/route-fuel-api
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## Start the development server
By default the repository has `DEMO_MODE` enabled (so no external API calls are required). Start the server with:

```bash
source .venv/bin/activate
python manage.py runserver
```

Server URL: `http://127.0.0.1:8000/`

## Using demo mode (default)
- `DEMO_MODE=true` (default in the code) provides deterministic route data for a few city pairs and avoids external calls.
- To explicitly enable demo mode:

```bash
DEMO_MODE=true python manage.py runserver
```

## Using real external services
To use real routing and geocoding APIs (Nominatim and OSRM):
- Make sure your Python/OS has a TLS library compatible with the remote servers (OpenSSL 1.1.1+). If you encounter TLS handshake issues on macOS, consider installing Python from Homebrew or using a Linux container.
- Disable demo mode:

```bash
DEMO_MODE=false python manage.py runserver
```

> Note: The code includes a development SSL adapter and `verify=False` use to mitigate local TLS issues. Remove these workarounds before deploying to production.

## Testing the API
Examples:

- Short route (no stops expected):
```bash
curl "http://127.0.0.1:8000/api/route/?start=Chicago,IL&end=Detroit,MI" | python -m json.tool
```

- Long route (stops expected):
```bash
curl "http://127.0.0.1:8000/api/route/?start=New%20York,NY&end=Los%20Angeles,CA" | python -m json.tool
```

- POST request:
```bash
curl -X POST http://127.0.0.1:8000/api/route/ \
  -H "Content-Type: application/json" \
  -d '{"start": "New York, NY", "end": "Los Angeles, CA"}' | python -m json.tool
```

## Environment variables
- `DEMO_MODE` (true/false): Controls whether demo data is used instead of calling external APIs.

## Troubleshooting
- `403 CSRF` on POST: the view is `@csrf_exempt` in development. If you remove it, include proper CSRF tokens in browser-based requests.
- SSL handshake errors when contacting external APIs: these typically stem from Python linking against LibreSSL on macOS. Solutions:
  - Install a Homebrew Python that links against OpenSSL.
  - Run the app in a Linux container where OpenSSL is up-to-date.
  - Use `DEMO_MODE=true` for development/testing.

## Next steps for production
- Remove `verify=False` and SSLAdapter code.
- Add authentication (API keys or JWT), rate limiting, and logging.
- Use a persistent cache (Redis) for geocoding/truckstop coordinates.
- Consider a paid, reliable routing service if uptime/SLAs are required.

