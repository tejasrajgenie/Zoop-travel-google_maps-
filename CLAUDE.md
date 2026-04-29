# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the System

Two processes must run simultaneously (both require the virtualenv at `routing/`):

```bash
# Terminal 1 — FastAPI backend (port 8000)
# Run from D:/genie ai/map_box/
"routing/Scripts/python.exe" -m uvicorn google_routing_optimizer.api.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2 — Flask frontend (port 5000)
cd "D:/genie ai/map_box/frontend"
"../routing/Scripts/python.exe" app.py
```

**Activate virtualenv (Git Bash):**
```bash
source "D:/genie ai/map_box/routing/Scripts/activate"
```

**Install dependencies:**
```bash
pip install -r google_routing_optimizer/requirements.txt
pip install flask
```

**Quick API check:**
```bash
curl http://localhost:8000/api/v1/routes/health
curl http://localhost:8000/docs   # Swagger UI
```

**Standalone routing test** (no server needed):
```bash
"routing/Scripts/python.exe" google_routing_optimizer/test_routing.py
```

**Standalone map render:**
```bash
"routing/Scripts/python.exe" render_map.py
# Outputs: route_map.html / multimodal_map.html
```

## Architecture

### Two-tier system

```
Flask frontend (5000)  <-->  FastAPI backend (8000)  <-->  Google Maps APIs
```

The Flask app (`frontend/app.py`) is a thin proxy — it only injects the Google Maps API key into `index.html` and forwards `/plan`, `/compare`, `/autocomplete` to FastAPI. All business logic lives in the FastAPI backend.

### Backend package: `google_routing_optimizer/`

| File/Dir | Role |
|---|---|
| `router.py` | All Google Maps API calls — the core engine |
| `api/routes/routing.py` | 9 endpoint handlers (thin wrappers around `router.py`) |
| `api/schemas/request.py` / `response.py` | Pydantic models for all endpoints |
| `api/services/scorer.py` | Min-max normalization: `score = 0.6×duration + 0.4×distance` |
| `api/services/hook_builder.py` | Builds eSIM/transport/accommodation/activity metadata per segment |
| `map_renderer.py` | Folium server-side map rendering (standalone scripts only, not the web UI) |
| `config.py` | Loads `.env`; sets `DEFAULT_REGION = "ma"` |

### Key routing logic in `router.py`

**N+1 → 1 API call optimization:** `build_multi_stop_route()` checks if all legs share the same travel mode. If yes → `_build_single_call()` (one Directions API call with native waypoints). If mixed modes → `_build_multi_call()` (one call per leg, unavoidable).

**Departure time chaining:** Each leg's `departure_time = previous_leg.arrival_time + dwell_seconds`. This is threaded through `_build_single_call()` by parsing arrival times from each leg in the Google response.

**Autocomplete** uses a direct `requests.get()` REST call (not the Python client) because the googlemaps library doesn't support multi-country `components` restriction in a single call.

### Frontend: `frontend/templates/index.html`

Single large HTML file (~1000 lines). Key sections:
- **Form** — origin/destination/stops with dwell time inputs, mode selector, avoid chips
- **Map** — Google Maps JS API rendered inline (WebGL, dark styled); animated polylines drawn segment by segment on load
- **Timeline** — horizontal scrollable vertical timeline with mode badges, departure/arrival times, expandable step-by-step directions
- **Compare flow** — per-leg Compare button queries `/compare` with that leg's coords only, then replaces just that segment's polyline on the map

### Integration hooks (`hook_builder.py`)

Every route response includes hooks for downstream services. Country detection uses GPS bounding boxes defined in `hook_builder.py` for MA, SA, AE, EG. Adding a new country requires: (1) add bounding box, (2) add carrier/provider entries, (3) extend autocomplete `components` restriction in `router.py`.

## Environment Variables

| Variable | File | Description |
|---|---|---|
| `GOOGLE_MAPS_API_KEY` | `google_routing_optimizer/.env` | Required — enables all 4 Google APIs |
| `ZOOP_SCORE_DURATION_WEIGHT` | optional env | Default `0.6` |
| `ZOOP_SCORE_DISTANCE_WEIGHT` | optional env | Default `0.4` |

The Google Maps API key must have **Directions API**, **Distance Matrix API**, **Geocoding API**, and **Places API** enabled in Google Cloud Console.

## Broader Project Context

This routing engine is one component of **Zoop** — an AI-powered travel planning platform. See `context.md` for the full platform architecture (multi-agent AI system planned using Mastra AI + Gemini + Next.js + CopilotKit). The `FUTURE_ROADMAP.md` lists 11 prioritised upcoming features including hotel/restaurant search, Redis caching, cab cost estimation, and migration to Next.js/React.

---

## Implementation Progress

Tick boxes as features are completed. Current overall coverage: **~10–15% of the full platform plan**.

### Infrastructure & Core
- [x] **Mapping & Routing** — Production-grade Google Maps integration: multi-stop, multi-mode, route scoring, N+1→1 call optimization
- [ ] **PostgreSQL / Vector Store** — Stateless API currently; no database, no user data persistence
- [ ] **Redis Caching** — No caching; every request hits Google APIs live

### Frontend
- [x] **Flask/Vanilla JS UI** — Dark-themed proxy frontend with map, timeline, compare flow (temporary)
- [ ] **Next.js 14 App Router** — Migration planned; current frontend is Flask/Vanilla JS
- [ ] **CopilotKit + AG-UI** — No streaming, no chat UI, no real-time event protocol

### AI & Agent Layer
- [ ] **Mastra AI Integration** — No agent framework installed or configured
- [ ] **Centralised Orchestration Agent (COA)** — Zero agent infrastructure
- [ ] **Conversational UI (Natural Language Input)** — No LLM, no NLP, no chat interface
- [ ] **Human-in-the-Loop (HITL) Workflow** — No Mastra suspend/resume workflows

### Specialist Agents
- [ ] **Flight Agent** (Skyscanner / Amadeus) — No flight search; routing only
- [ ] **Hotel Agent** (Booking.com / Expedia EPS) — Hook metadata built, no live hotel search API
- [ ] **Experience Agent** (Viator / GetYourGuide / Tiqets) — Hook metadata built, no live API
- [ ] **Budget Management Agent** — No currency conversion, no budget tracking
- [ ] **User Profile & Preferences Agent** — No user accounts, no preferences storage
- [ ] **Real-time Travel Alert Agent** — Not started
- [ ] **Booking & Confirmation Agent** — No booking execution

### Payment & Auth
- [ ] **FalconPay Payment Integration** — Documented in context only; not implemented
- [ ] **User Authentication** — No auth system
