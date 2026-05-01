import googlemaps
import datetime as dt
from datetime import datetime, timezone
import polyline as polyline_lib
from .config import GOOGLE_MAPS_API_KEY, DEFAULT_REGION

# Initialize the Google Maps client
try:
    gmaps = googlemaps.Client(key=GOOGLE_MAPS_API_KEY)
except ValueError:
    gmaps = None


# ---------------------------------------------------------------------------
# Internal parsers
# ---------------------------------------------------------------------------

def _parse_steps(steps_raw):
    """Parse step list from a Directions API leg into normalized dicts."""
    parsed = []
    for step in steps_raw:
        s = {
            "html_instructions": step.get("html_instructions", ""),
            "distance_meters":   step["distance"]["value"],
            "duration_seconds":  step["duration"]["value"],
            "travel_mode":       step["travel_mode"],
        }
        if step["travel_mode"] == "TRANSIT":
            td   = step.get("transit_details", {})
            line = td.get("line", {})
            s["transit_line"]    = line.get("short_name", line.get("name", "Unknown Line"))
            s["transit_vehicle"] = line.get("vehicle", {}).get("type", "TRANSIT")
            s["departure_stop"]  = td.get("departure_stop", {}).get("name")
            s["arrival_stop"]    = td.get("arrival_stop",  {}).get("name")
        parsed.append(s)
    return parsed


def _decode_leg_geometry(leg):
    """
    Decode geometry from step-level polylines (more precise than overview polyline).
    Concatenates all step polylines, removing duplicate junction points.
    """
    geom = []
    for step in leg.get("steps", []):
        pts = polyline_lib.decode(step["polyline"]["points"])
        if geom and pts:
            geom.extend(pts[1:])
        else:
            geom.extend(pts)
    return geom


def _parse_leg(leg, departure_time: datetime, mode: str,
               traffic_model: str = "best_guess") -> dict:
    """
    Parse a single leg from a multi-waypoint Directions response.
    Computes arrival_time by adding duration to departure_time.
    """
    distance  = leg["distance"]["value"]
    duration_in_traffic = leg.get("duration_in_traffic", {}).get("value")
    duration = duration_in_traffic if (duration_in_traffic and traffic_model != "best_guess") else leg["duration"]["value"]
    arrival   = departure_time + dt.timedelta(seconds=duration)

    return {
        "status":            "OK",
        "distance_meters":   distance,
        "duration_seconds":  duration,
        "steps":             _parse_steps(leg["steps"]),
        "geometry":          _decode_leg_geometry(leg),
        "end_location":      leg["end_location"],
        "departure_time":    departure_time.isoformat(),
        "arrival_time":      arrival.isoformat(),
        "summary":           "",
        "travel_mode":       mode.upper(),
    }


def _parse_route(route):
    """
    Parses a single-leg route (used by get_route_segment for alternatives).
    Kept for backwards compatibility.
    """
    leg = route["legs"][0]
    return {
        "status":            "OK",
        "distance_meters":   leg["distance"]["value"],
        "duration_seconds":  leg["duration"]["value"],
        "steps":             _parse_steps(leg["steps"]),
        "geometry":          _decode_leg_geometry(leg),
        "end_location":      leg["end_location"],
        "summary":           route.get("summary", ""),
    }


# ---------------------------------------------------------------------------
# Core routing functions
# ---------------------------------------------------------------------------

def get_route_segment(start_coord, end_coord, mode="transit", departure_time=None,
                      alternatives=False, avoid=None, traffic_model="best_guess"):
    """
    Single A→B segment. Used for multi-modal legs where modes differ per leg.
    Returns a single dict or list[dict] when alternatives=True.
    """
    if not gmaps:
        raise ValueError("Google Maps API Client is not initialized.")
    if departure_time is None:
        departure_time = datetime.now(tz=timezone.utc)

    kwargs = dict(mode=mode, departure_time=departure_time,
                  region=DEFAULT_REGION, alternatives=alternatives)
    if avoid:
        kwargs["avoid"] = "|".join(avoid)
    if mode == "driving":
        kwargs["traffic_model"] = traffic_model

    result = gmaps.directions(start_coord, end_coord, **kwargs)
    if not result:
        raise Exception(f"No routes found between {start_coord} and {end_coord} (mode={mode})")

    if not alternatives:
        return _parse_route(result[0])
    return [_parse_route(r) for r in result]


