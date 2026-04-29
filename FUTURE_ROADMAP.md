# Zoop Route Planner — Future Roadmap

This document tracks all planned enhancements, upcoming features, and technical improvements for the Zoop Route Planner. Items are ordered by priority.

---

## 1. Nearby Hotels & Restaurants (Next Priority)

**Status:** Planned
**API:** Google Places Nearby Search

### What it does
Each node in the trip timeline (origin, stops, destination) will have a search button. Clicking it opens a panel showing nearby hotels and restaurants within a configurable radius, with map markers.

### Implementation Plan
- **Backend endpoint:** `GET /api/v1/routes/nearby?lat=&lon=&type=lodging&radius=1000`
  - Uses `gmaps.places_nearby(location, radius, type)`
  - Types: `lodging` (hotels), `restaurant`
  - Returns: name, rating, price_level, vicinity, lat, lon, photo_reference, place_id
- **Photo endpoint:** `GET /api/v1/routes/place-photo?ref=<photo_reference>&maxwidth=400`
  - Lazy-loaded — only fetched when user scrolls to the card
- **Place details endpoint:** `GET /api/v1/routes/place-details?place_id=`
  - On-demand — only fetched when user clicks "Get Details"
  - Returns: phone, opening hours, website, full address

### Frontend
- 🏨 button on each timeline node (origin, stops, destination)
- Slide-in panel with Hotels / Restaurants tabs
- Card per result: name, rating stars, price level (₪₪₪), distance, address
- Tapping a card drops a map marker with info window
- "Get Details" expands to show phone + hours

