"use client";

import type { CompareModeResponse, LegDescription } from "@/types";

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

interface ComparePanelProps {
  compareData: CompareModeResponse | null;
  activeLegIndex: number;
  currentLeg?: LegDescription;
  isLoading: boolean;
  selectedMode: string | null;
  onSelectMode: (mode: string) => void;
  onClose: () => void;
}

export default function ComparePanel({
  compareData,
  activeLegIndex,
  currentLeg,
  isLoading,
  selectedMode,
  onSelectMode,
  onClose,
}: ComparePanelProps) {
  return (
    <div className="bg-[#12121f] border-t border-[#1e1e38] px-5 py-3.5 flex-shrink-0">
      {/* Header */}
      <div className="flex justify-between items-start mb-3">
        <div>
          <h3 className="text-[13px] font-bold text-[#00ADB5]">
            Leg {activeLegIndex + 1}
            {currentLeg ? `: ${currentLeg.from_name} → ${currentLeg.to_name}` : ""}
          </h3>
          {currentLeg && (
            <div className="text-[11px] text-[#666] mt-0.5">
              Current: {currentLeg.mode} · {currentLeg.duration_label} · {currentLeg.distance_label}
            </div>
          )}
        </div>
        <button
          onClick={onClose}
          className="text-[#666] text-lg leading-none hover:text-[#e0e0e0] transition-colors ml-4"
        >
          ×
        </button>
      </div>

      {/* Loading spinner */}
      {isLoading ? (
        <div className="flex justify-center py-5">
          <div className="w-6 h-6 border-[3px] border-[#1e1e38] border-t-[#00ADB5] rounded-full animate-spin" />
        </div>
      ) : compareData ? (
        <div className="flex gap-2.5">
          {compareData.modes_compared.map(mode => {
            const result = compareData.results[mode];
            if (!result) return null;
            const route   = result.best_route;
            const isRec   = mode === compareData.recommended_mode;
            const isSel   = mode === selectedMode;
            const color   = MODE_COLOR[mode.toUpperCase()] ?? "#00ADB5";

            return (
              <button
                key={mode}
                onClick={() => onSelectMode(mode)}
                className={`
                  flex-1 relative bg-[#0d0d1e] border rounded-lg p-3 text-left
                  transition-all duration-200 cursor-pointer
                  ${isSel
                    ? "border-[#00ADB5] shadow-[0_0_0_1px_#00ADB5]"
                    : isRec
                    ? "border-[#00ADB5]"
                    : "border-[#1e1e38] hover:border-[#3a3a6a]"}
                `}
              >
                {isRec && (
                  <div className="absolute -top-2.5 left-1/2 -translate-x-1/2 bg-[#00ADB5] text-[#0b0b18] text-[10px] font-bold px-2.5 py-px rounded-full whitespace-nowrap">
                    ✓ Recommended
                  </div>
                )}
                <div
                  className="text-[12px] font-bold uppercase tracking-[0.5px] mb-1.5"
                  style={{ color }}
                >
                  {mode.toUpperCase()}
                </div>
                <div className="text-[20px] font-bold text-[#e0e0e0]">
                  {fmtSeconds(route.total_duration_seconds)}
                </div>
                <div className="text-[12px] text-[#666] mt-0.5">
                  {fmtMeters(route.total_distance_meters)}
                </div>
                <div className="text-[11px] text-[#444] mt-1">
                  Score: {route.score.toFixed(2)}
                </div>
                <div className="text-[10px] text-[#333] mt-1.5">Click to view on map</div>
              </button>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}
