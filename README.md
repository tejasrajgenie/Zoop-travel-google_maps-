# Zoop Route Planner

A full-stack, Google Maps-powered trip planning API and web UI built for the **Zoop End-to-End Travel Execution System**. Plan multi-stop trips using place names, compare travel modes per leg, and get per-segment integration hooks for eSIM, ground transport, accommodation, and activities — targeting MENA markets (Saudi Arabia & Morocco).

---

## Architecture

```
┌─────────────────────────────────────┐        ┌──────────────────────────────────┐
│   Next.js 14 Frontend               │        │   FastAPI Backend                 │
│   localhost:3000  (PRIMARY)         │◄──────►│   localhost:8000                 │
│                                     │        │                                  │
│  • Dark UI + Google Maps JS API     │        │  • 9 REST endpoints              │
│  • CopilotKit + Gemini AI chat      │        │  • Pydantic validation           │
│  • Place autocomplete               │        │  • Route scoring + ranking       │
│  • Per-leg mode compare             │        │  • Integration hook builder      │
│  • Animated polylines               │        │  • Smart single-call routing     │
│  • Vertical timeline                │        │                                  │
│  • TypeScript + Tailwind CSS        │        │                                  │
└─────────────────────────────────────┘        └──────────────┬───────────────────┘
                                                              │
                                                              ▼
                                              ┌──────────────────────────────────┐
                                              │   Google Maps APIs               │
                                              │                                  │
                                              │  • Directions API                │
                                              │  • Distance Matrix API           │
                                              │  • Geocoding API                 │
                                              │  • Places Autocomplete API       │
                                              └──────────────────────────────────┘
```

> **Note on Flask (`frontend/`):** The Flask app was a temporary proxy used during early development. It is now **deprecated** — the Next.js app (`zoop-next/`) is the production frontend and handles everything Flask did (API key injection, proxying to FastAPI) via Next.js API routes and `.env.local`. You no longer need to run Flask.

---

## Running the Module

Two terminals must run simultaneously.

**Terminal 1 — FastAPI backend (port 8000)**
```bash
# From D:/genie ai/map_box/
"routing/Scripts/python.exe" -m uvicorn google_routing_optimizer.api.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 — Next.js frontend (port 3000)**
```bash
cd "D:/genie ai/map_box/zoop-next"
npm run dev
```

Then open `http://localhost:3000` in your browser.

**Standalone tests (no server required)**
```bash
# Run routing logic test
"routing/Scripts/python.exe" google_routing_optimizer/test_routing.py

# Render a static map (outputs route_map.html / multimodal_map.html)
"routing/Scripts/python.exe" render_map.py
```

**Quick API health check**
```bash
curl http://localhost:8000/api/v1/routes/health
# Swagger UI: http://localhost:8000/docs
```

---

## Features Accomplished

### Core Routing
- **Smart single-call routing** — A→stop1→stop2→B uses ONE Directions API call with native waypoints (not N calls). N+1 calls reduced to 1.
- **Multi-stop route stitching** with dwell times at each intermediate stop
- **Departure time chaining** — each leg's departure = previous leg's arrival + dwell
- **Per-leg travel modes** — drive to station, transit to city, walk to hotel in one trip
- **Alternatives** — Google returns up to 3 route alternatives, ranked by weighted score
- **Traffic model support** — `best_guess`, `pessimistic`, `optimistic`
- **Avoid options** — tolls, highways, ferries

### API Endpoints (9 total)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/routes/plan` | Full trip planner — accepts place names, geocodes automatically |
| POST | `/api/v1/routes/query` | Route query with lat/lon coords |
| POST | `/api/v1/routes/compare-modes` | Transit vs driving vs walking in parallel |
| GET  | `/api/v1/routes/autocomplete` | Place name suggestions (SA + MA only) |
| POST | `/api/v1/routes/optimize-waypoints` | Reorder stops for min travel time |
| POST | `/api/v1/routes/distance-matrix` | N×M travel time grid |
| POST | `/api/v1/routes/geocode` | Place name → coordinates |
| POST | `/api/v1/routes/multimodal` | Mixed-mode journey (different mode per leg) |
| GET  | `/api/v1/routes/health` | API health check |

