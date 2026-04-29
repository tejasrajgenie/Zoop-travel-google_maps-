# Implementation Plan — Zoop Route Planner

> **Scope:** Phase 1 (Bug Fixes) → Phase 3 (UI Animations). Phase 2 (Features & Improvements) to be planned separately.
>
> Each step has a self-contained prompt you can paste directly into Claude Code to execute that step.

---

## PHASE 1 — Bug Fixes

> Fix all identified bugs before adding any new features. Steps are ordered by dependency: backend bugs first, then frontend bugs.

---

### 1.1 — UTC Timezone Fix (Backend — `router.py`)

**Problem:** `datetime.now()` produces a timezone-naive local datetime. Google Maps expects UTC. On any server not in UTC, departure times and arrival-time chaining are silently wrong by the server's UTC offset.

**Files:** `google_routing_optimizer/router.py`

**Prompt:**
```
In `google_routing_optimizer/router.py`, fix all datetime.now() calls to be UTC-aware.

Specifically:
1. Add `from datetime import timezone` to the existing datetime import line.
2. Replace every occurrence of `datetime.now()` with `datetime.now(tz=timezone.utc)` — there are occurrences in `get_route_segment`, `build_multi_stop_route`, `optimize_waypoints`, and `get_distance_matrix`.
3. In `_parse_leg`, the `arrival` calculation uses `departure_time + dt.timedelta(seconds=duration)` — ensure this still works when `departure_time` is timezone-aware (it will, no change needed, just verify).
4. In `_build_single_call`, the line `arrival = datetime.fromisoformat(seg["arrival_time"])` must also be timezone-aware — change to `datetime.fromisoformat(seg["arrival_time"]).replace(tzinfo=timezone.utc)` if the ISO string has no offset, or use `datetime.fromisoformat` directly if it already includes timezone info.

Do not change any business logic. Only fix the timezone awareness of all datetime.now() calls.
```

---

### 1.2 — Traffic-Aware Duration in Leg Parsing (Backend — `router.py`)

**Problem:** `_parse_leg` always reads `leg["duration"]["value"]` regardless of `traffic_model`. When `traffic_model="pessimistic"` or `"optimistic"` is requested, Google returns a `duration_in_traffic` field with the actual traffic-adjusted duration. The current code ignores this, displaying baseline durations even when traffic data was requested.

**Files:** `google_routing_optimizer/router.py`

**Prompt:**
```
In `google_routing_optimizer/router.py`, update the `_parse_leg` function to use traffic-aware duration when available.

Changes:
1. Add a `traffic_model: str = "best_guess"` parameter to `_parse_leg`.
2. Inside `_parse_leg`, read duration as:
   ```python
   duration_in_traffic = leg.get("duration_in_traffic", {}).get("value")
   duration = duration_in_traffic if (duration_in_traffic and traffic_model != "best_guess") else leg["duration"]["value"]
   ```
3. Pass `traffic_model` through to `_parse_leg` from both `_build_single_call` and `_build_multi_call`. In `_build_single_call`, you'll need to thread `traffic_model` into the `for i, leg in enumerate(best_raw["legs"])` loop where `_parse_leg` is called. In `_build_multi_call`, it's already available in scope.
4. Do not change the function signature of `build_multi_stop_route` — `traffic_model` is already accepted there. Just thread it down into `_parse_leg`.
```

---

### 1.3 — Autocomplete Session Token Generation (Backend — `router.py`)

**Problem:** The Places Autocomplete API charges $0.00283 per keystroke without a session token, vs $0.017 per completed session. A user typing 6 chars in 2 input fields costs $0.034 without tokens — the same as 12 sessions with tokens. The session token is accepted as a parameter but the caller never generates one.

**Files:** `google_routing_optimizer/router.py`, `google_routing_optimizer/api/routes/routing.py`

**Prompt:**
```
Fix autocomplete session token handling across two files:

In `google_routing_optimizer/router.py`:
- The `autocomplete_place` function already accepts `session_token` — no change needed there.

In `google_routing_optimizer/api/routes/routing.py`, update the `/autocomplete` endpoint:
1. Add `import uuid` (already imported — verify).
2. The endpoint currently calls `autocomplete_place(q, region or None)` with no session token.
3. Add an optional `session_token: str = Query(None)` query parameter to the endpoint.
4. Pass it through: `autocomplete_place(q, region or None, session_token or None)`.
5. The Next.js frontend (`zoop-next/app/api/autocomplete/route.ts`) will need to forward the `session_token` query param from the client. Read that file and add forwarding of a `session_token` param if present in the incoming request's searchParams.

The frontend (`zoop-next/components/PlaceInput.tsx`) should generate a session token once per autocomplete session (when the user first focuses the input) and reuse it for all keystrokes, then clear it when a suggestion is selected. Use `crypto.randomUUID()` for token generation. Add a `sessionToken` ref that is created on focus and nulled on selection.
```