def _build_single_call(waypoints, start_departure_time, stop_durations_seconds,
                        mode, alternatives, avoid, traffic_model):
    """
    ONE Directions API call for the entire trip using Google's native waypoints.
    Google returns a leg per segment — we parse each leg and chain departure times.

    Replaces N calls with 1 call for same-mode trips.
    """
    origin      = waypoints[0]
    destination = waypoints[-1]
    intermediate = [f"{lat},{lon}" for lat, lon in waypoints[1:-1]]

    kwargs = dict(
        mode=mode,
        departure_time=start_departure_time,
        region=DEFAULT_REGION,
        alternatives=alternatives,
    )
    if intermediate:
        kwargs["waypoints"] = intermediate
    if avoid:
        kwargs["avoid"] = "|".join(avoid)
    if mode == "driving":
        kwargs["traffic_model"] = traffic_model

    result = gmaps.directions(origin, destination, **kwargs)
    if not result:
        raise Exception(f"No route found for trip with {len(waypoints)} waypoints (mode={mode})")

    # ── Parse best route ──────────────────────────────────────
    best_raw = result[0]
    segments = []
    current_time = start_departure_time
    total_distance = 0
    total_duration = 0
    combined_steps = []
    combined_geometry = []

    for i, leg in enumerate(best_raw["legs"]):
        seg = _parse_leg(leg, current_time, mode, traffic_model)
        seg["segment_index"] = i
        seg["start_coord"]   = waypoints[i]
        seg["end_coord"]     = waypoints[i + 1]
        seg["alternatives"]  = []   # filled below for best route

        total_distance += seg["distance_meters"]
        total_duration += seg["duration_seconds"]
        combined_steps.extend(seg["steps"])

        if i > 0 and seg["geometry"]:
            combined_geometry.extend(seg["geometry"][1:])
        else:
            combined_geometry.extend(seg["geometry"])

        segments.append(seg)

        # Advance time: arrival + dwell at this stop (not at final dest)
        dwell = stop_durations_seconds[i] if i < len(stop_durations_seconds) else 0
        arrival = datetime.fromisoformat(seg["arrival_time"])
        current_time = arrival + dt.timedelta(seconds=dwell)

    # ── Attach alternatives as segment-0 alternatives ─────────
    # Google returns whole-route alternatives (not per-segment).
    # We attach them to segment 0 so the existing response builder picks them up.
    if alternatives and len(result) > 1:
        for alt_raw in result[1:]:
            if alt_raw["legs"]:
                alt_parsed = _parse_route(alt_raw)
                # Build a flat alternative that looks like a single-segment alt
                alt_full_geom = []
                alt_steps = []
                alt_dist = 0
                alt_dur  = 0
                alt_dep  = start_departure_time
                for aleg in alt_raw["legs"]:
                    ap = _parse_leg(aleg, alt_dep, mode, traffic_model)
                    alt_dist += ap["distance_meters"]
                    alt_dur  += ap["duration_seconds"]
                    alt_steps.extend(ap["steps"])
                    if alt_full_geom and ap["geometry"]:
                        alt_full_geom.extend(ap["geometry"][1:])
                    else:
                        alt_full_geom.extend(ap["geometry"])
                    alt_dep = datetime.fromisoformat(ap["arrival_time"])

                segments[0]["alternatives"].append({
                    "distance_meters":  alt_dist,
                    "duration_seconds": alt_dur,
                    "steps":            alt_steps,
                    "geometry":         alt_full_geom,
                    "summary":          alt_raw.get("summary", ""),
                })

    return {
        "total_distance_meters": total_distance,
        "total_duration_seconds": total_duration,
        "steps":    combined_steps,
        "geometry": combined_geometry,
        "segments": segments,
    }