### Route Scoring
- Min-max normalization across candidate routes
- `score = 0.6 × normalized_duration + 0.4 × normalized_distance`
- Weights configurable via `ZOOP_SCORE_DURATION_WEIGHT` / `ZOOP_SCORE_DISTANCE_WEIGHT` env vars
- Single route → score = 1.0

### Integration Hooks (per route + per segment)
- **eSIM** — country detection by GPS bounding box, carrier hint (STC for SA, Maroc Telecom for MA)
- **Ground transport** — provider hint (Careem for SA, Heetch for MA, Mozio for long-distance)
- **Accommodation** — anchor coord at destination, estimated check-in window
- **Activities** — anchor coord at first waypoint, dwell time

### Frontend (Next.js 14 App Router)
- **Google Maps JS API** rendered inline — no iframe, WebGL, dark-styled
- **Animated polylines** — route draws itself segment by segment on load, color-coded by mode
- **Place autocomplete** — restricted to Saudi Arabia + Morocco, debounced 280ms
- **Dynamic stops** — add/remove intermediate stops with dwell time
- **Per-leg comparison** — each leg has its own Compare button; clicking compares transit/driving/walking/bicycling for that leg, updates only that segment on the map
- **Vertical timeline** — horizontal scrollable with mode badges, departure/arrival times, expandable step-by-step directions
- **Integration hooks bar** — eSIM, transport provider, hotel, activities chips per leg
- **Avoid chips** — tolls, highways, ferries toggle
- **CopilotKit AI chat** — Gemini 1.5 Flash-powered assistant; can understand natural language and trigger `planTrip` actions

---

## Prerequisites

- **Python 3.11+** (for FastAPI backend)
- **Node.js 18+** (for Next.js frontend)
- **Google Maps API Key** with the following APIs enabled:
  - Directions API
  - Distance Matrix API
  - Geocoding API
  - Places API (for Autocomplete + Nearby Search)
