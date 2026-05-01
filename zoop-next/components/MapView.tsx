"use client";

import { useEffect, useRef, useState } from "react";
import type { TripPlanResponse, LegOverride } from "@/types";

const MODE_COLOR: Record<string, string> = {
  DRIVING:   "#F4A261",
  TRANSIT:   "#00ADB5",
  WALKING:   "#A8DADC",
  BICYCLING: "#E9C46A",
};

// Exact dark style from the original Flask UI
const DARK_MAP_STYLE: google.maps.MapTypeStyle[] = [
  { elementType: "geometry",              stylers: [{ color: "#0b0b18" }] },
  { elementType: "labels.text.stroke",    stylers: [{ color: "#0b0b18" }] },
  { elementType: "labels.text.fill",      stylers: [{ color: "#555577" }] },
  { featureType: "road",         elementType: "geometry",            stylers: [{ color: "#1a1a2e" }] },
  { featureType: "road",         elementType: "geometry.stroke",     stylers: [{ color: "#212130" }] },
  { featureType: "road",         elementType: "labels.text.fill",    stylers: [{ color: "#4a4a6a" }] },
  { featureType: "road.highway", elementType: "geometry",            stylers: [{ color: "#1e1e38" }] },
  { featureType: "road.highway", elementType: "geometry.stroke",     stylers: [{ color: "#2a2a48" }] },
  { featureType: "road.highway", elementType: "labels.text.fill",    stylers: [{ color: "#6060a0" }] },
  { featureType: "water",        elementType: "geometry",            stylers: [{ color: "#080818" }] },
  { featureType: "water",        elementType: "labels.text.fill",    stylers: [{ color: "#1a1a38" }] },
  { featureType: "poi",          elementType: "geometry",            stylers: [{ color: "#0d0d20" }] },
  { featureType: "poi",          elementType: "labels.text.fill",    stylers: [{ color: "#3a3a5a" }] },
  { featureType: "transit",      elementType: "geometry",            stylers: [{ color: "#111128" }] },
  { featureType: "transit.station", elementType: "labels.text.fill", stylers: [{ color: "#4a4a6a" }] },
  { featureType: "administrative",  elementType: "geometry.stroke",  stylers: [{ color: "#1a1a38" }] },
  { featureType: "administrative.country", elementType: "labels.text.fill", stylers: [{ color: "#444464" }] },
  { featureType: "landscape",    elementType: "geometry",            stylers: [{ color: "#0d0d1e" }] },
];

interface MapViewProps {
  planData: TripPlanResponse | null;
  legOverrides: Record<number, LegOverride>;
  activeLegIndex: number | null;
  onLegClick: (idx: number) => void;
}