def _build_multi_call(waypoints, start_departure_time, stop_durations_seconds,
                       mode, alternatives, avoid, traffic_model, per_leg_modes):
    """
    N individual Directions calls — used only when different modes per leg.
    """
    total_distance = 0
    total_duration = 0
    combined_steps = []
    combined_geometry = []
    segments = []
    current_time = start_departure_time

    for i in range(len(waypoints) - 1):
        leg_mode = per_leg_modes[i] if i < len(per_leg_modes) else mode

        if alternatives:
            route_list = get_route_segment(
                waypoints[i], waypoints[i + 1], mode=leg_mode,
                departure_time=current_time, alternatives=True,
                avoid=avoid, traffic_model=traffic_model,
            )
            route_list = sorted(route_list, key=lambda r: r["duration_seconds"])
            seg_data  = route_list[0]
            seg_alts  = route_list[1:]
        else:
            seg_data = get_route_segment(
                waypoints[i], waypoints[i + 1], mode=leg_mode,
                departure_time=current_time, avoid=avoid, traffic_model=traffic_model,
            )
            seg_alts = []

        arrival = current_time + dt.timedelta(seconds=seg_data["duration_seconds"])

        total_distance += seg_data["distance_meters"]
        total_duration += seg_data["duration_seconds"]
        combined_steps.extend(seg_data["steps"])

        if i > 0 and seg_data["geometry"]:
            combined_geometry.extend(seg_data["geometry"][1:])
        else:
            combined_geometry.extend(seg_data["geometry"])

        segments.append({
            "segment_index":  i,
            "start_coord":    waypoints[i],
            "end_coord":      waypoints[i + 1],
            "departure_time": current_time.isoformat(),
            "arrival_time":   arrival.isoformat(),
            "travel_mode":    leg_mode.upper(),
            "alternatives":   seg_alts,
            **seg_data,
        })

        dwell = stop_durations_seconds[i] if i < len(stop_durations_seconds) else 0
        current_time = arrival + dt.timedelta(seconds=dwell)

    return {
        "total_distance_meters": total_distance,
        "total_duration_seconds": total_duration,
        "steps":    combined_steps,
        "geometry": combined_geometry,
        "segments": segments,
    }


def build_multi_stop_route(waypoints, start_departure_time=None,
                            stop_durations_seconds=None, mode="transit",
                            alternatives=False, avoid=None,
                            traffic_model="best_guess", per_leg_modes=None):
    """
    Smart router:
    - Same mode for all legs → 1 Directions API call (with native waypoints)
    - Mixed modes per leg   → N calls (unavoidable, different API endpoints per mode)

    waypoints: list of (lat, lon) tuples, minimum 2.
    stop_durations_seconds: dwell time at each intermediate stop.
    per_leg_modes: list of mode strings, one per leg. If all same → single call path.
    """
    if len(waypoints) < 2:
        raise ValueError("Need at least a start and end waypoint.")
    if not gmaps:
        raise ValueError("Google Maps API Client is not initialized.")

    if start_departure_time is None:
        start_departure_time = datetime.now(tz=timezone.utc)
    if stop_durations_seconds is None:
        stop_durations_seconds = [0] * max(0, len(waypoints) - 2)

    # Decide path: single call vs multi call
    mixed_modes = (
        per_leg_modes is not None
        and len(set(per_leg_modes)) > 1
    )

    effective_mode = (per_leg_modes[0] if per_leg_modes else mode)

    # Google Directions API does NOT support waypoints for transit mode.
    # When there are intermediate stops in transit mode, fall back to per-leg calls.
    transit_with_stops = (
        not mixed_modes
        and len(waypoints) > 2
        and effective_mode == "transit"
    )

    if mixed_modes or transit_with_stops:
        return _build_multi_call(
            waypoints, start_departure_time, stop_durations_seconds,
            mode, alternatives, avoid, traffic_model,
            per_leg_modes or [effective_mode] * (len(waypoints) - 1),
        )
    else:
        return _build_single_call(
            waypoints, start_departure_time, stop_durations_seconds,
            effective_mode, alternatives, avoid, traffic_model,
        )


