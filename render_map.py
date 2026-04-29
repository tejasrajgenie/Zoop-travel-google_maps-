import requests
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from google_routing_optimizer.map_renderer import draw_advanced_route_on_map, draw_multimodal_map

BASE = "http://localhost:8000/api/v1/routes"

# --- 1. Best route map (Casablanca → Rabat, transit) ---
resp = requests.post(f"{BASE}/query", json={
    "origin": {"lat": 33.5731, "lon": -7.5898, "label": "Casablanca"},
    "destination": {"lat": 34.0209, "lon": -6.8416, "label": "Rabat"},
    "mode": "transit",
    "alternatives": True
})
data = resp.json()
out1 = os.path.join(os.path.dirname(__file__), "route_map.html")
draw_advanced_route_on_map(data, output_filename=out1)

# --- 2. Multi-modal map: drive first leg, transit second leg ---
resp2 = requests.post(f"{BASE}/multimodal", json={
    "legs": [
        {
            "origin": {"lat": 33.5731, "lon": -7.5898, "label": "Casablanca Center"},
            "destination": {"lat": 33.5833, "lon": -7.6167, "label": "Casa Port Station"},
            "mode": "driving",
            "dwell_seconds": 300
        },
        {
            "origin": {"lat": 33.5833, "lon": -7.6167, "label": "Casa Port Station"},
            "destination": {"lat": 34.0209, "lon": -6.8416, "label": "Rabat Agdal"},
            "mode": "transit",
            "dwell_seconds": 0
        }
    ]
})
data2 = resp2.json()
out2 = os.path.join(os.path.dirname(__file__), "multimodal_map.html")
draw_multimodal_map(data2, output_filename=out2)