---

### 1.4 — Fix `build_segment_hooks` Travel Mode Source (Backend — `hook_builder.py`)

**Problem:** `build_segment_hooks` reads travel mode from `segment.get("steps", [{}])[0].get("travel_mode", "TRANSIT")`. For segments with no steps (very short legs, geocoded-only segments), this defaults to `"TRANSIT"`, producing wrong eSIM and ground transport hooks. The segment dict already carries `travel_mode` directly.

**Files:** `google_routing_optimizer/api/services/hook_builder.py`

**Prompt:**
```
In `google_routing_optimizer/api/services/hook_builder.py`, fix the `build_segment_hooks` function's travel_mode resolution.

Current line (around line 52):
```python
travel_mode = segment.get("steps", [{}])[0].get("travel_mode", "TRANSIT") if segment.get("steps") else "TRANSIT"
```

Replace with a priority chain:
```python
travel_mode = (
    segment.get("travel_mode")
    or (segment.get("steps") or [{}])[0].get("travel_mode")
    or "DRIVING"
)
```

The priority is: (1) segment-level `travel_mode` field (most reliable — set by `_parse_leg`), (2) first step's `travel_mode` (fallback for legacy segments), (3) default to `"DRIVING"` (more sensible default than `"TRANSIT"` for unknown segments in MENA context).

No other changes to this file.
```

---

### 1.5 — Fix Scorer Edge Case for Tied Dimensions (Backend — `scorer.py`)

**Problem:** When all candidate routes share the same duration (but differ in distance), `norm_dur` is hardcoded to `0.5` for all routes. This means the duration weight contributes equally regardless — correct behavior, but the `0.5` value makes score outputs confusing (the best route scores `0.5 × 0.6 + 1.0 × 0.4 = 0.7` not `1.0`). When a single dimension is tied, all routes are equally good on that axis — use `1.0` not `0.5`.

**Files:** `google_routing_optimizer/api/services/scorer.py`

**Prompt:**
```
In `google_routing_optimizer/api/services/scorer.py`, fix the tied-dimension normalization in `score_and_rank_routes`.

Change the two normalization lines from:
```python
norm_dur = (
    (max_dur - route["total_duration_seconds"]) / (max_dur - min_dur)
    if max_dur != min_dur else 0.5
)
norm_dist = (
    (max_dist - route["total_distance_meters"]) / (max_dist - min_dist)
    if max_dist != min_dist else 0.5
)
```

To:
```python
norm_dur = (
    (max_dur - route["total_duration_seconds"]) / (max_dur - min_dur)
    if max_dur != min_dur else 1.0
)
norm_dist = (
    (max_dist - route["total_distance_meters"]) / (max_dist - min_dist)
    if max_dist != min_dist else 1.0
)
```

When all routes are tied on a dimension, every route is equally optimal on that axis, so all should receive `1.0` for that component. This ensures the best single route (or tied routes) always scores `1.0`.
```

---

### 1.6 — Remove Folium `map_html` from `/plan` Response (Backend — `routing.py`)

**Problem:** Every `/plan` response embeds a Folium-rendered HTML map (~150–200KB). The Next.js frontend never reads `map_html`. It bloats every API response by 30–50× and adds unnecessary Folium rendering overhead on every plan request.

**Files:** `google_routing_optimizer/api/routes/routing.py`, `google_routing_optimizer/api/schemas/response.py`

**Prompt:**
```
Remove the Folium map_html generation from the `/plan` endpoint and schema.

In `google_routing_optimizer/api/routes/routing.py`:
1. Delete the entire Folium map rendering block in `trip_plan` — the section starting with `# --- Generate embedded Folium map HTML ---` through `map_html = None` at the end of the try/except (approximately lines 658–733).
2. Remove `map_html=map_html` from the `TripPlanResponse(...)` constructor call at the end of the function.

