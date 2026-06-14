import json

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt

from .utils import (
    estimate_fuel_cost,
    geocode_location,
    load_fuel_price,
    build_fuel_stops,
    query_route,
)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def route_view(request):
    if request.method == "POST":
        try:
            body = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)
        start = body.get("start")
        end = body.get("end")
    else:
        start = request.GET.get("start")
        end = request.GET.get("end")

    if not start or not end:
        return JsonResponse(
            {"error": "Please provide both 'start' and 'end' locations."},
            status=400,
        )

    try:
        start_lat, start_lon = geocode_location(start)
        end_lat, end_lon = geocode_location(end)
        route_info = query_route(start_lat, start_lon, end_lat, end_lon)
        fuel_price = load_fuel_price()
        fuel_results = estimate_fuel_cost(route_info["distance_miles"], fuel_price)
        stops = build_fuel_stops(route_info["distance_miles"], route_info["geometry"])

        response = {
            "start": start,
            "end": end,
            "start_coordinates": {"lat": start_lat, "lon": start_lon},
            "end_coordinates": {"lat": end_lat, "lon": end_lon},
            "distance_miles": round(route_info["distance_miles"], 2),
            "duration_minutes": round(route_info["duration_minutes"], 1),
            "fuel": fuel_results,
            "fuel_stops": stops,
            "route": route_info["geometry"],
            "source": "osrm + nominatim",
        }
        return JsonResponse(response, status=200)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except Exception as exc:
        import traceback
        print(f"Error: {str(exc)}")
        print(traceback.format_exc())
        return JsonResponse(
            {"error": "Unable to compute route at this time.", "details": str(exc)}, status=500
        )
