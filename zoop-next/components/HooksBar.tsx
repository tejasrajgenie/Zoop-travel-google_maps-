import type { IntegrationHooks } from "@/types";

interface HooksBarProps {
  hooks: IntegrationHooks;
}

export default function HooksBar({ hooks }: HooksBarProps) {
  const chips: { dot: string; label: string }[] = [];

  if (hooks.esim?.activation_required) {
    chips.push({
      dot: "bg-[#F4A261]",
      label: `eSIM: ${hooks.esim.country_iso}${hooks.esim.carrier_hint ? ` · ${hooks.esim.carrier_hint}` : ""}`,
    });
  }
  if (hooks.ground_transport?.provider_hint) {
    chips.push({ dot: "bg-[#00ADB5]", label: hooks.ground_transport.provider_hint });
  }
  if (hooks.accommodation?.anchor_coord) {
    chips.push({ dot: "bg-[#A8DADC]", label: "Hotel search" });
  }
  if (hooks.activities) {
    chips.push({ dot: "bg-[#E9C46A]", label: "Activities" });
  }

  if (chips.length === 0) return null;

  return (
    <div className="px-5 py-2 flex gap-2 flex-wrap border-t border-[#1e1e38]">
      {chips.map((chip, i) => (
        <div
          key={i}
          className="flex items-center gap-[5px] bg-[#0d0d1e] border border-[#1e1e38] rounded-[14px] px-[11px] py-1 text-[11px] text-[#aaa]"
        >
          <span className={`w-[7px] h-[7px] rounded-full flex-shrink-0 ${chip.dot}`} />
          {chip.label}
        </div>
      ))}
    </div>
  );
}
