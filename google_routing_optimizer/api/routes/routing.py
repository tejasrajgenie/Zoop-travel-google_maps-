import uuid
import asyncio
import io
import re
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query

from ..schemas.request import (
    RouteQueryRequest, CompareModeRequest,
    OptimizeWaypointsRequest, DistanceMatrixRequest,
    GeocodeRequest, MultiModalRequest, TripPlanRequest,
)
from ..schemas.response import (
    RouteQueryResponse, CompareModeResponse, HealthResponse,
    RouteResult, SegmentResult, IntegrationHooks,
    EsimHook, GroundTransportHook, AccommodationHook, ActivitiesHook,
    ScoreBreakdown, StepResult,
    OptimizeWaypointsResponse, OptimizedWaypointOrder,
    DistanceMatrixResponse, DistanceMatrixCell,
    GeocodeResponse, GeocodeResult,
    MultiModalResponse, MultiModalLegResult,
    TripPlanResponse, LegDescription, ResolvedStop,
)
from ..services.scorer import score_and_rank_routes
from ..services.hook_builder import build_route_hooks, build_segment_hooks, _resolve_country_iso
from ...router import (
    build_multi_stop_route, gmaps,
    optimize_waypoints, get_distance_matrix, geocode_place,
    get_route_segment, autocomplete_place,
)
from ...config import DEFAULT_REGION

router = APIRouter()


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _build_waypoint_tuples(request: RouteQueryRequest) -> tuple[list, list[int], list[str | None]]:
    """Convert request coords into (lat,lon) tuples, dwell times, and per-leg modes."""
    points = [(request.origin.lat, request.origin.lon)]
    dwells = []
    leg_modes = []
    for wp in request.waypoints:
        points.append((wp.lat, wp.lon))
        dwells.append(wp.dwell_seconds)
        leg_modes.append(wp.mode or request.mode)
    points.append((request.destination.lat, request.destination.lon))
    leg_modes.append(request.mode)  # last leg to destination
    return points, dwells, leg_modes


def _assemble_route_result(raw_route: dict, index: int, request) -> RouteResult:
    dest = {"lat": request.destination.lat, "lon": request.destination.lon}
    origin = {"lat": request.origin.lat, "lon": request.origin.lon}
    waypoints = [wp.model_dump() for wp in request.waypoints]

    route_hooks_raw = build_route_hooks(raw_route, origin, dest, waypoints)
    route_hooks = _dict_to_hooks(route_hooks_raw)

    segments = []
    for seg in raw_route.get("segments", []):
        country_iso = _resolve_country_iso(tuple(seg.get("start_coord", (0, 0))))
        seg_hooks_raw = build_segment_hooks(seg, country_iso)
        seg_hooks = _dict_to_hooks(seg_hooks_raw)

        steps = [StepResult(**s) for s in seg.get("steps", [])]
        geometry = [list(c) for c in seg.get("geometry", [])]

        travel_mode = seg.get("travel_mode") or (
            seg.get("steps", [{}])[0].get("travel_mode", request.mode.upper())
            if seg.get("steps") else request.mode.upper()
        )

        segments.append(SegmentResult(
            segment_index=seg["segment_index"],
            origin_label=None,
            destination_label=None,
            start_coord=list(seg.get("start_coord", [0, 0])),
            end_coord=list(seg.get("end_coord", [0, 0])),
            distance_meters=seg["distance_meters"],
            duration_seconds=seg["duration_seconds"],
            departure_time=seg.get("departure_time"),
            arrival_time=seg.get("arrival_time"),
            travel_mode=travel_mode,
            steps=steps,
            geometry=geometry,
            integration_hooks=seg_hooks,
        ))

    breakdown = raw_route.get("score_breakdown", {})
    return RouteResult(
        route_index=index,
        score=raw_route.get("score", 1.0),
        score_breakdown=ScoreBreakdown(
            duration_weight=breakdown.get("duration_weight", 0.6),
            distance_weight=breakdown.get("distance_weight", 0.4),
            normalized_duration=breakdown.get("normalized_duration", 1.0),
            normalized_distance=breakdown.get("normalized_distance", 1.0),
        ),
        total_distance_meters=raw_route["total_distance_meters"],
        total_duration_seconds=raw_route["total_duration_seconds"],
        summary_label=raw_route.get("summary", ""),
        geometry=[list(c) for c in raw_route.get("geometry", [])],
        segments=segments,
        integration_hooks=route_hooks,
    )