export default function MapView({ planData, legOverrides, activeLegIndex, onLegClick }: MapViewProps) {
  const containerRef  = useRef<HTMLDivElement>(null);
  const mapRef        = useRef<google.maps.Map | null>(null);
  const markersRef      = useRef<google.maps.Marker[]>([]);
  const polylinesRef    = useRef<(google.maps.Polyline | null)[]>([]);
  const cancelAnimsRef    = useRef<(() => void)[]>([]);
  const pulseIntervalRef    = useRef<ReturnType<typeof setInterval> | null>(null);
  const vehicleMarkersRef   = useRef<google.maps.Marker[]>([]);
  const [isMapReady,  setIsMapReady]  = useState(false);
  const [mapError,    setMapError]    = useState<string | null>(null);
  const onLegClickRef = useRef(onLegClick);
  onLegClickRef.current = onLegClick; // always current without re-subscribing listeners

  // ── Init map — poll until window.google is available ──────────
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
      mapRef.current = new google.maps.Map(containerRef.current, {
        center:            { lat: 24.7136, lng: 46.6753 }, // Riyadh default
        zoom:              6,
        mapTypeId:         "roadmap",
        styles:            DARK_MAP_STYLE,
        zoomControl:       true,
        streetViewControl: false,
        mapTypeControl:    false,
        fullscreenControl: true,
      });
      setIsMapReady(true);
    }, 100);
    return () => clearInterval(interval);
  }, []);

  // ── Re-draw all legs when plan changes ───────────────────────
  useEffect(() => {
    if (!isMapReady || !mapRef.current || !planData) return;
    clearMapObjects();
    const map    = mapRef.current;
    const bounds = new google.maps.LatLngBounds();

    // Draw each leg's polyline
    polylinesRef.current = planData.legs.map((leg, i) => {
      const override = legOverrides[i];
      const geometry = override ? override.geometry : leg.geometry;
      const mode     = (override ? override.mode : leg.mode).toUpperCase();
      const color    = MODE_COLOR[mode] ?? "#00ADB5";
      const path     = geometry.map(c => ({ lat: c[0], lng: c[1] }));
      path.forEach(p => bounds.extend(p));

      const poly = new google.maps.Polyline({
        path:          [],
        map,
        strokeColor:   color,
        strokeOpacity: 0.9,
        strokeWeight:  5,
        zIndex:        10,
      });
      const cancel = animatePolyline(poly, path, () => attachFlowingArrows(poly, color, mode));
      cancelAnimsRef.current.push(cancel);
      poly.addListener("click", () => onLegClickRef.current(i));
      return poly;
    });

    // Draw markers for origin, stops, destination
    const allPoints = [
      { ...planData.origin,      type: "start" as const },
      ...planData.stops.map(s => ({ ...s, type: "stop"  as const })),
      { ...planData.destination, type: "end"   as const },
    ];
    markersRef.current = allPoints.map(pt => {
      const pos = { lat: pt.lat, lng: pt.lon };
      bounds.extend(pos);
      const marker = new google.maps.Marker({
        position: pos,
        map,
        title: pt.name,
        icon: {
          path:         google.maps.SymbolPath.CIRCLE,
          scale:        pt.type === "stop" ? 7 : 9,
          fillColor:    pt.type === "start" ? "#51cf66" : pt.type === "end" ? "#ff6b6b" : "#F4A261",
          fillOpacity:  1,
          strokeColor:  "#0b0b18",
          strokeWeight: 2,
        },
      });
      const info = new google.maps.InfoWindow({
        content: `<div style="color:#111;font-size:13px;padding:4px 6px;"><b>${pt.name}</b></div>`,
      });
      marker.addListener("click", () => info.open(map, marker));
      return marker;
    });

    // Defer fitBounds until the browser has reflowed the flex layout
    // (Timeline appears at the same time planData arrives, shrinking the map).
    // setTimeout gives the browser a full layout cycle to settle.
    setTimeout(() => {
      if (!mapRef.current) return;
      google.maps.event.trigger(mapRef.current, "resize");
      mapRef.current.fitBounds(bounds, { top: 40, right: 40, bottom: 40, left: 40 });
    }, 150);

  }, [planData, isMapReady]); // eslint-disable-line react-hooks/exhaustive-deps

  // ── Replace individual leg polylines when overrides change ───
  useEffect(() => {
    if (!isMapReady || !mapRef.current || !planData) return;
    const map = mapRef.current;

    Object.entries(legOverrides).forEach(([idxStr, override]) => {
      const idx     = parseInt(idxStr);
      const oldPoly = polylinesRef.current[idx];

      const mode  = override.mode.toUpperCase();
      const color = MODE_COLOR[mode] ?? "#00ADB5";
      const path  = override.geometry.map(c => ({ lat: c[0], lng: c[1] }));

      const newPoly = new google.maps.Polyline({
        path:          [],
        map,
        strokeColor:   color,
        strokeOpacity: 0.95,
        strokeWeight:  6,
        zIndex:        20,
      });
      newPoly.addListener("click", () => onLegClickRef.current(idx));

      const cancel = animatePolyline(newPoly, path, () => {
        if (oldPoly) oldPoly.setMap(null);
        attachFlowingArrows(newPoly, color, mode);
      });
      cancelAnimsRef.current.push(cancel);
      polylinesRef.current[idx] = newPoly;
    });
  }, [legOverrides, isMapReady]); // eslint-disable-line react-hooks/exhaustive-deps

  // ── Zoom to the active leg whenever its override changes ─────
  // Separate from the redraw effect so only one fitBounds fires,
  // always for the leg the user is currently comparing.
  useEffect(() => {
    if (activeLegIndex === null || !isMapReady || !mapRef.current) return;
    const override = legOverrides[activeLegIndex];
    if (!override?.geometry?.length) return;

    const legBounds = new google.maps.LatLngBounds();
    override.geometry.forEach(c => legBounds.extend({ lat: c[0], lng: c[1] }));

    // 200ms — enough for the polyline animation to start and the
    // ComparePanel (already in the DOM) to finish its layout pass.
    const t = setTimeout(() => {
      if (!mapRef.current) return;
      google.maps.event.trigger(mapRef.current, "resize");
      mapRef.current.fitBounds(legBounds, { top: 50, right: 50, bottom: 80, left: 50 });
    }, 200);
    return () => clearTimeout(t);
  }, [activeLegIndex, legOverrides, isMapReady]);

  // ── Dim/restore polylines + pulse active leg when selection changes ─
  useEffect(() => {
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

  // ── Helpers ──────────────────────────────────────────────────
  function clearMapObjects() {
    if (pulseIntervalRef.current) {
      clearInterval(pulseIntervalRef.current);
      pulseIntervalRef.current = null;
    }
    cancelAnimsRef.current.forEach(cancel => cancel());
    cancelAnimsRef.current = [];
    vehicleMarkersRef.current.forEach(m => m.setMap(null));
    vehicleMarkersRef.current = [];
    markersRef.current.forEach(m => m.setMap(null));
    markersRef.current = [];
    polylinesRef.current.forEach(p => p?.setMap(null));
    polylinesRef.current = [];
  }

  function segmentLength(a: google.maps.LatLngLiteral, b: google.maps.LatLngLiteral): number {
    const dLat = (b.lat - a.lat) * Math.PI / 180;
    const dLng = (b.lng - a.lng) * Math.PI / 180;
    return Math.sqrt(dLat * dLat + dLng * dLng);
  }

  function animateVehicle(
    map: google.maps.Map,
    path: google.maps.LatLngLiteral[],
    mode: string,
    durationMs: number,
    onDone?: () => void
  ): () => void {
    const EMOJIS: Record<string, string> = {
      DRIVING: "🚗", TRANSIT: "🚆", WALKING: "🚶", BICYCLING: "🚲",
    };
    const emoji = EMOJIS[mode] ?? "🚗";
    const svgUrl = `data:image/svg+xml,${encodeURIComponent(
      `<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36"><text y="28" x="18" font-size="26" text-anchor="middle">${emoji}</text></svg>`
    )}`;

    const lens: number[] = [0];
    for (let i = 1; i < path.length; i++) {
      lens.push(lens[i - 1] + segmentLength(path[i - 1], path[i]));
    }
    const total = lens[lens.length - 1] || 1;

    const marker = new google.maps.Marker({
      map,
      position: path[0],
      icon: { url: svgUrl, anchor: new google.maps.Point(18, 18) },
      zIndex: 100,
    });
    vehicleMarkersRef.current.push(marker);

    let cancelled = false;
    let rafStart: number | null = null;
    let rafId: number;

    function frame(ts: number) {
      if (cancelled) return;
      if (!rafStart) rafStart = ts;
      const t = Math.min((ts - rafStart) / durationMs, 1);
      const target = t * total;

      let lo = 0, hi = lens.length - 2;
      while (lo < hi) {
        const mid = (lo + hi + 1) >> 1;
        if (lens[mid] <= target) lo = mid; else hi = mid - 1;
      }
      const segT = (target - lens[lo]) / ((lens[lo + 1] - lens[lo]) || 1);
      marker.setPosition({
        lat: path[lo].lat + segT * (path[lo + 1].lat - path[lo].lat),
        lng: path[lo].lng + segT * (path[lo + 1].lng - path[lo].lng),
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

  function runVehicleSequence(
    legs: { path: google.maps.LatLngLiteral[]; mode: string }[],
    map: google.maps.Map,
    i = 0
  ) {
    if (i >= legs.length || !mapRef.current) return;
    const { path, mode } = legs[i];
    const durationMs = Math.max(8000, path.length * 50);
    const cancel = animateVehicle(map, path, mode, durationMs, () => {
      runVehicleSequence(legs, map, i + 1);
    });
    cancelAnimsRef.current.push(cancel);
  }

  function attachFlowingArrows(poly: google.maps.Polyline, color: string, mode: string) {
    const icon: google.maps.Symbol = mode === "WALKING"
      ? {
          path: google.maps.SymbolPath.FORWARD_OPEN_ARROW,
          scale: 2.5,
          strokeColor: color,
          strokeWeight: 2,
          strokeOpacity: 0.8,
        }
      : {
          path: google.maps.SymbolPath.FORWARD_CLOSED_ARROW,
          scale: 3,
          strokeColor: color,
          fillColor: color,
          fillOpacity: 0.8,
          strokeWeight: 1,
        };
    poly.setOptions({ icons: [{ icon, offset: "50%", repeat: "100px" }] });
  }

  function animatePolyline(
    poly: google.maps.Polyline,
    fullPath: google.maps.LatLngLiteral[],
    onComplete?: () => void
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
      } else {
        onComplete?.();
      }
    }
    rafId = requestAnimationFrame(frame);
    return () => { cancelled = true; cancelAnimationFrame(rafId); };
  }

  return (
    <div className="relative flex-1 min-h-0">
      {/* Map container — always mounted so Google Maps can attach */}
      <div ref={containerRef} className="absolute inset-0" />

      {/* Error overlay — shown when Google Maps API fails to load */}
      {mapError && (
        <div className="absolute inset-0 flex items-center justify-center bg-[#0b0b18] z-10">
          <div className="text-center px-8">
            <div className="text-[#ff6b6b] text-sm font-semibold mb-1">Map Unavailable</div>
            <div className="text-[#555] text-xs">{mapError}</div>
          </div>
        </div>
      )}

      {/* Placeholder shown until the user plans a trip */}
      {!planData && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 pointer-events-none">
          <svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="#222" strokeWidth="1.2">
            <path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7z" />
            <circle cx="12" cy="9" r="2.5" />
          </svg>
          <span className="text-[13px] text-[#222]">Enter a trip to see the route</span>
        </div>
      )}
    </div>
  );
}