In `google_routing_optimizer/api/schemas/response.py`:
1. Find the `TripPlanResponse` model and remove the `map_html: Optional[str] = None` field.

In `google_routing_optimizer/api/routes/routing.py`:
1. Remove the Folium-related imports inside the try block (`import folium`, `from ...map_renderer import ...`) — they're now unused in this file.

Verify no other endpoint uses `map_html`. The standalone `render_map.py` and `map_renderer.py` scripts are unaffected.
```

---

### 1.7 — Add `bicycling` to `/compare-modes` (Backend — `routing.py`)

**Problem:** The `/compare-modes` endpoint hardcodes `modes = ["transit", "driving", "walking"]`. The routing engine already supports `bicycling`. The Next.js `ComparePanel.tsx` already has `BICYCLING` in `MODE_COLOR` and handles it gracefully.

**Files:** `google_routing_optimizer/api/routes/routing.py`

**Prompt:**
```
In `google_routing_optimizer/api/routes/routing.py`, add `bicycling` to the `compare_modes` endpoint.

Find the line:
```python
modes = ["transit", "driving", "walking"]
```

Change to:
```python
modes = ["transit", "driving", "walking", "bicycling"]
```

No other changes needed. The `asyncio.gather` already handles arbitrary number of modes. The `CompareModeResponse` already uses a dict for `results` keyed by mode name. The frontend `ComparePanel.tsx` already has `BICYCLING: "#E9C46A"` in MODE_COLOR and will render it automatically.
```

---

### 1.8 — Fix `animatePolyline` — Use `requestAnimationFrame` + Cancel Leaked Timers (Frontend — `MapView.tsx`)

**Problem:** `animatePolyline` uses `setInterval(16ms)` which is not frame-rate-aware, creates timer leaks when `clearMapObjects` is called (old intervals keep firing against cleared polylines), and queues up on slow devices causing burst updates.

**Files:** `zoop-next/components/MapView.tsx`

**Prompt:**
```
In `zoop-next/components/MapView.tsx`, rewrite `animatePolyline` to use `requestAnimationFrame` instead of `setInterval`, and add proper cleanup.

1. Replace the current `animatePolyline` function with this implementation:
```typescript
function animatePolyline(
  poly: google.maps.Polyline,
  fullPath: google.maps.LatLngLiteral[]
): () => void {
  let cancelled = false;
  let rafId: number;
  const totalPoints = fullPath.length;
  const durationMs = Math.min(1500, Math.max(400, totalPoints * 8));
  let startTime: number | null = null;

  function frame(ts: number) {
    if (cancelled) return;
    if (!startTime) startTime = ts;
    const elapsed = ts - startTime;
    const progress = Math.min(elapsed / durationMs, 1);
    const count = Math.ceil(progress * totalPoints);
    poly.setPath(fullPath.slice(0, count));
    if (progress < 1) {
      rafId = requestAnimationFrame(frame);
    }
  }
  rafId = requestAnimationFrame(frame);
  return () => { cancelled = true; cancelAnimationFrame(rafId); };
}
```

2. Add a `cancelAnimsRef = useRef<(() => void)[]>([])` ref to track cancel functions.

3. In `clearMapObjects`, call each cancel function before clearing:
```typescript
function clearMapObjects() {
  cancelAnimsRef.current.forEach(cancel => cancel());
  cancelAnimsRef.current = [];
  markersRef.current.forEach(m => m.setMap(null));
  markersRef.current = [];
  polylinesRef.current.forEach(p => p?.setMap(null));
  polylinesRef.current = [];
}
```

4. Wherever `animatePolyline(poly, path)` is called (two places: plan render loop and override render), store the returned cancel function:
```typescript
const cancel = animatePolyline(poly, path);
cancelAnimsRef.current.push(cancel);
```

5. The animation duration is now proportional to route length (longer routes animate slightly slower) capped between 400ms and 1500ms. This feels more natural than a fixed step count.
```

---

### 1.9 — Add Timeout to Google Maps API Poll (Frontend — `MapView.tsx`)

**Problem:** The `setInterval(100ms)` poll for `window.google?.maps` never times out. If the API key is invalid or the network fails, the interval runs forever with no error shown.

**Files:** `zoop-next/components/MapView.tsx`

**Prompt:**
```
In `zoop-next/components/MapView.tsx`, add a 12-second timeout to the Google Maps API poll, and add a visible error state when the API fails to load.