def _dict_to_hooks(h: dict) -> IntegrationHooks:
    return IntegrationHooks(
        esim=EsimHook(**h["esim"]),
        ground_transport=GroundTransportHook(**h["ground_transport"]),
        accommodation=AccommodationHook(**h["accommodation"]),
        activities=ActivitiesHook(**h["activities"]),
    )


async def _run_query(request: RouteQueryRequest) -> RouteQueryResponse:
    points, dwells, leg_modes = _build_waypoint_tuples(request)
    departure = request.departure_time or datetime.now()
    avoid = request.avoid or []

    raw = await asyncio.to_thread(
        build_multi_stop_route,
        points, departure, dwells, request.mode, True,
        avoid, request.traffic_model, leg_modes,
    )

    main_route = {
        "total_distance_meters": raw["total_distance_meters"],
        "total_duration_seconds": raw["total_duration_seconds"],
        "steps": raw["steps"],
        "geometry": raw["geometry"],
        "segments": raw["segments"],
        "summary": "",
    }

    ranked = score_and_rank_routes([main_route])
    best = _assemble_route_result(ranked[0], 0, request)

    alt_results = []
    alt_index = 1
    for seg in raw["segments"]:
        for alt_seg in seg.get("alternatives", []):
            alt_route = {
                "total_distance_meters": alt_seg["distance_meters"],
                "total_duration_seconds": alt_seg["duration_seconds"],
                "steps": alt_seg["steps"],
                "geometry": alt_seg["geometry"],
                "segments": [{
                    **alt_seg,
                    "segment_index": seg["segment_index"],
                    "start_coord": seg["start_coord"],
                    "end_coord": seg["end_coord"],
                    "departure_time": seg["departure_time"],
                    "arrival_time": seg.get("arrival_time"),
                    "travel_mode": seg.get("travel_mode", request.mode),
                }],
                "summary": alt_seg.get("summary", ""),
            }
            ranked_alt = score_and_rank_routes([alt_route])
            alt_results.append(_assemble_route_result(ranked_alt[0], alt_index, request))
            alt_index += 1

    return RouteQueryResponse(
        request_id=str(uuid.uuid4()),
        origin=request.origin.model_dump(),
        destination=request.destination.model_dump(),
        mode=request.mode,
        best_route=best,
        alternatives=alt_results,
        scored_at=datetime.now(),
    )


# ---------------------------------------------------------------------------
# Existing endpoints
# ---------------------------------------------------------------------------

@router.post("/query", response_model=RouteQueryResponse)
async def query_route(request: RouteQueryRequest):
    """Best route + alternatives for a given mode. Supports avoid, traffic_model, per-leg modes."""
    try:
        return await _run_query(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/compare-modes", response_model=CompareModeResponse)
async def compare_modes(request: CompareModeRequest):
    """Run routing for driving, transit, and walking concurrently and recommend best mode."""
    modes = ["transit", "driving", "walking"]

    async def query_for_mode(mode: str) -> RouteQueryResponse:
        mode_request = RouteQueryRequest(
            origin=request.origin,
            destination=request.destination,
            waypoints=request.waypoints,
            mode=mode,
            departure_time=request.departure_time,
            alternatives=request.alternatives,
            region=request.region,
            avoid=request.avoid,
        )
        return await _run_query(mode_request)

    try:
        results = await asyncio.gather(*[query_for_mode(m) for m in modes], return_exceptions=True)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    mode_results = {}
    valid_modes = []
    for mode, result in zip(modes, results):
        if isinstance(result, Exception):
            continue
        mode_results[mode] = result
        valid_modes.append(mode)

    if not valid_modes:
        raise HTTPException(status_code=500, detail="All mode queries failed.")

    recommended = max(valid_modes, key=lambda m: mode_results[m].best_route.score)

    return CompareModeResponse(
        request_id=str(uuid.uuid4()),
        modes_compared=valid_modes,
        results=mode_results,
        recommended_mode=recommended,
        recommendation_reason="Lowest composite score (duration×0.6 + distance×0.4) among available modes.",
    )


@router.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="ok",
        gmaps_client_initialized=gmaps is not None,
        default_region=DEFAULT_REGION,
        timestamp=datetime.now(),
    )


