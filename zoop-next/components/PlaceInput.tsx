"use client";

import { useState, useRef, useCallback } from "react";
import type { AutocompleteItem } from "@/types";

interface PlaceInputProps {
  value: string;
  onChange: (val: string) => void;
  placeholder?: string;
  /** Emoji pin shown on the left (🟢 / 🟠 / 🔴) */
  pin?: string;
  id: string;
}

export default function PlaceInput({ value, onChange, placeholder, pin, id }: PlaceInputProps) {
  const [items, setItems]       = useState<AutocompleteItem[]>([]);
  const [isOpen, setIsOpen]     = useState(false);
  const [activeIdx, setActiveIdx] = useState(-1);
  const timer = useRef<ReturnType<typeof setTimeout>>();
  const sessionToken = useRef<string | null>(null);

  const fetchSuggestions = useCallback(async (q: string) => {
    if (q.length < 2) { setItems([]); setIsOpen(false); return; }
    try {
      const params = new URLSearchParams({ q: encodeURIComponent(q) });
      if (sessionToken.current) params.set("session_token", sessionToken.current);
      const res  = await fetch(`/api/autocomplete?${params}`);
      const data: AutocompleteItem[] = await res.json();
      setItems(data);
      setIsOpen(data.length > 0);
      setActiveIdx(-1);
    } catch {
      setItems([]);
      setIsOpen(false);
    }
  }, []);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const q = e.target.value;
    onChange(q);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => fetchSuggestions(q), 280);
  };

  const pick = (item: AutocompleteItem) => {
    onChange(item.description);
    setIsOpen(false);
    setItems([]);
    sessionToken.current = null;
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (!isOpen || items.length === 0) return;
    if (e.key === "ArrowDown")  { e.preventDefault(); setActiveIdx(i => Math.min(i + 1, items.length - 1)); }
    else if (e.key === "ArrowUp")   { e.preventDefault(); setActiveIdx(i => Math.max(i - 1, 0)); }
    else if (e.key === "Enter" && activeIdx >= 0) { pick(items[activeIdx]); }
    else if (e.key === "Escape") { setIsOpen(false); }
  };

  return (
    <div className="relative">
      {/* Input */}
      <div className="relative">
        {pin && (
          <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-sm pointer-events-none z-10 leading-none">
            {pin}
          </span>
        )}
        <input
          id={id}
          type="text"
          value={value}
          onChange={handleChange}
          onFocus={() => { if (!sessionToken.current) sessionToken.current = crypto.randomUUID(); }}
          onBlur={() => setTimeout(() => setIsOpen(false), 180)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          autoComplete="off"
          className={`
            w-full bg-[#0d0d1e] border border-[#1e1e38] rounded-[7px]
            text-[#e0e0e0] text-[13px] py-[9px] pr-3 outline-none
            focus:border-[#00ADB5] transition-colors duration-[180ms]
            placeholder:text-[#333]
            ${pin ? "pl-8" : "pl-3"}
          `}
        />
      </div>

      {/* Dropdown */}
      {isOpen && items.length > 0 && (
        <div className="absolute top-[calc(100%+4px)] left-0 right-0 z-[9999] bg-[#16162a] border border-[#1e1e38] rounded-[7px] overflow-hidden shadow-[0_8px_24px_rgba(0,0,0,0.5)]">
          {items.map((item, i) => (
            <div
              key={i}
              onMouseDown={() => pick(item)}
              className={`px-[13px] py-[9px] cursor-pointer flex flex-col gap-px transition-colors duration-[120ms] ${
                i === activeIdx
                  ? "bg-[rgba(0,173,181,0.12)]"
                  : "hover:bg-[rgba(0,173,181,0.08)]"
              }`}
            >
              <span className="text-[13px] text-[#e0e0e0]">{item.main_text}</span>
              <span className="text-[11px] text-[#666]">{item.secondary_text}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
