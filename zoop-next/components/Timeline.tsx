"use client";

import { useState, useRef } from "react";
import type { TripPlanResponse, LegDescription, LegOverride, StepResult } from "@/types";
import HooksBar from "./HooksBar";

const MODE_COLOR: Record<string, string> = {
  DRIVING:   "#F4A261",
  TRANSIT:   "#00ADB5",
  WALKING:   "#A8DADC",
  BICYCLING: "#E9C46A",
};

function fmtSeconds(s: number): string {
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)} min`;
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return m ? `${h}h ${m}m` : `${h}h`;
}

function fmtMeters(m: number): string {
  return m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${m} m`;
}

function stripHtml(s: string): string {
  return s.replace(/<[^>]*>/g, "");
}

// ── Expandable steps drawer ────────────────────────────────────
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

// ── Leg connector ──────────────────────────────────────────────
interface ConnectorProps {
  leg: LegDescription;
  legIndex: number;
  override?: LegOverride;
  isActive: boolean;
  onCompare: (idx: number) => void;
}

function LegConnector({ leg, legIndex, override, isActive, onCompare }: ConnectorProps) {
  const mode         = (override ? override.mode : leg.mode).toUpperCase();
  const color        = MODE_COLOR[mode] ?? "#00ADB5";
  const durationLabel = override ? fmtSeconds(override.total_duration_seconds) : leg.duration_label;
  const distLabel    = override ? fmtMeters(override.total_distance_meters) : leg.distance_label;

  return (
    <div
      id={`tl-conn-${legIndex}`}
      className="flex flex-col items-center flex-shrink-0 min-w-[140px] max-w-[200px]"
    >
      {/* Horizontal line with arrow */}
      <div className="flex items-center w-full mt-[5px]">
        <div className="flex-1 h-[3px] rounded-sm" style={{ background: color }} />
        <span className="text-[#333] text-xs mx-1">▶</span>
        <div className="flex-1 h-[3px] rounded-sm" style={{ background: color }} />
      </div>

      {/* Leg info */}
      <div className="text-center mt-1.5">
        {/* Mode badge */}
        <span
          className="inline-block px-[9px] py-px rounded-xl text-[10px] font-bold uppercase tracking-[0.4px] mb-1"
          style={{ background: `${color}26`, color }}
        >
          {mode}
        </span>
        <br />
        <span className="text-[11px] font-semibold text-[#e0e0e0]">{durationLabel}</span>
        <span className="text-[10px] text-[#666]"> · {distLabel}</span>

        {/* Transit lines */}
        {leg.transit_lines?.length > 0 && (
          <div className="text-[10px] text-[#00ADB5] mt-0.5">
            🚌 {leg.transit_lines.join(", ")}
          </div>
        )}

        {/* Steps drawer */}
        {leg.steps?.length > 0 && <StepsToggle steps={leg.steps} />}

        {/* Per-leg compare button */}
        <button
          onClick={() => onCompare(legIndex)}
          className={`
            inline-flex items-center gap-1 mt-1.5 px-2 py-px rounded-xl text-[10px] border transition-all
            ${isActive
              ? "border-[#00ADB5] text-[#00ADB5] bg-[rgba(0,173,181,0.08)]"
              : "border-[#2a2a45] text-[#555] hover:border-[#00ADB5] hover:text-[#00ADB5]"}
          `}
        >
          ⇄ {isActive ? "Comparing…" : "Compare"}
        </button>

        {leg.integration_hooks && (
          <div className="mt-1">
            <HooksBar hooks={leg.integration_hooks} />
          </div>
        )}
      </div>
    </div>
  );
}

// ── Main Timeline ──────────────────────────────────────────────
interface TimelineProps {
  planData: TripPlanResponse;
  legOverrides: Record<number, LegOverride>;
  activeLegIndex: number | null;
  onCompareLeg: (idx: number) => void;
}

export default function Timeline({ planData, legOverrides, activeLegIndex, onCompareLeg }: TimelineProps) {
  const allNodes = [
    { name: planData.origin.name,      time: planData.departure_time, type: "start" as const },
    ...planData.stops.map((s, i) => ({
      name: s.name,
      time: planData.legs[i]?.arrival_time ?? "",
      type: "stop" as const,
    })),
    { name: planData.destination.name, time: planData.arrival_time,  type: "end"   as const },
  ];

  return (
    <div className="bg-[#12121f] border-t border-[#1e1e38] flex-shrink-0">
      {/* Header */}
      <div className="px-5 py-2.5 border-b border-[#1e1e38] flex justify-between items-center flex-shrink-0">
        <h3 className="text-[13px] font-bold text-[#00ADB5]">
          {planData.origin.name} → {planData.destination.name}
        </h3>
        <span className="text-[11px] text-[#666]">
          Depart {planData.departure_time} · Arrive {planData.arrival_time} · {planData.total_duration_label} · {planData.total_distance_label}
        </span>
      </div>

      {/* Horizontal scroll */}
      <div className="overflow-x-auto overflow-y-hidden px-5 py-3.5 flex gap-0">
        {allNodes.map((node, i) => (
          <div key={i} className="contents">
            {/* Stop node */}
            <div className="flex flex-col items-center flex-shrink-0">
              <div
                className={`w-[13px] h-[13px] rounded-full border-2 ${
                  node.type === "start"
                    ? "border-[#51cf66] bg-[#51cf66]"
                    : node.type === "end"
                    ? "border-[#ff6b6b] bg-[#ff6b6b]"
                    : "border-[#F4A261] bg-[#0b0b18]"
                }`}
              />
              <div className="text-[11px] text-[#e0e0e0] text-center max-w-[110px] break-words mt-[5px]">
                {node.name}
              </div>
              <div className="text-[10px] text-[#666] mt-0.5 text-center">{node.time}</div>
            </div>

            {/* Leg connector between this node and the next */}
            {i < planData.legs.length && (
              <LegConnector
                leg={planData.legs[i]}
                legIndex={i}
                override={legOverrides[i]}
                isActive={activeLegIndex === i}
                onCompare={onCompareLeg}
              />
            )}
          </div>
        ))}
      </div>

    </div>
  );
}