### Live Location Support
- GPS button in panel header: `navigator.geolocation.getCurrentPosition()`
- Works on localhost without HTTPS
- Production requires HTTPS (easy with nginx + Let's Encrypt)

### Cost Per Search
| Action | API Call | Cost |
|---|---|---|
| Nearby Search (hotels) | 1 call | $0.032 |
| Nearby Search (restaurants) | 1 call | $0.032 |
| Photo (per photo) | 1 call | $0.007 |
| Place Details | 1 call | $0.017 |

**Mitigation:** Cache nearby results by `(lat_rounded_3dp, lon_rounded_3dp, type, radius)` for 30 minutes in Redis.

---

## 2. Cost Optimization & Caching

**Status:** Planned
**Priority:** High — directly reduces Google Maps API spend

### A. Redis Geocode Cache (Biggest Win)
Place names → coordinates never change. Cache indefinitely.

```
Key:   geocode:{sha256(place_name.lower())}
Value: {lat, lon, formatted_address}
TTL:   No expiry
```

**Impact:** A 3-stop trip currently makes 5 geocode calls. With cache, repeat queries = 0 calls.

### B. Route Cache
Same origin + destination + mode + departure hour = same route (traffic varies by hour, not minute).

```
Key:   route:{sha256(origin_lat+dest_lat+mode+hour)}
Value: Full route response JSON
TTL:   10 minutes
```

**Impact:** Compare-modes (3 calls) repeated for same trip = 0 calls on second request.

### C. Autocomplete Session Tokens
Google bills Places Autocomplete per session if session tokens are used correctly. Without them, each keystroke is billed separately.

- Generate a UUID session token per input focus event
- Pass it with every autocomplete request for that field
- Session ends when user selects a result
- **Savings: up to 80% on Places Autocomplete billing**

### D. API Call Budget per Feature (Current vs Optimized)

| Action | Current Calls | Optimized Calls | Savings |
|---|---|---|---|
| Plan A→B | 3 | 3 (1st time), 0 (cached) | 100% on repeats |
| Plan A→2stops→B | 5 | 5 (1st), 0 (cached) | 100% on repeats |
| Compare modes | 3 | 3 (1st), 0 (cached) | 100% on repeats |
| Autocomplete (per session) | ~10 keystrokes | 1 session charge | ~90% |
| Nearby search | 2/search | 0 (30min cache) | 100% on repeats |

### E. Google Maps Monthly Cost Estimate (No Cache)
Assuming 1,000 trips/month, 3 waypoints each:

| API | Calls/month | Cost |
|---|---|---|
| Directions | 1,000 | $5.00 |
| Geocoding | 5,000 | $25.00 |
| Places Autocomplete | 30,000 keystrokes | ~$17.00 |
| Distance Matrix | 500 | $1.00 |
| **Total** | | **~$48/month** |

With Redis caching, estimated reduction to **~$12/month** at same volume.

---

## 3. Cab Services Integration

**Status:** Planned

### Providers
| Country | Provider | API Availability |
|---|---|---|
| Saudi Arabia | Careem | Partner API (requires agreement) |
| Morocco | Heetch | Partner API |
| MENA-wide | Mozio | Public API available |

### Fare Estimation (Offline Formula)
While waiting for API agreements, use distance-based estimation:

**Careem (Saudi Arabia):**
- Base fare: SAR 3.00
- Per km: SAR 1.50
- Per minute: SAR 0.50
- Surge: 1.0–2.5× (assume 1.0 off-peak)

**Heetch (Morocco):**
- Base fare: MAD 8.00
- Per km: MAD 3.50
- Per minute: MAD 0.80

### UX — Mode Comparison Cards with Cost
Each compare card will show:
```
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│    TRANSIT      │  │    DRIVING      │  │    WALKING      │
│  ✓ Recommended  │  │                 │  │                 │
│   1h 5min       │  │    28 min       │  │   3h 20min      │
│   ~SAR 4        │  │ ~SAR 38 Careem  │  │   Free          │
│ ⚖️ Best Value   │  │ ⚡ Fastest      │  │ 💪 Healthy      │
└─────────────────┘  └─────────────────┘  └─────────────────┘
```

Labels:
- `⚡ Fastest` — lowest duration
- `💰 Cheapest` — lowest estimated cost
- `⚖️ Best Value` — composite score (time + cost normalized)

---

## 4. Frontend → Production React / Next.js

**Status:** Planned (Flask is temporary)

The Flask frontend is a thin proxy. All business logic lives in FastAPI. Migration is straightforward.

### Component Map
```
App
├── Sidebar
│   ├── PlaceInput (autocomplete)
│   ├── StopsList (dynamic stops)
│   ├── ModeSelector
│   ├── DepartureTimePicker
│   ├── AvoidChips
│   └── PlanButton
├── MapPanel
│   ├── GoogleMap (google-maps-react or @vis.gl/react-google-maps)
│   ├── RoutePolylines (animated, per-leg color)
│   └── PlaceMarkers
├── TimelinePanel
│   ├── TimelineNode (per stop)
│   ├── LegConnector
│   │   ├── ModeBadge
│   │   ├── StepDrawer (expandable)
│   │   └── CompareButton
│   └── HooksBar
└── ComparePanel
    ├── LegTitle
    └── ModeCards (transit | driving | walking)
```

### State Management
- **Zustand** — lightweight, no boilerplate
- Stores: `tripStore` (plan result), `compareStore` (compare result), `mapStore` (active polylines)

### API Layer
- All calls go through `lib/api.ts` — thin wrappers around the FastAPI endpoints
- No logic in components — pure UI

---

## 5. Authentication & User Accounts

**Status:** Future

- JWT-based auth (FastAPI Users library)
- Save trips to user profile (PostgreSQL)
- Trip history with replay
- Favorite places (stored geocode results = free, no API call)
- Shared trips between users

---

## 6. Share & Export

**Status:** Planned (easy to implement)

### Share via URL
Encode trip parameters in the URL:
```
/?from=Riyadh+Saudi+Arabia&to=King+Khalid+Airport&stop1=Diriyah&mode=driving
```
On page load, pre-fill and auto-submit if params present.

### Export Itinerary
- **PDF** — server-side with WeasyPrint or client-side with jsPDF
- **Plain text copy** — formatted leg-by-leg itinerary to clipboard
- **Calendar event** — .ics file with departure/arrival times per leg

---

## 7. Real-Time Features

**Status:** Future

### Traffic Alert on Active Route
- On plan completion, compare `duration` vs `duration_in_traffic`
- If `duration_in_traffic > duration × 1.3` → show yellow warning badge
- "⚠️ 30% longer than usual due to traffic"

### "Leave By" Reverse ETA
Currently: "I leave at X, when do I arrive?"
New: "I need to arrive by Y, when should I leave?"

Google Directions API supports `arrival_time` parameter for transit. For driving, binary search departure times until arrival_time ≤ target.

### Departure Time Slider
- Drag slider from "Now" to +6 hours
- Debounced re-query (500ms after drag stops)
- Map and timeline update live

---

## 8. Zoop Ecosystem Full Integration

**Status:** Planned

### eSIM — Celitech API
- Current: hook returns `{activation_required: true, country_iso: "SA", carrier_hint: "STC"}`
- Future: Call Celitech API → return real plan options + pricing
- Deep link to Celitech activation flow

### Ground Transport — Real Booking Links
- Careem: `https://www.careem.com/ride?pickup={lat,lon}&drop={lat,lon}`
- Heetch: Deep link with pickup/dropoff pre-filled
- Mozio: API for airport transfer pricing

### Hotels — Expedia Rapid API
- Endpoint: `/hotels/search` with lat/lon + check-in/check-out
- Show top 5 hotels near destination with price per night
- Deep link to Expedia booking page

### Activities — Viator API
- Endpoint: products search by lat/lon + date
- Show top 5 activities near each waypoint
- Deep link to Viator booking

---

## 9. Expand to More Countries

**Status:** Partially done (UAE + Egypt bounding boxes exist in `hook_builder.py`)

### What's needed per new country:
1. Add bounding box to `_COUNTRY_BBOXES` in `hook_builder.py`
2. Add eSIM carrier hint to `_carrier_hint()` in `hook_builder.py`
3. Add transport provider hint to `_resolve_ground_transport_hint()` in `hook_builder.py`
4. Update autocomplete country restriction in `router.py` (`autocomplete_place`)
5. Update `DEFAULT_REGION` in `config.py` if needed

### Countries in pipeline
| Country | ISO | Status |
|---|---|---|
| Morocco | MA | Live |
| Saudi Arabia | SA | Live |
| UAE | AE | Hooks ready, needs autocomplete |
| Egypt | EG | Hooks ready, needs autocomplete |
| Jordan | JO | Not started |
| Kuwait | KW | Not started |

---

## 10. API Hardening for Production

**Status:** Required before production deployment

### Rate Limiting
```python
# slowapi (FastAPI rate limiter)
@limiter.limit("30/minute")
async def plan(...):
```

Limits:
- `/plan` — 30 req/min per IP
- `/autocomplete` — 60 req/min per IP
- `/compare-modes` — 15 req/min per IP (3× Directions calls each)

### Multiple API Keys with Round-Robin
```python
KEYS = [os.getenv(f"GOOGLE_MAPS_API_KEY_{i}") for i in range(1, 4)]
# Round-robin per request to spread quota
```

Prevents single-key rate limit hits during spikes.

### Structured Logging
- Request ID per call (already generated)
- Log: endpoint, duration, Google API calls made, cost estimate
- Ship to Datadog / CloudWatch / Grafana Loki

### Health & Monitoring
- `/health` endpoint already exists
- Add: response time p95, Google API error rate, cache hit rate metrics
- PagerDuty alert if Google API returns >5% errors in 5 min window

---

## 11. Offline / Fallback Mode

**Status:** Future research

If Google Maps API is unavailable or quota is exceeded:
- Fall back to OSRM for driving routes (self-hosted, free)
- Show degraded mode banner: "Using offline routing — transit not available"
- Cache last-known route for repeated identical trips

---

## Summary Priority Order

| # | Feature | Effort | Impact |
|---|---|---|---|
| 1 | Nearby Hotels & Restaurants | Medium | High |
| 2 | Redis Caching | Medium | High (cost) |
| 3 | Cab cost estimation (offline formula) | Low | High |
| 4 | Share via URL params | Low | Medium |
| 5 | Traffic alert badge | Low | Medium |
| 6 | Autocomplete session tokens | Low | Medium (cost) |
| 7 | "Leave by" reverse ETA | Medium | High |
| 8 | React/Next.js migration | High | High (production) |
| 9 | UAE + Egypt autocomplete | Low | Medium |
| 10 | Expedia / Viator integration | High | High |
| 11 | Auth + user accounts | High | Medium |
| 12 | Rate limiting + API hardening | Medium | Required |
