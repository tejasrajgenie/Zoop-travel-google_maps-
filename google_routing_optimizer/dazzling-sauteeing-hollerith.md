# Zoop Routing Backbone API

## Context
Building the Google Maps-powered routing backbone for the Zoop End-to-End Travel Execution System. This API accepts start + intermediate waypoints + destination and returns a ranked best route plus alternatives. It will serve as the integration layer that feeds into eSIM activation (Celitech), ground transport (Mozio/Careem), accommodation (Expedia Rapid), and activities (Viator) APIs.

---

## Current State
`D:\genie ai\map_box\google_routing_optimizer\` has working code but two key limitations:
- `router.py:107` — hardcodes `mode="transit"` in `build_multi_stop_route`
- `router.py:36` — always takes `directions_result[0]`, no alternatives support
- No HTTP API layer — only callable as Python functions
we need to add these as well

---

## File Structure (new files marked NEW)

```
google_routing_optimizer/
├── __init__.py                      (NEW - makes it a proper package)
├── config.py                        (unchanged)
├── router.py                        (MODIFIED)
├── map_renderer.py                  (unchanged)
├── test_routing.py                  (unchanged)
├── requirements.txt                 (MODIFIED - add fastapi, uvicorn, pydantic)
└── api/
    ├── __init__.py                  (NEW)
    ├── main.py                      (NEW - FastAPI app)
    ├── routes/
    │   ├── __init__.py              (NEW)
    │   └── routing.py               (NEW - endpoint handlers)
    ├── schemas/
    │   ├── __init__.py              (NEW)
    │   ├── request.py               (NEW - Pydantic input models)
    │   └── response.py              (NEW - Pydantic output models)
    └── services/
        ├── __init__.py              (NEW)
        ├── scorer.py                (NEW - route ranking)
        └── hook_builder.py          (NEW - integration metadata)
```

---

## Step 1 — Modify `router.py`

Extract inline step-parsing (lines 47–64) into a private `_parse_route(route)` helper so it can be reused for multiple alternative routes.

**`get_route_segment` new signature:**
```python
def get_route_segment(start_coord, end_coord, mode="transit", departure_time=None, alternatives=False)
```
- Add `alternatives=alternatives` to `gmaps.directions()` call
- When `alternatives=False`: return existing single dict (backward compatible)
- When `alternatives=True`: iterate `directions_result` list, call `_parse_route` on each, return `list[dict]`

**`build_multi_stop_route` new signature:**
```python
def build_multi_stop_route(waypoints, start_departure_time=None, stop_durations_seconds=None, mode="transit", alternatives=False)
```
- Replace hardcoded `mode="transit"` on line 107 with the `mode` param
- When `alternatives=True`: per segment, pick lowest-duration route to stitch the main route; carry per-segment alternatives in returned payload

---

## Step 2 — Pydantic Schemas

**`api/schemas/request.py`** — `RouteQueryRequest`:
```json
{
  "origin":      { "lat": float, "lon": float, "label": str },
  "destination": { "lat": float, "lon": float, "label": str },
  "waypoints":   [{ "lat": float, "lon": float, "label": str, "dwell_seconds": int }],
  "mode":        "transit|driving|walking|bicycling",  // default: "transit"
  "departure_time": "ISO8601 string",                  // default: now
  "alternatives": bool,                                // default: true
  "region":      "ma|sa|..."                           // default: config.DEFAULT_REGION
}
```

**`api/schemas/response.py`** — `RouteQueryResponse`:
```json
{
  "request_id": "uuid",
  "best_route":   { RouteResult },
  "alternatives": [ { RouteResult }, ... ]
}
```

**`RouteResult`** fields: `route_index`, `score`, `score_breakdown`, `total_distance_meters`, `total_duration_seconds`, `summary_label`, `geometry`, `segments[]`, `integration_hooks`

**`SegmentResult`** fields: `segment_index`, `origin_label`, `destination_label`, `distance_meters`, `duration_seconds`, `departure_time`, `arrival_time`, `travel_mode`, `steps[]`, `geometry`, `integration_hooks`

**`IntegrationHooks`** (per route and per segment):
```json
{
  "esim":            { "activation_required": bool, "country_iso": str, "zone_entry_coord": [lat,lon] },
  "ground_transport":{ "provider_hint": str, "bookable": bool },
  "accommodation":   { "anchor_coord": [lat,lon], "checkin_window_start": str },
  "activities":      { "anchor_coord": [lat,lon], "dwell_seconds": int }
}
```

---

## Step 3 — `api/services/scorer.py`

Min-max normalization across candidate routes (within same origin/destination call), then weighted sum:
```
score(r) = 0.6 * norm_duration(r) + 0.4 * norm_distance(r)
```
Higher score = better (shorter = higher after inversion). Edge cases: single route → score=1.0; all identical → dimension score=0.5.

Weights configurable via env vars `ZOOP_SCORE_DURATION_WEIGHT` / `ZOOP_SCORE_DISTANCE_WEIGHT`.

---

## Step 4 — `api/services/hook_builder.py`

Deterministic metadata builder — maps travel mode + country to API hints:
- `build_route_hooks(route, origin, destination)` — accommodation anchor = destination, activities = waypoints
- `build_segment_hooks(segment, country_iso)` — eSIM zone = segment start coord, transport hint by mode+distance
- `_resolve_country_iso(coord)` — bounding box lookup, no external call (MA/SA/AE hardcoded for MVP)
- `_resolve_ground_transport_hint(travel_mode, distance_m)` → Careem/Heetch/Mozio/None

---

## Step 5 — FastAPI Endpoints (`api/routes/routing.py`)

### `POST /api/v1/routes/query`
Flow: parse request → call `build_multi_stop_route(mode, alternatives=True)` → `score_and_rank_routes()` → attach hooks → return response

### `POST /api/v1/routes/compare-modes`
Same body minus `mode`. Calls query logic for `["driving","transit","walking"]` concurrently via `asyncio.gather` + `asyncio.to_thread` (googlemaps SDK is synchronous). Returns all three results + `recommended_mode`.

### `GET /api/v1/health`
Returns `{ status, gmaps_client_initialized, default_region, timestamp }`

---

## Step 6 — `api/main.py`

```python
app = FastAPI(title="Zoop Routing API", version="1.0.0")
app.include_router(routing_router, prefix="/api/v1/routes")
```

Run: `uvicorn google_routing_optimizer.api.main:app --reload --port 8000`

---

## Step 7 — `requirements.txt` additions
```
fastapi>=0.111.0
uvicorn[standard]>=0.29.0
pydantic>=2.7.0
```

---

## Build Order
1. `__init__.py` (root package)
2. Modify `router.py` (extract `_parse_route`, add `alternatives` + `mode` params)
3. `api/schemas/request.py` + `api/schemas/response.py`
4. `api/services/scorer.py`
5. `api/services/hook_builder.py`
6. `api/routes/routing.py`
7. `api/main.py`
8. Update `requirements.txt`

---

## Verification
1. Run existing `test_routing.py` — must still pass (default args are backward compatible)
2. `pip install -r requirements.txt`
3. `uvicorn google_routing_optimizer.api.main:app --reload --port 8000`
4. `GET http://localhost:8000/api/v1/health` → `{"status":"ok"}`
5. `POST /api/v1/routes/query` with Riyadh/Casablanca coords → verify `best_route` + `alternatives` in response
6. `POST /api/v1/routes/compare-modes` → verify 3 mode results returned
7. Check `integration_hooks.esim.country_iso` matches expected country for test coords