1. Add a `mapError` state: `const [mapError, setMapError] = useState<string | null>(null);`

2. In the `useEffect` that initializes the map, add a timeout alongside the interval:
```typescript
useEffect(() => {
  let elapsed = 0;
  const interval = setInterval(() => {
    if (!containerRef.current || mapRef.current) return;
    elapsed += 100;
    if (elapsed > 12000) {
      clearInterval(interval);
      setMapError("Google Maps failed to load. Check your API key or network connection.");
      return;
    }
    if (!window.google?.maps) return;
    clearInterval(interval);
    // ... existing map initialization code ...
    setIsMapReady(true);
  }, 100);
  return () => clearInterval(interval);
}, []);
```

3. In the JSX return, add an error overlay above the map placeholder:
```tsx
{mapError && (
  <div className="absolute inset-0 flex items-center justify-center bg-[#0b0b18] z-10">
    <div className="text-center px-8">
      <div className="text-[#ff6b6b] text-sm font-semibold mb-1">Map Unavailable</div>
      <div className="text-[#555] text-xs">{mapError}</div>
    </div>
  </div>
)}
```
```

---

### 1.10 — Add Fetch Timeout with AbortController (Frontend — `page.tsx`)

**Problem:** If FastAPI hangs (rate limit, network issue), the spinner runs forever. There's no timeout on any fetch call.

**Files:** `zoop-next/app/page.tsx`

**Prompt:**
```
In `zoop-next/app/page.tsx`, add AbortController-based timeouts to both `handlePlan` and `handleCompareLeg`.

Create a helper at the top of the component (outside the JSX, inside the component function):
```typescript
function fetchWithTimeout(url: string, options: RequestInit, timeoutMs = 20000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  return fetch(url, { ...options, signal: controller.signal }).finally(() =>
    clearTimeout(timer)
  );
}
```

In `handlePlan`, replace:
```typescript
const res = await fetch("/api/plan", { method: "POST", headers: ..., body: ... });
```
with:
```typescript
const res = await fetchWithTimeout("/api/plan", { method: "POST", headers: ..., body: ... }, 20000);
```

In `handleCompareLeg`, replace:
```typescript
const res = await fetch("/api/compare", { method: "POST", headers: ..., body: ... });
```
with:
```typescript
const res = await fetchWithTimeout("/api/compare", { method: "POST", headers: ..., body: ... }, 15000);
```

In the catch block of both handlers, handle the abort case specifically:
```typescript
} catch (e) {
  if ((e as Error).name === "AbortError") {
    setError("Request timed out. The server took too long to respond.");
  } else {
    setError((e as Error).message);
  }
}
```
```

---

### 1.11 — Clear Error State on Comparison Start (Frontend — `page.tsx`)

**Problem:** `setError(null)` is only called at the start of `handlePlan`, not `handleCompareLeg`. A previous plan error message stays visible while a comparison is loading.

**Files:** `zoop-next/app/page.tsx`

**Prompt:**
```
In `zoop-next/app/page.tsx`, in the `handleCompareLeg` function, add `setError(null)` as the first line inside the function body (before the early-return guard).

The function currently starts with:
```typescript
const handleCompareLeg = useCallback(async (legIndex: number) => {
  if (!planData) return;
  // Toggle: clicking the same leg again closes the panel
  if (activeLegIndex === legIndex && compareData) {
```

Add `setError(null);` immediately after the `if (!planData) return;` guard:
```typescript
const handleCompareLeg = useCallback(async (legIndex: number) => {
  if (!planData) return;
  setError(null);
  // Toggle: clicking the same leg again closes the panel
```

No other changes needed.
```

---

### 1.12 — Fix `HooksBar` to Show Per-Leg Hooks (Frontend — `Timeline.tsx`)

**Problem:** `Timeline.tsx` only shows `<HooksBar hooks={lastLeg.integration_hooks} />` — the hooks from the final leg only. For multi-country trips (e.g. Morocco → Saudi Arabia → UAE), only the final country's eSIM and transport hooks appear. Each leg should show its own hooks.

**Files:** `zoop-next/components/Timeline.tsx`

**Prompt:**
```
In `zoop-next/components/Timeline.tsx`, move `HooksBar` inside `LegConnector` so each leg shows its own integration hooks.