- **Google Generative AI API Key** (for Gemini / CopilotKit AI chat) — get one at [aistudio.google.com](https://aistudio.google.com/app/apikey)

### Enable APIs in Google Cloud Console
1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Select your project
3. Navigate to **APIs & Services → Library**
4. Search and enable each of the 4 APIs listed above

---

## Project Structure

```
map_box/
├── google_routing_optimizer/          # FastAPI backend package
│   ├── .env                           # API key (GOOGLE_MAPS_API_KEY)
│   ├── config.py                      # Loads env vars, sets DEFAULT_REGION
│   ├── router.py                      # Core routing logic (all Google API calls)
│   ├── map_renderer.py                # Folium map rendering (server-side standalone)
│   ├── test_routing.py                # Standalone test script
│   ├── requirements.txt               # Python dependencies
│   └── api/
│       ├── main.py                    # FastAPI app init + lifespan
│       ├── routes/
│       │   └── routing.py             # All 9 endpoint handlers
│       ├── schemas/
│       │   ├── request.py             # Pydantic input models
│       │   └── response.py            # Pydantic output models
│       └── services/
│           ├── scorer.py              # Route scoring + ranking
│           └── hook_builder.py        # Integration hook builder
├── zoop-next/                         # Next.js 14 frontend (PRIMARY)
│   ├── .env.local                     # API keys for frontend
│   ├── app/
│   │   ├── layout.tsx                 # Root layout — loads Google Maps JS, CopilotKit
│   │   ├── page.tsx                   # Main page — state management, plan/compare flows
│   │   ├── providers.tsx              # CopilotKit provider (Gemini runtime)
│   │   └── api/
│   │       ├── plan/route.ts          # Proxies POST /plan → FastAPI
│   │       ├── compare/route.ts       # Proxies POST /compare-modes → FastAPI
│   │       ├── autocomplete/route.ts  # Proxies GET /autocomplete → FastAPI
│   │       └── copilotkit/route.ts    # CopilotKit AI runtime endpoint
│   └── components/
│       ├── Sidebar.tsx                # Form: origin, stops, destination, mode, avoid
│       ├── MapView.tsx                # Google Maps JS — polylines, markers, bounds
│       ├── Timeline.tsx               # Horizontal scrollable leg timeline
│       ├── ComparePanel.tsx           # Bottom panel for per-leg mode comparison
│       ├── PlaceInput.tsx             # Autocomplete input with dropdown
│       └── HooksBar.tsx               # eSIM, transport, hotel, activities chips
├── routing/                           # Python virtual environment (backend only)
├── frontend/                          # DEPRECATED — Flask proxy (do not use)
├── render_map.py                      # Standalone map render script
├── route_map.html                     # Generated route map output
├── multimodal_map.html                # Generated multimodal map output
├── context.md                         # Full Zoop platform architecture vision
├── FUTURE_ROADMAP.md                  # Upcoming features and roadmap
└── README.md                          # This file
```

---

## Setup & Installation

### Step 1 — Clone / navigate to project
```bash
cd "D:/genie ai/map_box"
```

### Step 2 — Backend: activate virtualenv and install dependencies
```bash
# Git Bash / WSL
source "D:/genie ai/map_box/routing/Scripts/activate"

# Windows PowerShell
& "D:/genie ai/map_box/routing/Scripts/Activate.ps1"
```
```bash
pip install -r google_routing_optimizer/requirements.txt
```

### Step 3 — Backend: set your Google Maps API key
Edit `google_routing_optimizer/.env`:
```
GOOGLE_MAPS_API_KEY=your_key_here
```

### Step 4 — Backend: start FastAPI
```bash
# From D:/genie ai/map_box/
"routing/Scripts/python.exe" -m uvicorn google_routing_optimizer.api.main:app --host 0.0.0.0 --port 8000 --reload
```
Backend live at `http://localhost:8000` — Swagger docs at `http://localhost:8000/docs`

### Step 5 — Frontend: install Node dependencies
```bash
cd "D:/genie ai/map_box/zoop-next"
npm install
```

### Step 6 — Frontend: configure environment variables
Edit `zoop-next/.env.local`:
```
GOOGLE_MAPS_API_KEY=your_google_maps_key_here
GOOGLE_GENERATIVE_AI_API_KEY=your_gemini_key_here
FASTAPI_URL=http://localhost:8000
```

### Step 7 — Frontend: start Next.js
```bash
cd "D:/genie ai/map_box/zoop-next"
npm run dev
```
Frontend live at `http://localhost:3000`

---

## API Reference

### Health Check
```bash
curl http://localhost:8000/api/v1/routes/health
```

### Plan a Trip (place names)
```bash
curl -X POST http://localhost:8000/api/v1/routes/plan \
  -H "Content-Type: application/json" \
  -d '{
    "origin": "Riyadh, Saudi Arabia",
    "destination": "King Khalid International Airport, Riyadh",
    "stops": [
      {"name": "Diriyah, Riyadh", "dwell_seconds": 1800},
      {"name": "King Abdullah Financial District, Riyadh", "dwell_seconds": 3600}
    ],
    "mode": "driving",
    "traffic_model": "best_guess",
    "region": "sa"
  }'
```

### Compare Modes
```bash
curl -X POST http://localhost:8000/api/v1/routes/compare-modes \
  -H "Content-Type: application/json" \
  -d '{
    "origin": {"lat": 24.7136, "lon": 46.6753},
    "destination": {"lat": 24.9564, "lon": 46.6989}
  }'
```

### Autocomplete
```bash
curl "http://localhost:8000/api/v1/routes/autocomplete?q=Riyadh"
```

### Optimize Waypoints
```bash
curl -X POST http://localhost:8000/api/v1/routes/optimize-waypoints \
  -H "Content-Type: application/json" \
  -d '{
    "origin": {"lat": 24.7136, "lon": 46.6753},
    "destination": {"lat": 24.9564, "lon": 46.6989},
    "waypoints": [
      {"lat": 24.8029, "lon": 46.6347},
      {"lat": 24.7554, "lon": 46.6319}
    ],
    "mode": "driving"
  }'
```

### Distance Matrix
```bash
curl -X POST http://localhost:8000/api/v1/routes/distance-matrix \
  -H "Content-Type: application/json" \
  -d '{
    "origins": [
      {"lat": 24.7136, "lon": 46.6753, "label": "Riyadh Center"},
      {"lat": 24.8029, "lon": 46.6347, "label": "Diriyah"}
    ],
    "destinations": [
      {"lat": 24.9564, "lon": 46.6989, "label": "Airport"}
    ],
    "mode": "driving"
  }'
```

### Geocode a Place
```bash
curl -X POST http://localhost:8000/api/v1/routes/geocode \
  -H "Content-Type: application/json" \
  -d '{"query": "Diriyah, Riyadh", "region": "sa"}'
```

### Multi-Modal Journey
```bash
curl -X POST http://localhost:8000/api/v1/routes/multimodal \
  -H "Content-Type: application/json" \
  -d '{
    "legs": [
      {
        "origin": {"lat": 24.7136, "lon": 46.6753, "label": "Riyadh Center"},
        "destination": {"lat": 24.7554, "lon": 46.6319, "label": "Metro Station"},
        "mode": "driving",
        "dwell_seconds": 300
      },
      {
        "origin": {"lat": 24.7554, "lon": 46.6319, "label": "Metro Station"},
        "destination": {"lat": 24.9564, "lon": 46.6989, "label": "Airport"},
        "mode": "transit",
        "dwell_seconds": 0
      }
    ]
  }'
```

---

## Test Example — Saudi Arabia Trip

Enter these in the UI at `http://localhost:3000`:

| Field | Value |
|---|---|
| Origin | `Riyadh, Saudi Arabia` |
| Stop 1 | `Diriyah, Riyadh` (dwell: 1800s) |
| Stop 2 | `King Abdullah Financial District, Riyadh` (dwell: 3600s) |
| Destination | `King Khalid International Airport, Riyadh` |
| Mode | Driving |
| Traffic Model | Best Guess |

**Expected result:**
- 3 legs, ~1h 22m total, ~78km
- Careem as transport provider
- STC as eSIM carrier
- Each leg has a Compare button to switch modes

---

## Environment Variables

### Backend (`google_routing_optimizer/.env`)
| Variable | Required | Default | Description |
|---|---|---|---|
| `GOOGLE_MAPS_API_KEY` | Yes | — | Google Maps API key |
| `ZOOP_SCORE_DURATION_WEIGHT` | No | `0.6` | Weight for duration in route scoring |
| `ZOOP_SCORE_DISTANCE_WEIGHT` | No | `0.4` | Weight for distance in route scoring |

### Frontend (`zoop-next/.env.local`)
| Variable | Required | Description |
|---|---|---|
| `GOOGLE_MAPS_API_KEY` | Yes | Same Google Maps key (loads JS API in layout) |
| `GOOGLE_GENERATIVE_AI_API_KEY` | Yes | Gemini key for CopilotKit AI chat |
| `FASTAPI_URL` | Yes | FastAPI backend URL (default: `http://localhost:8000`) |

---

## Supported Countries (MVP)

| Country | ISO | eSIM Carrier | Transport Provider |
|---|---|---|---|
| Morocco | MA | Maroc Telecom | Heetch |
| Saudi Arabia | SA | STC | Careem |
| UAE | AE | Etisalat | Mozio |
| Egypt | EG | Vodafone EG | Mozio |
