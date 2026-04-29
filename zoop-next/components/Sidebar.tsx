"use client";

import { useState } from "react";
import PlaceInput from "./PlaceInput";
import type { PlanFormData } from "@/types";

interface StopEntry {
  id: number;
  name: string;
  dwell_seconds: number;
}

interface SidebarProps {
  onPlan: (data: PlanFormData) => void;
  isLoading: boolean;
  error: string | null;
  hasPlan: boolean;
}

export default function Sidebar({ onPlan, isLoading, error, hasPlan }: SidebarProps) {
  const [origin,       setOrigin]       = useState("");
  const [destination,  setDestination]  = useState("");
  const [stops,        setStops]        = useState<StopEntry[]>([]);
  const [mode,         setMode]         = useState("transit");
  const [trafficModel, setTrafficModel] = useState("best_guess");
  const [departureTime,setDepartureTime]= useState("");
  const [avoid,        setAvoid]        = useState<string[]>([]);
  const [nextId,       setNextId]       = useState(1);

  const addStop = () => {
    setStops(prev => [...prev, { id: nextId, name: "", dwell_seconds: 0 }]);
    setNextId(n => n + 1);
  };

  const removeStop = (id: number) => setStops(prev => prev.filter(s => s.id !== id));

  const updateStop = (id: number, field: "name" | "dwell_seconds", val: string | number) =>
    setStops(prev => prev.map(s => s.id === id ? { ...s, [field]: val } : s));

  const toggleAvoid = (val: string) =>
    setAvoid(prev => prev.includes(val) ? prev.filter(v => v !== val) : [...prev, val]);

  const handleSubmit = () => {
    if (!origin.trim() || !destination.trim()) return;
    let dep = departureTime;
    if (dep && dep.length === 16) dep = dep + ":00";
    onPlan({
      origin:        origin.trim(),
      destination:   destination.trim(),
      stops:         stops.filter(s => s.name.trim()).map(s => ({ name: s.name.trim(), dwell_seconds: s.dwell_seconds })),
      mode,
      traffic_model: trafficModel,
      departure_time: dep,
      avoid,
    });
  };

  const canSubmit = origin.trim().length > 0 && destination.trim().length > 0 && !isLoading;

  return (
    <div className="w-[400px] min-w-[380px] bg-[#12121f] border-r border-[#1e1e38] flex flex-col overflow-hidden">

      {/* Header */}
      <div className="px-5 py-4 border-b border-[#1e1e38] flex items-center gap-2.5 flex-shrink-0">
        <div className="w-8 h-8 bg-[#00ADB5] rounded-lg flex items-center justify-center text-base flex-shrink-0">
          🗺
        </div>
        <div>
          <h1 className="text-[17px] font-bold text-[#00ADB5]">Zoop Route Planner</h1>
          <p className="text-[11px] text-[#666] mt-px">Powered by Google Maps API</p>
        </div>
      </div>

      {/* Scrollable form */}
      <div className="flex-1 overflow-y-auto px-5 py-4 flex flex-col gap-3">

        {/* Origin */}
        <div>
          <label className="block text-[10px] font-bold text-[#666] uppercase tracking-[0.7px] mb-[5px]">
            Origin
          </label>
          <PlaceInput value={origin} onChange={setOrigin} placeholder="e.g. Riyadh, Saudi Arabia" pin="🟢" id="origin" />
        </div>

        {/* Stops */}
        <div>
          <div className="flex justify-between items-center mb-2">
            <label className="text-[10px] font-bold text-[#666] uppercase tracking-[0.7px]">
              Stops (optional)
            </label>
            <button
              onClick={addStop}
              className="border border-dashed border-[#00ADB5] text-[#00ADB5] rounded-[5px] px-[9px] py-[3px] text-[11px] cursor-pointer hover:bg-[rgba(0,173,181,0.1)] transition-colors"
            >
              + Add Stop
            </button>
          </div>
          <div className="flex flex-col gap-2">
            {stops.map(stop => (
              <div key={stop.id} className="flex gap-[7px] items-start">
                <div className="flex-1">
                  <PlaceInput
                    value={stop.name}
                    onChange={val => updateStop(stop.id, "name", val)}
                    placeholder="Stop name"
                    pin="🟠"
                    id={`stop-${stop.id}`}
                  />
                </div>
                <input
                  type="number"
                  min="0"
                  value={stop.dwell_seconds}
                  onChange={e => updateStop(stop.id, "dwell_seconds", parseInt(e.target.value) || 0)}
                  placeholder="Dwell(s)"
                  title="Seconds to stay here"
                  className="w-[82px] flex-shrink-0 bg-[#0d0d1e] border border-[#1e1e38] rounded-[7px] text-[#e0e0e0] px-2 py-[9px] text-[12px] outline-none focus:border-[#00ADB5] transition-colors"
                />
                <button
                  onClick={() => removeStop(stop.id)}
                  className="text-[#444] text-xl leading-none px-0.5 pt-[6px] hover:text-[#ff6b6b] transition-colors flex-shrink-0"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Destination */}
        <div>
          <label className="block text-[10px] font-bold text-[#666] uppercase tracking-[0.7px] mb-[5px]">
            Destination
          </label>
          <PlaceInput value={destination} onChange={setDestination} placeholder="e.g. King Khalid Airport" pin="🔴" id="destination" />
        </div>

        {/* Mode + Traffic Model */}
        <div className="grid grid-cols-2 gap-2.5">
          <div>
            <label className="block text-[10px] font-bold text-[#666] uppercase tracking-[0.7px] mb-[5px]">
              Mode
            </label>
            <select
              value={mode}
              onChange={e => setMode(e.target.value)}
              className="w-full bg-[#0d0d1e] border border-[#1e1e38] rounded-[7px] text-[#e0e0e0] px-3 py-[9px] text-[13px] outline-none focus:border-[#00ADB5] transition-colors"
            >
              <option value="transit">Transit</option>
              <option value="driving">Driving</option>
              <option value="walking">Walking</option>
              <option value="bicycling">Bicycling</option>
            </select>
          </div>
          <div>
            <label className="block text-[10px] font-bold text-[#666] uppercase tracking-[0.7px] mb-[5px]">
              Traffic Model
            </label>
            <select
              value={trafficModel}
              onChange={e => setTrafficModel(e.target.value)}
              className="w-full bg-[#0d0d1e] border border-[#1e1e38] rounded-[7px] text-[#e0e0e0] px-3 py-[9px] text-[13px] outline-none focus:border-[#00ADB5] transition-colors"
            >
              <option value="best_guess">Best Guess</option>
              <option value="pessimistic">Pessimistic</option>
              <option value="optimistic">Optimistic</option>
            </select>
          </div>
        </div>

        {/* Departure Time */}
        <div>
          <label className="block text-[10px] font-bold text-[#666] uppercase tracking-[0.7px] mb-[5px]">
            Departure Time (optional)
          </label>
          <input
            type="datetime-local"
            value={departureTime}
            onChange={e => setDepartureTime(e.target.value)}
            className="w-full bg-[#0d0d1e] border border-[#1e1e38] rounded-[7px] text-[#e0e0e0] px-3 py-[9px] text-[13px] outline-none focus:border-[#00ADB5] transition-colors"
          />
        </div>

        {/* Avoid chips */}
        <div>
          <label className="block text-[10px] font-bold text-[#666] uppercase tracking-[0.7px] mb-2">
            Avoid
          </label>
          <div className="flex gap-2 flex-wrap">
            {(["tolls", "highways", "ferries"] as const).map(opt => (
              <label
                key={opt}
                className={`flex items-center gap-[5px] text-[12px] border rounded-[20px] px-[11px] py-1 cursor-pointer transition-all select-none ${
                  avoid.includes(opt)
                    ? "border-[#00ADB5] text-[#00ADB5] bg-[rgba(0,173,181,0.08)]"
                    : "border-[#1e1e38] text-[#aaa] bg-[#0d0d1e] hover:border-[#2a2a45]"
                }`}
              >
                <input type="checkbox" className="hidden" checked={avoid.includes(opt)} onChange={() => toggleAvoid(opt)} />
                {opt.charAt(0).toUpperCase() + opt.slice(1)}
              </label>
            ))}
          </div>
        </div>

        {/* Plan button */}
        <button
          onClick={handleSubmit}
          disabled={!canSubmit}
          className="w-full bg-[#00ADB5] text-[#0b0b18] border-none rounded-lg py-[11px] text-[14px] font-bold cursor-pointer flex items-center justify-center gap-2 hover:bg-[#00d4de] disabled:opacity-50 disabled:cursor-not-allowed transition-all"
        >
          {isLoading ? (
            <>
              <div className="w-4 h-4 border-2 border-[rgba(0,0,0,0.3)] border-t-[#0b0b18] rounded-full animate-spin" />
              Planning…
            </>
          ) : (
            "Plan Trip"
          )}
        </button>

        {/* Compare hint — shown once a plan exists */}
        {hasPlan && (
          <div className="text-[11px] text-[#666] text-center py-[6px] px-3 border border-dashed border-[#2a2a45] rounded-lg">
            ⇄ Click <b className="text-[#aaa]">Compare</b> on any leg in the timeline to compare modes for that leg
          </div>
        )}

        {/* Error */}
        {error && (
          <div className="bg-[rgba(255,107,107,0.08)] border border-[#ff6b6b] rounded-lg px-[13px] py-[9px] text-[12px] text-[#ff6b6b]">
            {error}
          </div>
        )}
      </div>
    </div>
  );
}