1. Pass `hooks` as a prop to `LegConnector`. Update the `ConnectorProps` interface:
```typescript
interface ConnectorProps {
  leg: LegDescription;
  legIndex: number;
  override?: LegOverride;
  isActive: boolean;
  onCompare: (idx: number) => void;
}
```
The `leg` prop already carries `integration_hooks` — use `leg.integration_hooks` directly inside `LegConnector`.

2. At the bottom of the `LegConnector` JSX (after the Compare button, before the closing `</div>`), add:
```tsx
{leg.integration_hooks && (
  <div className="mt-1">
    <HooksBar hooks={leg.integration_hooks} />
  </div>
)}
```

3. Import `HooksBar` at the top of `Timeline.tsx` (it's already imported — verify).

4. In the main `Timeline` component, remove the standalone `HooksBar` render at the bottom:
```tsx
{/* DELETE THIS: */}
{lastLeg && <HooksBar hooks={lastLeg.integration_hooks} />}
```
And remove the `const lastLeg = ...` line that is now unused.

5. Also remove the `const lastLeg` variable declaration since it's no longer needed.
```

---

### 1.13 — Fix `StepsToggle` Dropdown Overflow (Frontend — `Timeline.tsx`)

**Problem:** `StepsToggle` uses `position: absolute` with `top-full`. Inside the horizontally-scrolling timeline container, this dropdown can be clipped. It needs a higher z-index and should be portal-rendered or use `position: fixed` to escape the scroll container.

**Files:** `zoop-next/components/Timeline.tsx`

**Prompt:**
```
In `zoop-next/components/Timeline.tsx`, fix the `StepsToggle` dropdown so it is never clipped by the scrolling timeline container.

The simplest fix without adding a portal library: change the dropdown to use a fixed-position tooltip triggered by a `getBoundingClientRect` calculation.

Replace the `StepsToggle` component with:
```typescript
function StepsToggle({ steps }: { steps: StepResult[] }) {
  const [open, setOpen] = useState(false);
  const btnRef = useRef<HTMLButtonElement>(null);
  const [pos, setPos] = useState({ top: 0, left: 0 });

  function toggle() {
    if (!open && btnRef.current) {
      const r = btnRef.current.getBoundingClientRect();
      setPos({ top: r.bottom + 4, left: r.left });
    }
    setOpen(o => !o);
  }

  return (
    <div className="relative">
      <button
        ref={btnRef}
        onClick={toggle}
        className="text-[10px] text-[#444] hover:text-[#00ADB5] transition-colors mt-1 block"
      >
        {open ? "▼" : "▶"} {steps.length} steps
      </button>
      {open && (
        <div
          className="fixed bg-[#16162a] border border-[#1e1e38] rounded-[7px] p-2.5 w-[240px] max-h-[180px] overflow-y-auto z-[9999] shadow-[0_8px_24px_rgba(0,0,0,0.5)]"
          style={{ top: pos.top, left: pos.left }}
        >
          {steps.map((step, i) => (
            <div
              key={i}
              className="text-[11px] text-[#aaa] py-0.5 border-b border-[#1a1a2e] last:border-none"
            >
              {stripHtml(step.html_instructions)}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

Add `useRef` to the imports at the top of `Timeline.tsx` (it should already be imported — verify).
```

---

### 1.14 — Fix Polyline Z-Index Flash on Override (Frontend — `MapView.tsx`)

**Problem:** When a leg override redraws a polyline, the old polyline is removed immediately before the new one finishes animating — creating a visible gap where no polyline exists for that leg during the animation.

**Files:** `zoop-next/components/MapView.tsx`

**Prompt:**
```
In `zoop-next/components/MapView.tsx`, fix the visual flash when a leg override replaces a polyline.

In the `useEffect` that handles `legOverrides` changes (the one with `Object.entries(legOverrides).forEach`), change the order of operations:

Current order (broken):
1. `oldPoly.setMap(null)` — removes old polyline
2. Create new polyline with `path: []`
3. Start animation

Fixed order — keep old polyline visible until the new one is fully drawn:
```typescript
Object.entries(legOverrides).forEach(([idxStr, override]) => {
  const idx = parseInt(idxStr);
  const oldPoly = polylinesRef.current[idx];

  const mode  = override.mode.toUpperCase();
  const color = MODE_COLOR[mode] ?? "#00ADB5";
  const path  = override.geometry.map(c => ({ lat: c[0], lng: c[1] }));

  const newPoly = new google.maps.Polyline({
    path: [],
    map,
    strokeColor:   color,
    strokeOpacity: 0.95,
    strokeWeight:  6,
    zIndex:        20,
  });
  newPoly.addListener("click", () => onLegClickRef.current(idx));

  // Remove old poly AFTER animation completes, not before
  const cancel = animatePolyline(newPoly, path, () => {
    if (oldPoly) oldPoly.setMap(null);
  });
  cancelAnimsRef.current.push(cancel);
  polylinesRef.current[idx] = newPoly;
});
```

Update the `animatePolyline` signature to accept an optional `onComplete` callback:
```typescript
function animatePolyline(
  poly: google.maps.Polyline,
  fullPath: google.maps.LatLngLiteral[],
  onComplete?: () => void
): () => void {
  // ... existing animation code ...
  // At the end, when progress >= 1, call onComplete?.()
  if (progress >= 1) {
    onComplete?.();
    return;
  }
  rafId = requestAnimationFrame(frame);
}
```

This ensures the old polyline stays visible until the new one is fully drawn, eliminating the gap.
```

---

## PHASE 3 — UI Animations

> Implemented after all Phase 1 bug fixes are confirmed working.

---

### 3.1 — Animated Flow Arrows on Polylines (Quick Win)

**Goal:** Add moving arrows that flow along each leg's polyline, color-coded by travel mode. Built entirely on Google Maps native `icons` API — zero extra dependencies, ~15 lines of new code.

**Files:** `zoop-next/components/MapView.tsx`

**Prompt:**
```
In `zoop-next/components/MapView.tsx`, add animated flowing arrows to each polyline after it finishes drawing.

1. Create an `arrowIntervalIds` ref to track all arrow animation intervals for cleanup:
```typescript
const arrowIntervalsRef = useRef<ReturnType<typeof setInterval>[]>([]);
```

2. In `clearMapObjects`, clear all arrow intervals:
```typescript
arrowIntervalsRef.current.forEach(id => clearInterval(id));
arrowIntervalsRef.current = [];
```

3. Create a helper function `attachFlowingArrows` that adds animated icons to a polyline:
```typescript
function attachFlowingArrows(poly: google.maps.Polyline, color: string, mode: string) {
  // Use dashes for TRANSIT (train-on-track feel), arrows for others
  const isTransit = mode === "TRANSIT";
  const icon: google.maps.Symbol = isTransit
    ? {
        path: "M 0,-1 0,1",
        strokeOpacity: 1,
        strokeWeight: 3,
        scale: 4,
        strokeColor: color,
      }
    : {
        path: google.maps.SymbolPath.FORWARD_CLOSED_ARROW,
        scale: 3,
        strokeColor: color,
        fillColor: color,
        fillOpacity: 0.85,
        strokeWeight: 1,
      };

  const repeat = isTransit ? "18px" : "120px";
  let offset = 0;

  poly.setOptions({
    icons: [{ icon, offset: "0%", repeat }],
  });

  const id = setInterval(() => {
    offset = (offset + (isTransit ? 1.5 : 0.4)) % 100;
    poly.setOptions({
      icons: [{ icon, offset: `${offset}%`, repeat }],
    });
  }, 25);

  arrowIntervalsRef.current.push(id);
  return id;
}
```

4. In the plan render loop (where polylines are created), call `attachFlowingArrows` AFTER `animatePolyline` completes. Update the `animatePolyline` call to use the `onComplete` callback (added in step 1.14):
```typescript
const cancel = animatePolyline(poly, path, () => {
  attachFlowingArrows(poly, color, mode);
});
cancelAnimsRef.current.push(cancel);
```

5. In the override render loop (where override polylines are created), also call `attachFlowingArrows` in the `onComplete`:
```typescript
const cancel = animatePolyline(newPoly, path, () => {
  if (oldPoly) oldPoly.setMap(null);
  attachFlowingArrows(newPoly, color, mode);
});
```

6. When a leg is dimmed (activeLegIndex changes), also fade the arrows:
```typescript
poly.setOptions({
  strokeOpacity: ...,
  icons: poly.get("icons")
    ? [{ ...poly.get("icons")[0], icon: { ...poly.get("icons")[0].icon, strokeOpacity: opacity, fillOpacity: opacity * 0.85 } }]
    : undefined,
});
```
Or more simply — the icon inherits strokeOpacity from the polyline via `strokeOpacity: 1` override per icon, so dimming the polyline's `strokeOpacity` is enough for the dash-style transit icons. Arrow-style icons have their own fillOpacity, so also update those.

Result: Driving legs show flowing closed arrows. Transit legs show animated dashes (like a train track). Walking and bicycling legs show flowing open arrows in their respective colors.
```

---

### 3.2 — Moving Vehicle Marker Along Route

**Goal:** After the route is drawn, a vehicle emoji (🚗 / 🚆 / 🚶 / 🚲) animates from the start to end of each leg sequentially. Uses `requestAnimationFrame` with haversine-based linear interpolation for smooth, speed-proportional motion.

**Files:** `zoop-next/components/MapView.tsx`

**Prompt:**
```
In `zoop-next/components/MapView.tsx`, add a sequential vehicle marker animation that runs after all polylines are drawn.

1. Add a ref to track vehicle markers for cleanup:
```typescript
const vehicleMarkersRef = useRef<google.maps.Marker[]>([]);
```

2. In `clearMapObjects`, also clear vehicle markers:
```typescript
vehicleMarkersRef.current.forEach(m => m.setMap(null));
vehicleMarkersRef.current = [];
```

3. Add a haversine helper (degrees → approximate meters, used only for distance ratios):
```typescript
function segmentLength(a: google.maps.LatLngLiteral, b: google.maps.LatLngLiteral): number {
  const dLat = (b.lat - a.lat) * Math.PI / 180;
  const dLng = (b.lng - a.lng) * Math.PI / 180;
  return Math.sqrt(dLat * dLat + dLng * dLng); // unitless — only used for ratios
}
```

4. Add the `animateVehicle` function:
```typescript
function animateVehicle(
  map: google.maps.Map,
  path: google.maps.LatLngLiteral[],
  mode: string,
  durationMs: number,
  onDone?: () => void
): () => void {
  const ICONS: Record<string, string> = {
    DRIVING: "🚗", TRANSIT: "🚆", WALKING: "🚶", BICYCLING: "🚲",
  };

  // Precompute cumulative distances for uniform-speed interpolation
  const lens: number[] = [0];
  for (let i = 1; i < path.length; i++) {
    lens.push(lens[i-1] + segmentLength(path[i-1], path[i]));
  }
  const total = lens[lens.length - 1] || 1;

  const marker = new google.maps.Marker({
    map,
    position: path[0],
    label: { text: ICONS[mode] ?? "🚗", fontSize: "22px" },
    icon: { path: google.maps.SymbolPath.CIRCLE, scale: 0 },
    zIndex: 100,
  });
  vehicleMarkersRef.current.push(marker);

  let cancelled = false;
  let start: number | null = null;
  let rafId: number;

  function frame(ts: number) {
    if (cancelled) return;
    if (!start) start = ts;
    const t = Math.min((ts - start) / durationMs, 1);
    const target = t * total;

    let lo = 0, hi = lens.length - 2;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (lens[mid] <= target) lo = mid; else hi = mid - 1;
    }
    const segT = (target - lens[lo]) / ((lens[lo+1] - lens[lo]) || 1);
    marker.setPosition({
      lat: path[lo].lat + segT * (path[lo+1].lat - path[lo].lat),
      lng: path[lo].lng + segT * (path[lo+1].lng - path[lo].lng),
    });

    if (t < 1) {
      rafId = requestAnimationFrame(frame);
    } else {
      marker.setMap(null);
      onDone?.();
    }
  }
  rafId = requestAnimationFrame(frame);
  return () => { cancelled = true; cancelAnimationFrame(rafId); marker.setMap(null); };
}
```

5. After ALL polylines finish drawing (i.e. the longest animation completes), start vehicle animations sequentially — one leg at a time:
```typescript
function runVehicleSequence(legs: { path: google.maps.LatLngLiteral[], mode: string }[], map: google.maps.Map, i = 0) {
  if (i >= legs.length || !mapRef.current) return;
  const { path, mode } = legs[i];
  const durationMs = Math.max(1500, path.length * 12);
  const cancel = animateVehicle(map, path, mode, durationMs, () => {
    runVehicleSequence(legs, map, i + 1);
  });
  cancelAnimsRef.current.push(cancel);
}
```

6. After the plan polylines are drawn, collect leg paths and trigger the sequence:
```typescript
// After polylinesRef.current is fully populated:
const legPaths = planData.legs.map((leg, i) => {
  const override = legOverrides[i];
  const geometry = override ? override.geometry : leg.geometry;
  const mode = (override ? override.mode : leg.mode).toUpperCase();
  return { path: geometry.map(c => ({ lat: c[0], lng: c[1] })), mode };
});

