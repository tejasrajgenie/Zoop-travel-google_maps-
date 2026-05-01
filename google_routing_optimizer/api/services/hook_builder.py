from datetime import datetime, timedelta


# Bounding boxes [min_lat, min_lon, max_lat, max_lon] for MVP countries
_COUNTRY_BBOXES = {
    "MA": [27.67, -13.17, 35.92, -0.99],   # Morocco
    "SA": [16.38, 34.51, 32.16, 55.67],    # Saudi Arabia
    "AE": [22.63, 51.58, 26.09, 56.38],    # UAE
    "EG": [22.00, 24.70, 31.67, 36.90],    # Egypt
}

# Provider hints: (travel_mode, max_distance_meters) -> provider name
_TRANSPORT_HINTS = [
    ("DRIVING", 50000, "Careem"),       # Saudi / MENA default for driving
    ("DRIVING", 999999, "Mozio"),       # long distance / airport transfers
    ("TRANSIT", 999999, "local_transit"),
    ("WALKING", 999999, None),
]

_MOROCCO_DRIVING_HINT = "Heetch"
_SAUDI_DRIVING_HINT = "Careem"


def _resolve_country_iso(coord: tuple) -> str:
    lat, lon = coord
    for iso, (min_lat, min_lon, max_lat, max_lon) in _COUNTRY_BBOXES.items():
        if min_lat <= lat <= max_lat and min_lon <= lon <= max_lon:
            return iso
    return "UNKNOWN"


def _resolve_ground_transport_hint(travel_mode: str, distance_meters: int, country_iso: str) -> dict:
    mode = travel_mode.upper()
    if mode == "WALKING":
        return {"provider_hint": None, "vehicle_type": "walking", "bookable": False}
    if mode == "TRANSIT":
        return {"provider_hint": "local_transit", "vehicle_type": "transit", "bookable": False}
    if mode == "DRIVING":
        if country_iso == "MA":
            provider = _MOROCCO_DRIVING_HINT
        elif country_iso == "SA":
            provider = _SAUDI_DRIVING_HINT
        else:
            provider = "Mozio"
        return {"provider_hint": provider, "vehicle_type": "car", "bookable": True}
    return {"provider_hint": None, "vehicle_type": None, "bookable": False}


def build_segment_hooks(segment: dict, country_iso: str) -> dict:
    """Builds IntegrationHooks for a single route segment."""
    start_coord = segment.get("start_coord", [0, 0])
    travel_mode = (
        segment.get("travel_mode")
        or (segment.get("steps") or [{}])[0].get("travel_mode")
        or "DRIVING"
    )
    distance = segment.get("distance_meters", 0)

    transport = _resolve_ground_transport_hint(travel_mode, distance, country_iso)

    arrival_time = None
    if segment.get("departure_time"):
        try:
            dep = datetime.fromisoformat(segment["departure_time"])
            arr = dep + timedelta(seconds=segment.get("duration_seconds", 0))
            arrival_time = arr.isoformat()
        except (ValueError, TypeError):
            pass

    return {
        "esim": {
            "activation_required": country_iso != "UNKNOWN",
            "country_iso": country_iso,
            "carrier_hint": _carrier_hint(country_iso),
            "zone_entry_coord": list(start_coord) if start_coord else None,
        },
        "ground_transport": {
            **transport,
            "booking_deep_link": None,
        },
        "accommodation": {
            "search_radius_meters": 500,
            "anchor_coord": list(segment.get("end_coord", [])) or None,
            "checkin_window_start": arrival_time,
        },
        "activities": {
            "search_radius_meters": 1000,
            "anchor_coord": list(segment.get("end_coord", [])) or None,
            "dwell_seconds": 0,
        },
    }


def build_route_hooks(route: dict, origin: dict, destination: dict, waypoints: list) -> dict:
    """Builds IntegrationHooks for the full route (route-level view)."""
    dest_coord = [destination["lat"], destination["lon"]]
    country_iso = _resolve_country_iso((destination["lat"], destination["lon"]))

    # Estimate arrival at destination
    checkin_start = None
    if route.get("segments"):
        last_seg = route["segments"][-1]
        if last_seg.get("departure_time"):
            try:
                dep = datetime.fromisoformat(last_seg["departure_time"])
                arr = dep + timedelta(seconds=last_seg.get("duration_seconds", 0))
                checkin_start = arr.isoformat()
            except (ValueError, TypeError):
                pass

    # Activities anchor = first waypoint if present, else destination
    activity_anchor = dest_coord
    activity_dwell = 0
    if waypoints:
        activity_anchor = [waypoints[0]["lat"], waypoints[0]["lon"]]
        activity_dwell = waypoints[0].get("dwell_seconds", 0)

    transport = _resolve_ground_transport_hint("DRIVING", 0, country_iso)

    return {
        "esim": {
            "activation_required": country_iso != "UNKNOWN",
            "country_iso": country_iso,
            "carrier_hint": _carrier_hint(country_iso),
            "zone_entry_coord": [origin["lat"], origin["lon"]],
        },
        "ground_transport": {
            **transport,
            "booking_deep_link": None,
        },
        "accommodation": {
            "search_radius_meters": 500,
            "anchor_coord": dest_coord,
            "checkin_window_start": checkin_start,
        },
        "activities": {
            "search_radius_meters": 1000,
            "anchor_coord": activity_anchor,
            "dwell_seconds": activity_dwell,
        },
    }


def _carrier_hint(country_iso: str) -> str | None:
    hints = {
        "MA": "Maroc Telecom",
        "SA": "STC",
        "AE": "Etisalat",
        "EG": "Vodafone EG",
    }
    return hints.get(country_iso)
