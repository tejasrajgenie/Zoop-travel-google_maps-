import folium

# Color palette per travel mode
MODE_COLORS = {
    "DRIVING":   "#F4A261",  # orange
    "TRANSIT":   "#00ADB5",  # teal
    "WALKING":   "#A8DADC",  # light blue
    "BICYCLING": "#E9C46A",  # yellow
}

# Color palette for alternative routes (dimmer)
ALT_COLORS = ["#6C757D", "#ADB5BD", "#868E96"]

MODE_ICONS = {
    "DRIVING":   "car",
    "TRANSIT":   "subway",
    "WALKING":   "walking",
    "BICYCLING": "bicycle",
}


def _mode_color(mode: str) -> str:
    return MODE_COLORS.get(mode.upper(), "#00ADB5")


def _seconds_to_label(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    h = seconds // 3600
    m = (seconds % 3600) // 60
    return f"{h}h {m}m" if m else f"{h}h"


def _meters_to_label(meters: int) -> str:
    if meters < 1000:
        return f"{meters}m"
    return f"{meters / 1000:.1f}km"


def draw_route_on_map(geometry, steps, waypoints, output_filename="output_map.html"):
    """
    Renders the best route on a dark Folium map.
    Color-coded by travel mode. Waypoints have popup info.
    """
    if not geometry:
        print("No geometry provided to map_renderer.")
        return

    start_lat, start_lon = geometry[0]
    m = folium.Map(location=[start_lat, start_lon], zoom_start=13, tiles="CartoDB dark_matter")

    # Determine dominant mode from steps
    mode = "TRANSIT"
    if steps:
        mode = steps[0].get("travel_mode", "TRANSIT")

    color = _mode_color(mode)

    folium.PolyLine(
        geometry,
        color=color,
        weight=5,
        opacity=0.85,
        tooltip=f"Route ({mode.capitalize()})"
    ).add_to(m)

    # Start marker
    folium.Marker(
        location=waypoints[0],
        popup=folium.Popup("Start", max_width=150),
        icon=folium.Icon(color="green", icon="play", prefix="fa")
    ).add_to(m)

    # Middle waypoints
    for i, wp in enumerate(waypoints[1:-1]):
        folium.Marker(
            location=wp,
            popup=folium.Popup(f"Stop {i + 1}", max_width=150),
            icon=folium.Icon(color="orange", icon="pause", prefix="fa")
        ).add_to(m)

    # End marker
    folium.Marker(
        location=waypoints[-1],
        popup=folium.Popup("Destination", max_width=150),
        icon=folium.Icon(color="red", icon="stop", prefix="fa")
    ).add_to(m)

    # Transit stop markers from steps
    for step in steps:
        if step.get("travel_mode") == "TRANSIT" and step.get("departure_stop"):
            pass  # would need exact stop coords from API — skipped without them

    m.save(output_filename)
    print(f"Map saved to: {output_filename}")


def draw_advanced_route_on_map(route_response: dict, output_filename="advanced_map.html"):
    """
    Full advanced renderer using the /query API response dict.
    - Best route drawn in mode color with travel time labels per segment
    - Alternative routes drawn in grey
    - Each segment popup shows: mode, distance, duration, departure time
    - Transit steps show line name
    """
    best = route_response.get("best_route", {})
    alternatives = route_response.get("alternatives", [])
    segments = best.get("segments", [])

    if not segments:
        print("No segments in route response.")
        return

    # Center on start
    first_geom = segments[0].get("geometry", [])
    if not first_geom:
        print("No geometry in first segment.")
        return

    start_lat, start_lon = first_geom[0]
    m = folium.Map(location=[start_lat, start_lon], zoom_start=12, tiles="CartoDB dark_matter")

    # --- Draw alternative routes first (behind) ---
    for alt_idx, alt in enumerate(alternatives):
        alt_color = ALT_COLORS[alt_idx % len(ALT_COLORS)]
        alt_geom = alt.get("geometry", [])
        if alt_geom:
            total_dur = _seconds_to_label(alt.get("total_duration_seconds", 0))
            total_dist = _meters_to_label(alt.get("total_distance_meters", 0))
            folium.PolyLine(
                alt_geom,
                color=alt_color,
                weight=3,
                opacity=0.5,
                tooltip=f"Alternative {alt_idx + 1} — {total_dur} / {total_dist}"
            ).add_to(m)

    # --- Draw best route segments, color-coded by mode ---
    for seg in segments:
        seg_geom = seg.get("geometry", [])
        if not seg_geom:
            continue

        mode = seg.get("travel_mode", "TRANSIT").upper()
        color = _mode_color(mode)
        dur_label = _seconds_to_label(seg.get("duration_seconds", 0))
        dist_label = _meters_to_label(seg.get("distance_meters", 0))
        dep_time = seg.get("departure_time", "")[:19].replace("T", " ") if seg.get("departure_time") else ""
        arr_time = seg.get("arrival_time", "")[:19].replace("T", " ") if seg.get("arrival_time") else ""

        popup_html = f"""
        <div style='font-family:monospace;font-size:12px;'>
            <b>Segment {seg['segment_index'] + 1}</b><br>
            Mode: <b>{mode}</b><br>
            Distance: {dist_label}<br>
            Duration: {dur_label}<br>
            Depart: {dep_time}<br>
            Arrive: {arr_time}
        </div>
        """

        folium.PolyLine(
            seg_geom,
            color=color,
            weight=6,
            opacity=0.9,
            tooltip=f"{mode} — {dur_label} / {dist_label}",
            popup=folium.Popup(popup_html, max_width=220),
        ).add_to(m)

        # Midpoint label marker (DivIcon)
        if len(seg_geom) > 1:
            mid = seg_geom[len(seg_geom) // 2]
            folium.Marker(
                location=mid,
                icon=folium.DivIcon(
                    html=f'<div style="font-size:10px;color:{color};font-weight:bold;'
                         f'text-shadow:0 0 3px #000;white-space:nowrap;">{dur_label}</div>',
                    icon_size=(60, 20),
                    icon_anchor=(30, 10),
                )
            ).add_to(m)

    # --- Transit step markers ---
    for seg in segments:
        for step in seg.get("steps", []):
            if step.get("travel_mode") == "TRANSIT" and step.get("transit_line"):
                pass  # exact stop coords not available without Places API

    # --- Waypoint markers ---
    origin = route_response.get("origin", {})
    destination = route_response.get("destination", {})

    folium.Marker(
        location=[origin["lat"], origin["lon"]],
        popup=folium.Popup(f"<b>Start</b><br>{origin.get('label', '')}", max_width=150),
        icon=folium.Icon(color="green", icon="play", prefix="fa")
    ).add_to(m)

    folium.Marker(
        location=[destination["lat"], destination["lon"]],
        popup=folium.Popup(f"<b>Destination</b><br>{destination.get('label', '')}", max_width=150),
        icon=folium.Icon(color="red", icon="flag-checkered", prefix="fa")
    ).add_to(m)

    # Summary box (top-right)
    total_dur = _seconds_to_label(best.get("total_duration_seconds", 0))
    total_dist = _meters_to_label(best.get("total_distance_meters", 0))
    mode_label = route_response.get("mode", "transit").upper()
    score = best.get("score", 1.0)

    summary_html = f"""
    <div style='position:fixed;top:10px;right:10px;z-index:9999;background:#1a1a2e;
                color:#eee;padding:12px 16px;border-radius:8px;font-family:monospace;
                font-size:13px;border:1px solid #444;min-width:180px;'>
        <b style='color:#00ADB5'>Zoop Route</b><br>
        Mode: {mode_label}<br>
        Distance: <b>{total_dist}</b><br>
        Duration: <b>{total_dur}</b><br>
        Score: <b>{score:.2f}</b><br>
        Alternatives: {len(alternatives)}
    </div>
    """
    m.get_root().html.add_child(folium.Element(summary_html))

    m.save(output_filename)
    print(f"Advanced map saved to: {output_filename}")


def draw_multimodal_map(multimodal_response: dict, output_filename="multimodal_map.html"):
    """
    Renders a multi-modal journey where each leg has its own mode and color.
    """
    legs = multimodal_response.get("legs", [])
    if not legs:
        print("No legs in multimodal response.")
        return

    first_geom = legs[0].get("geometry", [])
    if not first_geom:
        print("No geometry in first leg.")
        return

    start_lat, start_lon = first_geom[0]
    m = folium.Map(location=[start_lat, start_lon], zoom_start=12, tiles="CartoDB dark_matter")

    for leg in legs:
        geom = leg.get("geometry", [])
        if not geom:
            continue

        mode = leg.get("mode", "transit").upper()
        color = _mode_color(mode)
        dur_label = _seconds_to_label(leg.get("duration_seconds", 0))
        dist_label = _meters_to_label(leg.get("distance_meters", 0))
        dep = leg.get("departure_time", "")[:19].replace("T", " ")
        arr = leg.get("arrival_time", "")[:19].replace("T", " ")

        popup_html = f"""
        <div style='font-family:monospace;font-size:12px;'>
            <b>Leg {leg['leg_index'] + 1}: {mode}</b><br>
            From: {leg.get('origin_label') or 'unknown'}<br>
            To: {leg.get('destination_label') or 'unknown'}<br>
            Distance: {dist_label}<br>
            Duration: {dur_label}<br>
            Depart: {dep}<br>
            Arrive: {arr}
        </div>
        """

        folium.PolyLine(
            geom,
            color=color,
            weight=6,
            opacity=0.9,
            tooltip=f"Leg {leg['leg_index'] + 1}: {mode} — {dur_label}",
            popup=folium.Popup(popup_html, max_width=230),
        ).add_to(m)

        # Mode label at midpoint
        if len(geom) > 1:
            mid = geom[len(geom) // 2]
            folium.Marker(
                location=mid,
                icon=folium.DivIcon(
                    html=f'<div style="font-size:10px;color:{color};font-weight:bold;'
                         f'text-shadow:0 0 3px #000;">{mode[:3]} {dur_label}</div>',
                    icon_size=(80, 20),
                    icon_anchor=(40, 10),
                )
            ).add_to(m)

    # Place start/end markers
    first_leg = legs[0]
    last_leg = legs[-1]

    folium.Marker(
        location=first_leg["start_coord"],
        popup=folium.Popup(f"<b>Start</b><br>{first_leg.get('origin_label', '')}", max_width=150),
        icon=folium.Icon(color="green", icon="play", prefix="fa")
    ).add_to(m)

    folium.Marker(
        location=last_leg["end_coord"],
        popup=folium.Popup(f"<b>End</b><br>{last_leg.get('destination_label', '')}", max_width=150),
        icon=folium.Icon(color="red", icon="flag-checkered", prefix="fa")
    ).add_to(m)

    # Intermediate leg connection markers
    for leg in legs[:-1]:
        folium.CircleMarker(
            location=leg["end_coord"],
            radius=6,
            color="#FFD700",
            fill=True,
            fill_color="#FFD700",
            fill_opacity=0.9,
            popup=folium.Popup(f"Transfer point<br>{leg.get('destination_label', '')}", max_width=150),
        ).add_to(m)

    # Summary
    total_dur = _seconds_to_label(multimodal_response.get("total_duration_seconds", 0))
    total_dist = _meters_to_label(multimodal_response.get("total_distance_meters", 0))
    modes = ", ".join(multimodal_response.get("modes_used", []))

    summary_html = f"""
    <div style='position:fixed;top:10px;right:10px;z-index:9999;background:#1a1a2e;
                color:#eee;padding:12px 16px;border-radius:8px;font-family:monospace;
                font-size:13px;border:1px solid #444;min-width:200px;'>
        <b style='color:#00ADB5'>Multi-Modal Journey</b><br>
        Modes: {modes}<br>
        Total Distance: <b>{total_dist}</b><br>
        Total Duration: <b>{total_dur}</b><br>
        Legs: {len(legs)}
    </div>
    """
    m.get_root().html.add_child(folium.Element(summary_html))

    m.save(output_filename)
    print(f"Multi-modal map saved to: {output_filename}")