// Delay start until the longest polyline animation finishes (approx)
const maxAnimMs = Math.max(...legPaths.map(l => Math.min(1500, Math.max(400, l.path.length * 8))));
setTimeout(() => runVehicleSequence(legPaths, map), maxAnimMs + 100);
```

This produces a "journey replay" effect: after the route draws, the vehicle travels each leg sequentially from origin to destination.
```

---

### 3.3 — Highlight Active Leg with Pulsing Effect

**Goal:** When the user hovers or clicks a polyline to compare, the active leg should pulse gently (weight oscillation) to draw attention, rather than just dimming the others.

**Files:** `zoop-next/components/MapView.tsx`

**Prompt:**
```
In `zoop-next/components/MapView.tsx`, add a pulsing stroke-weight animation to the active leg polyline when `activeLegIndex` is not null.

1. Add a pulse interval ref:
```typescript
const pulseIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
```

2. In `clearMapObjects`, clear the pulse interval:
```typescript
if (pulseIntervalRef.current) {
  clearInterval(pulseIntervalRef.current);
  pulseIntervalRef.current = null;
}
```

3. In the `useEffect` that dims/restores polylines on `activeLegIndex` change, add pulse logic:
```typescript
useEffect(() => {
  // Clear any existing pulse
  if (pulseIntervalRef.current) {
    clearInterval(pulseIntervalRef.current);
    pulseIntervalRef.current = null;
  }

  polylinesRef.current.forEach((poly, i) => {
    if (!poly) return;
    if (activeLegIndex === null) {
      poly.setOptions({ strokeOpacity: 0.9, strokeWeight: 5 });
    } else if (i === activeLegIndex) {
      poly.setOptions({ strokeOpacity: 0.95, strokeWeight: 7 });
      // Pulse weight between 6 and 9
      let growing = true;
      let weight = 7;
      pulseIntervalRef.current = setInterval(() => {
        weight += growing ? 0.4 : -0.4;
        if (weight >= 9) growing = false;
        if (weight <= 6) growing = true;
        poly.setOptions({ strokeWeight: weight });
      }, 50);
    } else {
      poly.setOptions({ strokeOpacity: 0.25, strokeWeight: 4 });
    }
  });
}, [activeLegIndex]);
```

This creates a gentle breathing effect on the leg being compared, making it visually obvious which leg is selected without being distracting.
```

