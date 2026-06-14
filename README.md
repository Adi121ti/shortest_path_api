# Route Fuel API

A Django project that calculates a driving route between two USA locations, recommends fuel stops for a vehicle with a 500-mile range, and estimates total fuel cost.

## Setup

1. Create and activate a virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the server:
   ```bash
   python manage.py runserver
   ```

## API

- `POST /api/route/`
- `GET /api/route/?start=...&end=...`

Example request:

```bash
curl -X POST http://127.0.0.1:8000/api/route/ \
  -H "Content-Type: application/json" \
  -d '{"start": "New York, NY", "end": "Boston, MA"}'
```

Additional docs are available in the `docs/` folder: `docs/IMPLEMENTATION.md`, `docs/API.md`, `docs/DEPLOYMENT.md`.