@router.get("/autocomplete")
async def autocomplete(
    q: str = Query(..., min_length=2, description="Partial place name"),
    region: str = Query(None, description="ISO country code to bias results"),
):
    """
    Returns up to 5 place name suggestions for the given partial query.
    Used to power as-you-type autocomplete on all place inputs.
    """
    try:
        raw = await asyncio.to_thread(autocomplete_place, q, region or None)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return [
        {
            "place_id": r.get("place_id", ""),
            "description": r.get("description", ""),
            "main_text": r.get("structured_formatting", {}).get("main_text", ""),
            "secondary_text": r.get("structured_formatting", {}).get("secondary_text", ""),
        }
        for r in raw[:5]
    ]


# ---------------------------------------------------------------------------
# New advanced endpoints
# ---------------------------------------------------------------------------

@router.post("/optimize-waypoints", response_model=OptimizeWaypointsResponse)
async def optimize_waypoints_endpoint(request: OptimizeWaypointsRequest):
    """
    Reorder intermediate waypoints to minimize total trip time (traffic-aware).
    Returns the optimized stop order + the full best route in that order.
    OSRM cannot do this with real-time traffic — Google Maps can.
    """
    if not request.waypoints:
        raise HTTPException(status_code=400, detail="At least one intermediate waypoint is required.")

    origin_tuple = (request.origin.lat, request.origin.lon)
    dest_tuple = (request.destination.lat, request.destination.lon)
    wp_tuples = [(wp.lat, wp.lon) for wp in request.waypoints]
    departure = request.departure_time or datetime.now()
    avoid = request.avoid or []

    # Get original order duration for saving calculation
    try:
        original_raw = await asyncio.to_thread(
            build_multi_stop_route,
            [origin_tuple] + wp_tuples + [dest_tuple],
            departure, None, request.mode, False, avoid, request.traffic_model,
        )
        original_duration = original_raw["total_duration_seconds"]
    except Exception:
        original_duration = None

    try:
        raw = await asyncio.to_thread(
            optimize_waypoints,
            origin_tuple, dest_tuple, wp_tuples,
            request.mode, departure, avoid, request.traffic_model,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    # Build a fake request object for _assemble_route_result
    class _FakeRequest:
        origin = request.origin
        destination = request.destination
        waypoints = request.waypoints
        mode = request.mode

    ranked = score_and_rank_routes([{
        "total_distance_meters": raw["total_distance_meters"],
        "total_duration_seconds": raw["total_duration_seconds"],
        "steps": raw["steps"],
        "geometry": raw["geometry"],
        "segments": raw["segments"],
        "summary": "",
    }])
    best_route = _assemble_route_result(ranked[0], 0, _FakeRequest())

    optimized_order = [
        OptimizedWaypointOrder(
            original_index=orig_idx,
            label=request.waypoints[orig_idx].label,
            lat=request.waypoints[orig_idx].lat,
            lon=request.waypoints[orig_idx].lon,
        )
        for orig_idx in raw["optimized_order"]
    ]

    saving = (original_duration - raw["total_duration_seconds"]) if original_duration else 0

    return OptimizeWaypointsResponse(
        request_id=str(uuid.uuid4()),
        optimized_order=optimized_order,
        total_distance_meters=raw["total_distance_meters"],
        total_duration_seconds=raw["total_duration_seconds"],
        best_route=best_route,
        optimization_saving_seconds=max(0, saving),
    )


@router.post("/distance-matrix", response_model=DistanceMatrixResponse)
async def distance_matrix_endpoint(request: DistanceMatrixRequest):
    """
    Returns an N×M matrix of travel times and distances between all origin-destination pairs.
    Supports traffic-aware durations for driving mode.
    """
    if not request.origins or not request.destinations:
        raise HTTPException(status_code=400, detail="origins and destinations must not be empty.")

    origin_tuples = [(o.lat, o.lon) for o in request.origins]
    dest_tuples = [(d.lat, d.lon) for d in request.destinations]
    departure = request.departure_time or datetime.now()
    avoid = request.avoid or []

    try:
        raw = await asyncio.to_thread(
            get_distance_matrix,
            origin_tuples, dest_tuples,
            request.mode, departure, avoid, request.traffic_model,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    cells = []
    for o_idx, row in enumerate(raw.get("rows", [])):
        for d_idx, element in enumerate(row.get("elements", [])):
            status = element.get("status", "UNKNOWN")
            cell = DistanceMatrixCell(
                origin_index=o_idx,
                destination_index=d_idx,
                origin_label=request.origins[o_idx].label,
                destination_label=request.destinations[d_idx].label,
                distance_meters=element.get("distance", {}).get("value") if status == "OK" else None,
                duration_seconds=element.get("duration", {}).get("value") if status == "OK" else None,
                duration_in_traffic_seconds=(
                    element.get("duration_in_traffic", {}).get("value")
                    if status == "OK" and request.mode == "driving" else None
                ),
                status=status,
            )
            cells.append(cell)

    return DistanceMatrixResponse(
        request_id=str(uuid.uuid4()),
        mode=request.mode,
        cells=cells,
        origins=[o.model_dump() for o in request.origins],
        destinations=[d.model_dump() for d in request.destinations],
    )


@router.post("/geocode", response_model=GeocodeResponse)
async def geocode_endpoint(request: GeocodeRequest):
    """
    Convert a place name or address into coordinates.
    Lets callers use human-readable names instead of lat/lon.
    """
    try:
        raw = await asyncio.to_thread(geocode_place, request.query, request.region)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    results = []
    for r in raw:
        loc = r["geometry"]["location"]
        results.append(GeocodeResult(
            place_id=r.get("place_id", ""),
            formatted_address=r.get("formatted_address", ""),
            lat=loc["lat"],
            lon=loc["lng"],
            types=r.get("types", []),
        ))

    return GeocodeResponse(
        request_id=str(uuid.uuid4()),
        query=request.query,
        results=results,
    )


@router.post("/multimodal", response_model=MultiModalResponse)
async def multimodal_endpoint(request: MultiModalRequest):
    """
    Build a journey where each leg has its own travel mode.
    Example: drive to airport → transit to city center → walk to hotel.
    OSRM is single-mode only — this is impossible without Google Maps.
    """
    if len(request.legs) < 1:
        raise HTTPException(status_code=400, detail="At least one leg is required.")

    departure = request.departure_time or datetime.now()
    current_time = departure

    leg_results = []
    full_geometry = []
    total_distance = 0
    total_duration = 0
    modes_used = []

    for i, leg in enumerate(request.legs):
        origin_tuple = (leg.origin.lat, leg.origin.lon)
        dest_tuple = (leg.destination.lat, leg.destination.lon)

        try:
            raw_seg = await asyncio.to_thread(
                get_route_segment,
                origin_tuple, dest_tuple,
                leg.mode, current_time,
                False, None, "best_guess",
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Leg {i} failed: {str(e)}")

        arrival_time = current_time + timedelta(seconds=raw_seg["duration_seconds"])
        country_iso = _resolve_country_iso(origin_tuple)
        seg_dict = {
            "segment_index": i,
            "start_coord": list(origin_tuple),
            "end_coord": list(dest_tuple),
            "departure_time": current_time.isoformat(),
            "arrival_time": arrival_time.isoformat(),
            "duration_seconds": raw_seg["duration_seconds"],
            "distance_meters": raw_seg["distance_meters"],
            "steps": raw_seg["steps"],
        }
        seg_hooks_raw = build_segment_hooks(seg_dict, country_iso)
        seg_hooks = _dict_to_hooks(seg_hooks_raw)

        geometry = [list(c) for c in raw_seg["geometry"]]
        if i > 0 and geometry:
            full_geometry.extend(geometry[1:])
        else:
            full_geometry.extend(geometry)

        total_distance += raw_seg["distance_meters"]
        total_duration += raw_seg["duration_seconds"]
        modes_used.append(leg.mode)

        leg_results.append(MultiModalLegResult(
            leg_index=i,
            mode=leg.mode,
            origin_label=leg.origin.label,
            destination_label=leg.destination.label,
            start_coord=list(origin_tuple),
            end_coord=list(dest_tuple),
            distance_meters=raw_seg["distance_meters"],
            duration_seconds=raw_seg["duration_seconds"],
            departure_time=current_time.isoformat(),
            arrival_time=arrival_time.isoformat(),
            steps=[StepResult(**s) for s in raw_seg["steps"]],
            geometry=geometry,
            integration_hooks=seg_hooks,
        ))

        # Advance time: arrival + dwell at this stop
        current_time = arrival_time + timedelta(seconds=leg.dwell_seconds)

    return MultiModalResponse(
        request_id=str(uuid.uuid4()),
        legs=leg_results,
        total_distance_meters=total_distance,
        total_duration_seconds=total_duration,
        full_geometry=full_geometry,
        modes_used=list(dict.fromkeys(modes_used)),  # unique, ordered
        scored_at=datetime.now(),
    )


# ---------------------------------------------------------------------------
# /plan — place names in, full itinerary with arrival times out
# ---------------------------------------------------------------------------

def _fmt_time(iso: str) -> str:
    """Format ISO datetime string to human-readable HH:MM."""
    try:
        return datetime.fromisoformat(iso).strftime("%H:%M, %d %b")
    except Exception:
        return iso


def _seconds_label(s: int) -> str:
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60} min"
    h, m = divmod(s, 3600)
    m = m // 60
    return f"{h}h {m}m" if m else f"{h}h"


def _meters_label(m: int) -> str:
    return f"{m / 1000:.1f} km" if m >= 1000 else f"{m} m"


async def _geocode_name(name: str, region: str | None) -> tuple[float, float, str]:
    """Geocode a place name, return (lat, lon, formatted_address)."""
    raw = await asyncio.to_thread(geocode_place, name, region)
    if not raw:
        raise HTTPException(status_code=400, detail=f"Could not geocode place: '{name}'")
    loc = raw[0]["geometry"]["location"]
    return loc["lat"], loc["lng"], raw[0].get("formatted_address", name)


@router.post("/plan", response_model=TripPlanResponse)
async def trip_plan(request: TripPlanRequest):
    """
    Full trip planner using place names.
    - Geocodes origin, all stops, destination automatically
    - Builds the route and calculates per-leg departure + arrival times
    - Returns leg-by-leg description ready for frontend rendering
    - Returns embedded map HTML for direct display
    """
    region = request.region or DEFAULT_REGION
    departure = request.departure_time or datetime.now()
    avoid = request.avoid or []

    # --- Geocode all places concurrently ---
    all_names = [request.origin] + [s.name for s in request.stops] + [request.destination]
    try:
        geocoded = await asyncio.gather(
            *[_geocode_name(n, region) for n in all_names]
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Geocoding failed: {str(e)}")

    origin_lat, origin_lon, origin_addr = geocoded[0]
    dest_lat, dest_lon, dest_addr = geocoded[-1]
    stop_geocodes = geocoded[1:-1]

    # Build tuples for router
    waypoints = (
        [(origin_lat, origin_lon)]
        + [(g[0], g[1]) for g in stop_geocodes]
        + [(dest_lat, dest_lon)]
    )
    dwells = [s.dwell_seconds for s in request.stops]
    per_leg_modes = (
        [s.mode or request.mode for s in request.stops]
        + [request.mode]
    )

    # --- Call Google Maps routing ---
    try:
        raw = await asyncio.to_thread(
            build_multi_stop_route,
            waypoints, departure, dwells,
            request.mode, False,
            avoid, request.traffic_model, per_leg_modes,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    # --- Build resolved stops ---
    resolved_stops = [
        ResolvedStop(name=request.stops[i].name, formatted_address=stop_geocodes[i][2],
                     lat=stop_geocodes[i][0], lon=stop_geocodes[i][1])
        for i in range(len(request.stops))
    ]

    stop_names = [request.origin] + [s.name for s in request.stops] + [request.destination]

    # --- Build leg descriptions ---
    legs_out = []
    full_geometry = []
    for i, seg in enumerate(raw["segments"]):
        from_name = stop_names[i]
        to_name = stop_names[i + 1]

        dep_iso = seg.get("departure_time", departure.isoformat())
        arr_iso = seg.get("arrival_time", dep_iso)

        country_iso = _resolve_country_iso(tuple(seg["start_coord"]))
        seg_hooks_raw = build_segment_hooks(seg, country_iso)
        seg_hooks = _dict_to_hooks(seg_hooks_raw)

        # Collect transit line names
        transit_lines = list({
            s.get("transit_line") for s in seg.get("steps", [])
            if s.get("transit_line")
        })

        geom = [list(c) for c in seg.get("geometry", [])]
        if i > 0 and geom:
            full_geometry.extend(geom[1:])
        else:
            full_geometry.extend(geom)

        mode = seg.get("travel_mode", request.mode).upper()

        legs_out.append(LegDescription(
            leg_index=i,
            mode=mode,
            from_name=from_name,
            to_name=to_name,
            departure_time=_fmt_time(dep_iso),
            arrival_time=_fmt_time(arr_iso),
            duration_label=_seconds_label(seg["duration_seconds"]),
            distance_label=_meters_label(seg["distance_meters"]),
            steps=[StepResult(**s) for s in seg.get("steps", [])],
            geometry=geom,
            transit_lines=transit_lines,
            integration_hooks=seg_hooks,
        ))

    # --- Generate embedded Folium map HTML ---
    map_html = None
    try:
        import folium
        from ...map_renderer import MODE_COLORS, _seconds_to_label, _meters_to_label, ALT_COLORS

        first_geom = legs_out[0].geometry if legs_out else []
        if first_geom:
            start = first_geom[0]
            fmap = folium.Map(location=start, zoom_start=12, tiles="CartoDB dark_matter")

            mode_colors_map = {
                "DRIVING": "#F4A261", "TRANSIT": "#00ADB5",
                "WALKING": "#A8DADC", "BICYCLING": "#E9C46A",
            }

            for leg in legs_out:
                color = mode_colors_map.get(leg.mode, "#00ADB5")
                if leg.geometry:
                    folium.PolyLine(
                        leg.geometry, color=color, weight=6, opacity=0.9,
                        tooltip=f"{leg.mode}: {leg.duration_label} / {leg.distance_label}",
                        popup=folium.Popup(
                            f"<b>{leg.from_name} → {leg.to_name}</b><br>"
                            f"Mode: {leg.mode}<br>Depart: {leg.departure_time}<br>"
                            f"Arrive: {leg.arrival_time}<br>Duration: {leg.duration_label}",
                            max_width=250,
                        ),
                    ).add_to(fmap)
                    # Midpoint time label
                    mid = leg.geometry[len(leg.geometry) // 2]
                    folium.Marker(
                        location=mid,
                        icon=folium.DivIcon(
                            html=f'<div style="font-size:10px;color:{color};font-weight:bold;'
                                 f'text-shadow:0 0 3px #000;white-space:nowrap;">'
                                 f'{leg.duration_label}</div>',
                            icon_size=(70, 20), icon_anchor=(35, 10),
                        )
                    ).add_to(fmap)

            # Markers
            all_coords = (
                [(origin_lat, origin_lon)]
                + [(g[0], g[1]) for g in stop_geocodes]
                + [(dest_lat, dest_lon)]
            )
            marker_colors = ["green"] + ["orange"] * len(stop_geocodes) + ["red"]
            marker_icons = ["play"] + ["pause"] * len(stop_geocodes) + ["flag-checkered"]
            for idx, (coord, col, icon) in enumerate(zip(all_coords, marker_colors, marker_icons)):
                folium.Marker(
                    location=coord,
                    popup=folium.Popup(stop_names[idx], max_width=200),
                    icon=folium.Icon(color=col, icon=icon, prefix="fa"),
                ).add_to(fmap)

            # Summary overlay
            total_dur = _seconds_to_label(raw["total_duration_seconds"])
            total_dist = _meters_to_label(raw["total_distance_meters"])
            arr_label = _fmt_time(raw["segments"][-1].get("arrival_time", ""))
            fmap.get_root().html.add_child(folium.Element(f"""
            <div style='position:fixed;top:10px;right:10px;z-index:9999;background:#1a1a2e;
                        color:#eee;padding:12px 16px;border-radius:8px;font-family:monospace;
                        font-size:13px;border:1px solid #444;min-width:190px;'>
                <b style='color:#00ADB5'>Trip Plan</b><br>
                From: {request.origin}<br>
                To: {request.destination}<br>
                Depart: {departure.strftime('%H:%M, %d %b')}<br>
                Arrive: {arr_label}<br>
                Duration: <b>{total_dur}</b><br>
                Distance: <b>{total_dist}</b>
            </div>
            """))

            map_html = fmap._repr_html_()
    except Exception:
        map_html = None

    last_seg = raw["segments"][-1]
    arrival_iso = last_seg.get("arrival_time", departure.isoformat())

    return TripPlanResponse(
        request_id=str(uuid.uuid4()),
        origin=ResolvedStop(name=request.origin, formatted_address=origin_addr,
                            lat=origin_lat, lon=origin_lon),
        destination=ResolvedStop(name=request.destination, formatted_address=dest_addr,
                                 lat=dest_lat, lon=dest_lon),
        stops=resolved_stops,
        departure_time=_fmt_time(departure.isoformat()),
        arrival_time=_fmt_time(arrival_iso),
        total_duration_label=_seconds_label(raw["total_duration_seconds"]),
        total_distance_label=_meters_label(raw["total_distance_meters"]),
        total_duration_seconds=raw["total_duration_seconds"],
        total_distance_meters=raw["total_distance_meters"],
        legs=legs_out,
        full_geometry=full_geometry,
        modes_used=list(dict.fromkeys(leg.mode for leg in legs_out)),
        map_html=map_html,
    )