---

## Completion Checklist

### Phase 1 — Bug Fixes

- [ ] **1.1** UTC timezone fix — `router.py`
- [ ] **1.2** Traffic-aware duration — `router.py`
- [ ] **1.3** Autocomplete session tokens — `router.py`, `routing.py`, `PlaceInput.tsx`
- [ ] **1.4** `build_segment_hooks` travel mode — `hook_builder.py`
- [ ] **1.5** Scorer tied-dimension fix — `scorer.py`
- [ ] **1.6** Remove Folium `map_html` — `routing.py`, `response.py`
- [ ] **1.7** Add `bicycling` to compare-modes — `routing.py`
- [ ] **1.8** `requestAnimationFrame` polyline animation — `MapView.tsx`
- [ ] **1.9** Google Maps API poll timeout — `MapView.tsx`
- [ ] **1.10** Fetch timeout with AbortController — `page.tsx`
- [ ] **1.11** Clear error on comparison start — `page.tsx`
- [ ] **1.12** Per-leg hooks in Timeline — `Timeline.tsx`
- [ ] **1.13** StepsToggle overflow fix — `Timeline.tsx`
- [ ] **1.14** Polyline z-index flash on override — `MapView.tsx`

### Phase 3 — UI Animations

- [ ] **3.1** Flowing arrows on polylines (built-in Google Maps icons)
- [ ] **3.2** Moving vehicle marker (sequential leg-by-leg animation)
- [ ] **3.3** Pulsing active leg highlight

---

## Dependency Order

```
1.1 → 1.2 (both in router.py — do together)
1.8 → 1.14 → 3.1 → 3.2 → 3.3 (all MapView.tsx — do in sequence)
1.3 (spans 3 files — do last among backend fixes)
1.6 → verify response.py schema matches (do before running server)
All Phase 1 complete → then Phase 3
```
