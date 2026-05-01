from flask import Flask, render_template, request, jsonify
import requests
import os

app = Flask(__name__)
API_BASE = "http://localhost:8000/api/v1/routes"
GOOGLE_MAPS_API_KEY = "AIzaSyBJlwuSBGOR7o5lU76ka2YKQSE90sEbGZA"


@app.route("/")
def index():
    return render_template("index.html", gmaps_key=GOOGLE_MAPS_API_KEY)


@app.route("/plan", methods=["POST"])
def plan():
    data = request.json
    origin      = data.get("origin", "").strip()
    destination = data.get("destination", "").strip()
    if not origin or not destination:
        return jsonify({"error": "Origin and destination are required."}), 400

    payload = {
        "origin":        origin,
        "destination":   destination,
        "stops":         data.get("stops", []),
        "mode":          data.get("mode", "transit"),
        "avoid":         data.get("avoid", []),
        "traffic_model": data.get("traffic_model", "best_guess"),
    }
    if data.get("departure_time"):
        payload["departure_time"] = data["departure_time"]

    try:
        resp = requests.post(f"{API_BASE}/plan", json=payload, timeout=30)
        resp.raise_for_status()
        return jsonify(resp.json())
    except requests.exceptions.HTTPError as e:
        try:
            detail = e.response.json().get("detail", str(e))
        except Exception:
            detail = str(e)
        return jsonify({"error": detail}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/compare", methods=["POST"])
def compare():
    data = request.json
    payload = {
        "origin":      {"lat": data["origin_lat"],  "lon": data["origin_lon"]},
        "destination": {"lat": data["dest_lat"],    "lon": data["dest_lon"]},
        "avoid":       data.get("avoid", []),
    }
    if data.get("departure_time"):
        payload["departure_time"] = data["departure_time"]
    try:
        resp = requests.post(f"{API_BASE}/compare-modes", json=payload, timeout=60)
        resp.raise_for_status()
        return jsonify(resp.json())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/autocomplete")
def autocomplete():
    q      = request.args.get("q", "")
    region = request.args.get("region", "")
    if len(q) < 2:
        return jsonify([])
    try:
        params = {"q": q}
        if region:
            params["region"] = region
        resp = requests.get(f"{API_BASE}/autocomplete", params=params, timeout=5)
        return jsonify(resp.json())
    except Exception as e:
        return jsonify([])


if __name__ == "__main__":
    app.run(debug=True, port=5000)