# ---------------------------------------------------------------------------
# Waypoint optimizer
# ---------------------------------------------------------------------------

def optimize_waypoints(origin, destination, waypoints, mode="driving",
                        departure_time=None, avoid=None, traffic_model="best_guess"):
    """
    Single Directions call with optimize_waypoints=True.
    Google reorders intermediate stops for minimum total travel time.
    Returns the stitched route in optimized order.
    """
    if not gmaps:
        raise ValueError("Google Maps API Client is not initialized.")
    if departure_time is None:
        departure_time = datetime.now(tz=timezone.utc)

    wp_strings = [f"{lat},{lon}" for lat, lon in waypoints]
    kwargs = dict(
        mode=mode, departure_time=departure_time,
        region=DEFAULT_REGION, optimize_waypoints=True,
        waypoints=wp_strings,
    )
    if avoid:
        kwargs["avoid"] = "|".join(avoid)
    if mode == "driving":
        kwargs["traffic_model"] = traffic_model

    result = gmaps.directions(origin, destination, **kwargs)
    if not result:
        raise Exception("No route found for waypoint optimization.")

    optimized_order   = result[0].get("waypoint_order", list(range(len(waypoints))))
    reordered         = [waypoints[i] for i in optimized_order]
    full_waypoints    = [origin] + reordered + [destination]

    stitched = build_multi_stop_route(
        full_waypoints, start_departure_time=departure_time,
        mode=mode, alternatives=False, avoid=avoid, traffic_model=traffic_model,
    )
    return {**stitched, "optimized_order": optimized_order, "reordered_waypoints": reordered}


# ---------------------------------------------------------------------------
# Distance matrix
# ---------------------------------------------------------------------------

def get_distance_matrix(origins, destinations, mode="driving",
                         departure_time=None, avoid=None, traffic_model="best_guess"):
    """N×M travel time + distance in a single Distance Matrix API call."""
    if not gmaps:
        raise ValueError("Google Maps API Client is not initialized.")
    if departure_time is None:
        departure_time = datetime.now(tz=timezone.utc)

    origin_strings = [f"{lat},{lon}" for lat, lon in origins]
    dest_strings   = [f"{lat},{lon}" for lat, lon in destinations]
    kwargs = dict(mode=mode, departure_time=departure_time, region=DEFAULT_REGION)
    if avoid:
        kwargs["avoid"] = "|".join(avoid)
    if mode == "driving":
        kwargs["traffic_model"] = traffic_model

    return gmaps.distance_matrix(origin_strings, dest_strings, **kwargs)


# ---------------------------------------------------------------------------
# Geocoding
# ---------------------------------------------------------------------------

def geocode_place(query, region=None):
    """Converts a place name or address into coordinates."""
    if not gmaps:
        raise ValueError("Google Maps API Client is not initialized.")
    kwargs = {"region": region or DEFAULT_REGION}
    return gmaps.geocode(query, **kwargs)


# ---------------------------------------------------------------------------
# Autocomplete (direct REST — Python client doesn't support multi-country)
# ---------------------------------------------------------------------------

def autocomplete_place(query, region=None, session_token=None):
    """
    Place name suggestions restricted to SA + MA by default.
    Calls the Places Autocomplete REST endpoint directly to support
    multi-country components (not supported by the googlemaps Python client).
    """
    import requests as _requests

    components = f"country:{region}" if region else "country:sa|country:ma"
    params = {"input": query, "key": GOOGLE_MAPS_API_KEY, "components": components}
    if session_token:
        params["sessiontoken"] = session_token

    resp = _requests.get(
        "https://maps.googleapis.com/maps/api/place/autocomplete/json",
        params=params, timeout=5,
    )
    resp.raise_for_status()
    data = resp.json()

    if data.get("status") not in ("OK", "ZERO_RESULTS"):
        raise ValueError(f"Places API error: {data.get('status')} — {data.get('error_message', '')}")

    return data.get("predictions", [])
