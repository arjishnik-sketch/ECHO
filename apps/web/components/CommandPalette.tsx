"use client";

import React, { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import {
  Search,
  LayoutDashboard,
  TrendingUp,
  SlidersHorizontal,
  Microscope,
  ShieldCheck,
  History,
  Briefcase,
  Layers,
  Compass,
  Settings,
  X,
  ArrowRight,
  ExternalLink,
} from "lucide-react";
import { fetchInstruments, Instrument } from "@/lib/api";

interface PaletteItem {
  id: string;
  label: string;
  category: "Navigation" | "Instruments" | "Actions";
  href: string;
  icon: React.ElementType;
  meta?: string;
}

const DEFAULT_NAV_ITEMS: PaletteItem[] = [
  { id: "nav-term", label: "Terminal Workstation", category: "Navigation", href: "/", icon: LayoutDashboard, meta: "Main Terminal" },
  { id: "nav-markets", label: "Markets & Exchanges", category: "Navigation", href: "/markets", icon: TrendingUp, meta: "NSE / BSE / Global" },
  { id: "nav-scanner", label: "Market Scanner", category: "Navigation", href: "/scanner", icon: SlidersHorizontal, meta: "Breakouts & Volume" },
  { id: "nav-inst", label: "Deep Stock Intelligence", category: "Navigation", href: "/instruments/1", icon: Microscope, meta: "Instrument Workstation" },
  { id: "nav-preds", label: "Prediction Lab & Validation", category: "Navigation", href: "/predictions", icon: ShieldCheck, meta: "Model Governance" },
  { id: "nav-backtest", label: "Quantitative Backtesting", category: "Navigation", href: "/backtesting", icon: History, meta: "Walk-Forward Engine" },
  { id: "nav-portfolio", label: "Portfolio Intelligence", category: "Navigation", href: "/portfolio", icon: Briefcase, meta: "Risk & Allocation" },
  { id: "nav-analogue", label: "Analogue Explorer", category: "Navigation", href: "/analogue", icon: Search, meta: "Pattern Matching" },
  { id: "nav-discovery", label: "Autonomous Discovery", category: "Navigation", href: "/discovery", icon: Compass, meta: "Mode A Discovery" },
  { id: "nav-settings", label: "System & Provider Settings", category: "Navigation", href: "/settings", icon: Settings, meta: "Provider Switcher" },
];

export const CommandPalette: React.FC<{
  isOpen: boolean;
  onClose: () => void;
}> = ({ isOpen, onClose }) => {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);

  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [instruments, setInstruments] = useState<PaletteItem[]>([]);

  // Load database instruments for symbol search
  useEffect(() => {
    fetchInstruments({ limit: 100 })
      .then((res) => {
        if (res && res.items) {
          const mapped: PaletteItem[] = res.items.map((i) => ({
            id: `inst-${i.id}`,
            label: `${i.symbol} — ${i.name}`,
            category: "Instruments",
            href: `/instruments/${i.id}`,
            icon: Microscope,
            meta: `${i.exchange_code} • ${i.currency}`,
          }));
          setInstruments(mapped);
        }
      })
      .catch(() => null);
  }, []);

  // Filter items
  const allItems = [...DEFAULT_NAV_ITEMS, ...instruments];
  const filtered = allItems.filter(
    (item) =>
      item.label.toLowerCase().includes(query.toLowerCase()) ||
      (item.meta && item.meta.toLowerCase().includes(query.toLowerCase()))
  );

  useEffect(() => {
    setSelectedIndex(0);
  }, [query]);

  // Focus input when opened
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => inputRef.current?.focus(), 50);
    } else {
      setQuery("");
    }
  }, [isOpen]);

  // Keyboard navigation inside palette
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setSelectedIndex((prev) => (prev + 1) % Math.max(1, filtered.length));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setSelectedIndex((prev) => (prev - 1 + filtered.length) % Math.max(1, filtered.length));
    } else if (e.key === "Enter" && filtered[selectedIndex]) {
      e.preventDefault();
      router.push(filtered[selectedIndex].href);
      onClose();
    } else if (e.key === "Escape") {
      e.preventDefault();
      onClose();
    }
  };

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-20 bg-black/75 backdrop-blur-sm p-4 animate-in fade-in duration-100"
      onClick={onClose}
    >
      <div
        className="w-full max-w-2xl rounded-xl border border-border bg-[#0a0f1d] shadow-2xl overflow-hidden font-mono text-xs flex flex-col"
        onClick={(e) => e.stopPropagation()}
        onKeyDown={handleKeyDown}
      >
        {/* Search Input Bar */}
        <div className="flex items-center px-4 py-3.5 border-b border-border bg-surface-elevated">
          <Search className="h-4 w-4 text-primary mr-3 shrink-0" />
          <input
            ref={inputRef}
            type="text"
            placeholder="Type a command or search symbol (e.g. RELIANCE, Scanner, Predictions)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="w-full bg-transparent text-white placeholder-slate-500 focus:outline-none text-sm"
          />
          <button
            onClick={onClose}
            className="rounded p-1 text-slate-500 hover:text-white transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Results List */}
        <div className="max-h-96 overflow-y-auto divide-y divide-[#111827] p-2 scrollbar-thin">
          {filtered.length === 0 ? (
            <div className="p-8 text-center text-slate-500">
              No matching commands or instruments for &quot;{query}&quot;
            </div>
          ) : (
            filtered.map((item, idx) => {
              const Icon = item.icon;
              const isSelected = idx === selectedIndex;
              return (
                <div
                  key={item.id}
                  onClick={() => {
                    router.push(item.href);
                    onClose();
                  }}
                  className={`flex items-center justify-between px-3 py-2.5 rounded-lg cursor-pointer transition-colors ${
                    isSelected
                      ? "bg-primary/10 text-primary border-l-2 border-primary"
                      : "text-slate-300 hover:bg-surface-elevated"
                  }`}
                >
                  <div className="flex items-center space-x-3 min-w-0">
                    <Icon className={`h-4 w-4 shrink-0 ${isSelected ? "text-primary" : "text-slate-400"}`} />
                    <div className="flex flex-col truncate">
                      <span className="font-semibold text-white truncate">{item.label}</span>
                      {item.meta && (
                        <span className="text-[10px] text-slate-500 truncate">{item.meta}</span>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center space-x-2 shrink-0">
                    <span className="text-[9px] uppercase px-1.5 py-0.5 rounded border border-border bg-surface-elevated text-slate-400">
                      {item.category}
                    </span>
                    <ArrowRight className={`h-3 w-3 ${isSelected ? "text-primary" : "text-slate-600"}`} />
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Palette Footer Shortcuts */}
        <div className="flex items-center justify-between border-t border-border bg-[#070b14] px-4 py-2 text-[10px] text-slate-500">
          <div className="flex items-center space-x-3">
            <span>↑↓ Navigate</span>
            <span>↵ Select</span>
            <span>ESC Close</span>
          </div>
          <span>ECHO Terminal Command Palette</span>
        </div>
      </div>
    </div>
  );
};
