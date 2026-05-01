"use client";

import { useState, useCallback, useRef } from "react";
import dynamic from "next/dynamic";
import { useCopilotAction, useCopilotReadable } from "@copilotkit/react-core";
import { CopilotPopup } from "@copilotkit/react-ui";

import Sidebar      from "@/components/Sidebar";
import Timeline     from "@/components/Timeline";
import ComparePanel from "@/components/ComparePanel";
import type {
  TripPlanResponse,
  CompareModeResponse,
  PlanFormData,
  LegOverride,
} from "@/types";

// MapView uses Google Maps JS API — must be client-only, no SSR
const MapView = dynamic(() => import("@/components/MapView"), { ssr: false });

export default function Home() {
  const [planData,         setPlanData]         = useState<TripPlanResponse | null>(null);
  const [compareData,      setCompareData]      = useState<CompareModeResponse | null>(null);
  const [activeLegIndex,   setActiveLegIndex]   = useState<number | null>(null);
  const [selectedMode,     setSelectedMode]     = useState<string | null>(null);
  // Per-leg mode overrides: { legIndex → { mode, geometry, duration, distance } }
  const [legOverrides,     setLegOverrides]     = useState<Record<number, LegOverride>>({});
  const [isPlanning,       setIsPlanning]       = useState(false);
  const [isComparing,      setIsComparing]      = useState(false);
  const [error,            setError]            = useState<string | null>(null);
  // Raw form values forwarded to /compare so avoid chips + departure time match the original plan
  const [rawDepartureTime, setRawDepartureTime] = useState<string>("");
  const [planAvoid,        setPlanAvoid]        = useState<string[]>([]);
  // Ref always holds latest compareData — lets handleSelectMode avoid stale closures
  const compareDataRef = useRef<CompareModeResponse | null>(null);

  // ── Fetch with AbortController timeout ──────────────────────
  function fetchWithTimeout(url: string, options: RequestInit, timeoutMs = 20000) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    return fetch(url, { ...options, signal: controller.signal }).finally(() =>
      clearTimeout(timer)
    );
  }

  // ── Plan a trip ──────────────────────────────────────────────
  const handlePlan = useCallback(async (formData: PlanFormData) => {
    setError(null);
    setIsPlanning(true);
    setLegOverrides({});
    setCompareData(null);
    setActiveLegIndex(null);
    setSelectedMode(null);
    setRawDepartureTime(formData.departure_time ?? "");
    setPlanAvoid(formData.avoid ?? []);
    try {
      const res  = await fetchWithTimeout("/api/plan", {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify(formData),
      }, 20000);
      const data = await res.json();
      if (!res.ok || data.error) throw new Error(data.error ?? data.detail ?? "Routing failed.");
      setPlanData(data);
    } catch (e) {
      if ((e as Error).name === "AbortError") {
        setError("Request timed out. The server took too long to respond.");
      } else {
        setError((e as Error).message);
      }
    } finally {
      setIsPlanning(false);
    }
  }, []);

  // ── Compare modes for a specific leg ────────────────────────
  const handleCompareLeg = useCallback(async (legIndex: number) => {
    if (!planData) return;
    setError(null);

    // Toggle: clicking the same leg again closes the panel
    if (activeLegIndex === legIndex && compareData) {
      setActiveLegIndex(null);
      setCompareData(null);
      setSelectedMode(null);
      return;
    }

    setActiveLegIndex(legIndex);
    setCompareData(null);
    setSelectedMode(null);
    setIsComparing(true);

    // Build ordered point list: origin → stops → destination
    const allPoints = [planData.origin, ...planData.stops, planData.destination];
    const start     = allPoints[legIndex];
    const end       = allPoints[legIndex + 1];

    try {
      const comparePayload: Record<string, unknown> = {
        origin_lat: start.lat,
        origin_lon: start.lon,
        dest_lat:   end.lat,
        dest_lon:   end.lon,
        avoid:      planAvoid,
      };
      if (rawDepartureTime) comparePayload.departure_time = rawDepartureTime;

      const res  = await fetchWithTimeout("/api/compare", {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify(comparePayload),
      }, 15000);
      const data = await res.json();
      if (!res.ok || data.error) throw new Error(data.error ?? data.detail ?? "Compare failed.");

      // Keep ref in sync so handleSelectMode always reads fresh data
      compareDataRef.current = data;
      setCompareData(data);

      // Auto-select recommended mode directly here — avoids stale closure in useEffect chain
      const recMode   = data.recommended_mode;
      const recResult = data.results[recMode];
      if (recResult) {
        const route = recResult.best_route;
        setSelectedMode(recMode);
        setLegOverrides(prev => ({
          ...prev,
          [legIndex]: {
            mode:                   recMode,
            geometry:               route.geometry,
            total_duration_seconds: route.total_duration_seconds,
            total_distance_meters:  route.total_distance_meters,
          },
        }));
      }
    } catch (e) {
      if ((e as Error).name === "AbortError") {
        setError("Request timed out. The server took too long to respond.");
      } else {
        setError((e as Error).message);
      }
      setActiveLegIndex(null);
    } finally {
      setIsComparing(false);
    }
  }, [planData, activeLegIndex, compareData, rawDepartureTime, planAvoid]);

  // ── Select a mode from the compare panel ────────────────────
  // Uses ref for compareData so it always reads the latest value — no stale closure
  const activeLegIndexRef = useRef<number | null>(null);
  activeLegIndexRef.current = activeLegIndex;

  const handleSelectMode = useCallback((mode: string) => {
    const currentData  = compareDataRef.current;
    const currentLeg   = activeLegIndexRef.current;
    if (currentLeg === null || !currentData) return;
    const result = currentData.results[mode];
    if (!result) return;
    const route = result.best_route;
    setSelectedMode(mode);
    setLegOverrides(prev => ({
      ...prev,
      [currentLeg]: {
        mode,
        geometry:               route.geometry,
        total_duration_seconds: route.total_duration_seconds,
        total_distance_meters:  route.total_distance_meters,
      },
    }));
  }, []); // stable — reads everything through refs

  const handleCloseCompare = useCallback(() => {
    compareDataRef.current = null;
    setActiveLegIndex(null);
    setCompareData(null);
    setSelectedMode(null);
  }, []);

  // ── CopilotKit: expose current plan summary to the AI ───────
  useCopilotReadable({
    description: "Current trip plan",
    value: planData
      ? {
          origin:        planData.origin.name,
          destination:   planData.destination.name,
          legs:          planData.legs.length,
          totalDuration: planData.total_duration_label,
          totalDistance: planData.total_distance_label,
          modes:         planData.modes_used,
        }
      : null,
  });

  // ── CopilotKit: let the AI trigger a trip plan ───────────────
  useCopilotAction({
    name:        "planTrip",
    description: "Plan a multi-stop route between locations. Call this when the user asks to plan, navigate, or get directions.",
    parameters:  [
      { name: "origin",      type: "string", description: "Starting location — city, address, or landmark name" },
      { name: "destination", type: "string", description: "Ending location" },
      { name: "mode",        type: "string", description: "Travel mode: transit | driving | walking | bicycling", required: false },
      { name: "stops",       type: "string", description: "Comma-separated list of intermediate stops to visit", required: false },
    ],
    handler: async ({ origin, destination, mode, stops }) => {
      const stopList = stops
        ? stops.split(",").map(s => ({ name: s.trim(), dwell_seconds: 0 })).filter(s => s.name)
        : [];
      await handlePlan({
        origin,
        destination,
        stops:         stopList,
        mode:          mode ?? "transit",
        traffic_model: "best_guess",
        departure_time: "",
        avoid:         [],
      });
      return `Trip planned from ${origin} to ${destination}!`;
    },
  });

  return (
    <div className="flex h-screen overflow-hidden bg-[#0b0b18]">

      {/* Left: form sidebar */}
      <Sidebar
        onPlan={handlePlan}
        isLoading={isPlanning}
        error={error}
        hasPlan={!!planData}
      />

      {/* Right: map + compare panel + timeline stacked vertically */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">

        {/* Map (fills remaining vertical space) */}
        <MapView
          planData={planData}
          legOverrides={legOverrides}
          activeLegIndex={activeLegIndex}
          onLegClick={handleCompareLeg}
        />

        {/* Compare panel — shown only when a leg is being compared */}
        {activeLegIndex !== null && (
          <ComparePanel
            compareData={compareData}
            activeLegIndex={activeLegIndex}
            currentLeg={planData?.legs[activeLegIndex]}
            isLoading={isComparing}
            selectedMode={selectedMode}
            onSelectMode={handleSelectMode}
            onClose={handleCloseCompare}
          />
        )}

        {/* Timeline — shown once a plan exists */}
        {planData && (
          <Timeline
            planData={planData}
            legOverrides={legOverrides}
            activeLegIndex={activeLegIndex}
            onCompareLeg={handleCompareLeg}
          />
        )}
      </div>

      {/* CopilotKit floating chat button */}
      <CopilotPopup
        instructions={`
          You are Zoop AI, an intelligent travel planning assistant embedded in the Zoop Route Planner app.
          You help users plan routes, suggest destinations, and answer travel questions.
          When a user asks to plan or navigate somewhere, call the planTrip action.
          Keep responses concise and helpful.
        `}
        labels={{
          title:   "Zoop AI Assistant",
          initial: "Hi! I'm Zoop AI 🗺 Tell me where you'd like to go and I'll plan your route!",
        }}
      />
    </div>
  );
}
