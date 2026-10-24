"use client";

import React, { useState, useRef, useEffect } from "react";
import Link from "next/link";
import {
  Server,
  ChevronDown,
  CheckCircle2,
  AlertTriangle,
  Radio,
  ExternalLink,
  ShieldAlert,
  Activity,
  Layers,
  Info,
} from "lucide-react";
import { useProvider, MarketDataProvider } from "@/context/ProviderContext";

export const ProviderSelector: React.FC = () => {
  const {
    selectedProvider,
    activeProvider,
    providerStatus,
    feedStatus,
    isLive,
    switchProvider,
    isLoading,
  } = useProvider();

  const [isOpen, setIsOpen] = useState<boolean>(false);
  const containerRef = useRef<HTMLDivElement>(null);

  // Close popover on escape key or outside click
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setIsOpen(false);
    };
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };

    if (isOpen) {
      document.addEventListener("keydown", handleKeyDown);
      document.addEventListener("mousedown", handleClickOutside);
    }
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [isOpen]);

  const handleSelect = async (provider: MarketDataProvider) => {
    if (provider === selectedProvider) return;
    await switchProvider(provider);
    setIsOpen(false);
  };

  const getFeedBadgeClass = (status: string) => {
    switch (status) {
      case "REAL_TIME":
        return "bg-teal-glow text-teal border-teal/40 font-bold";
      case "DELAYED":
        return "bg-amber-950/70 text-amber-300 border-amber-800/40 font-semibold";
      case "STALE":
        return "bg-orange-950/70 text-orange-300 border-orange-800/40 font-semibold";
      case "UNAVAILABLE":
      default:
        return "bg-surface-elevated text-slate-400 border-border font-medium";
    }
  };

  return (
    <div className="relative inline-block text-left" ref={containerRef}>
      {/* Trigger Button in Header */}
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        aria-expanded={isOpen}
        aria-haspopup="true"
        className="flex items-center space-x-2 text-xs font-mono bg-surface-elevated/80 hover:bg-surface-elevated px-3 py-1.5 rounded-lg border border-border hover:border-primary/50 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
      >
        <Server className="h-3.5 w-3.5 text-primary" />
        <div className="flex items-center space-x-1.5">
          <span className="text-slate-400">DATA:</span>
          <span className="font-bold text-white uppercase">{selectedProvider}</span>
          <span
            className={`inline-block px-1.5 py-0.2 rounded text-[10px] border ${getFeedBadgeClass(
              feedStatus
            )}`}
          >
            {feedStatus}
          </span>
        </div>
        <ChevronDown
          className={`h-3.5 w-3.5 text-slate-400 transition-transform duration-200 ${
            isOpen ? "rotate-180 text-primary" : ""
          }`}
        />
      </button>

      {/* Popover Menu */}
      {isOpen && (
        <div className="absolute right-0 mt-2 w-96 rounded-xl border border-border-light bg-surface shadow-2xl z-50 overflow-hidden backdrop-blur-xl animate-in fade-in-0 zoom-in-95 duration-150">
          {/* Header */}
          <div className="border-b border-border p-4 bg-surface-elevated/40">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <Layers className="h-4 w-4 text-primary" />
                <h3 className="text-sm font-bold text-white">Market Data Provider Selector</h3>
              </div>
              <span className="text-[10px] font-mono text-slate-400 bg-surface px-2 py-0.5 rounded border border-border">
                PERSISTENT PREFERENCE
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-400 font-sans">
              Choose your authoritative market data source. Real-time requires authenticated provider entitlement.
            </p>
          </div>

          {/* Three Separate Facts Matrix */}
          <div className="p-3 bg-surface-highlight/30 border-b border-border grid grid-cols-3 gap-2 font-mono text-[11px]">
            <div className="rounded border border-border/60 bg-surface p-2">
              <span className="text-[9px] uppercase text-slate-500 block">1. SELECTED</span>
              <span className="font-bold text-white uppercase truncate block mt-0.5">
                {selectedProvider}
              </span>
            </div>
            <div className="rounded border border-border/60 bg-surface p-2">
              <span className="text-[9px] uppercase text-slate-500 block">2. ACTIVE</span>
              <span className="font-bold text-primary uppercase truncate block mt-0.5">
                {activeProvider?.code || "yfinance"}
              </span>
            </div>
            <div className="rounded border border-border/60 bg-surface p-2">
              <span className="text-[9px] uppercase text-slate-500 block">3. FEED MODE</span>
              <span
                className={`font-bold uppercase truncate block mt-0.5 ${
                  feedStatus === "REAL_TIME"
                    ? "text-teal"
                    : feedStatus === "DELAYED"
                    ? "text-amber-400"
                    : "text-slate-400"
                }`}
              >
                {feedStatus}
              </span>
            </div>
          </div>

          {/* Options List */}
          <div className="p-3 space-y-2">
            {/* Yahoo Finance Option */}
            <div
              onClick={() => handleSelect("yfinance")}
              className={`p-3 rounded-lg border cursor-pointer transition-all ${
                selectedProvider === "yfinance"
                  ? "border-primary/60 bg-primary-subtle"
                  : "border-border bg-surface-elevated/30 hover:bg-surface-elevated hover:border-slate-700"
              }`}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-2">
                  <div
                    className={`h-3 w-3 rounded-full border flex items-center justify-center ${
                      selectedProvider === "yfinance"
                        ? "border-primary bg-primary"
                        : "border-slate-600 bg-transparent"
                    }`}
                  >
                    {selectedProvider === "yfinance" && (
                      <span className="h-1.5 w-1.5 rounded-full bg-slate-950" />
                    )}
                  </div>
                  <span className="text-xs font-bold text-white">Yahoo Finance</span>
                </div>
                <span className="rounded px-2 py-0.5 text-[10px] font-mono font-semibold border border-amber-800/50 bg-amber-950/40 text-amber-300">
                  DELAYED (15M)
                </span>
              </div>
              <p className="mt-1.5 text-[11px] text-slate-400 pl-5 font-sans leading-relaxed">
                Public research fallback. Delayed 15 minutes for Indian cash equities (NSE/BSE). Full global market coverage. Zero authentication required.
              </p>
            </div>

            {/* Samco Option */}
            <div
              onClick={() => handleSelect("samco")}
              className={`p-3 rounded-lg border cursor-pointer transition-all ${
                selectedProvider === "samco"
                  ? "border-teal/60 bg-teal-glow"
                  : "border-border bg-surface-elevated/30 hover:bg-surface-elevated hover:border-slate-700"
              }`}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-2">
                  <div
                    className={`h-3 w-3 rounded-full border flex items-center justify-center ${
                      selectedProvider === "samco"
                        ? "border-teal bg-teal"
                        : "border-slate-600 bg-transparent"
                    }`}
                  >
                    {selectedProvider === "samco" && (
                      <span className="h-1.5 w-1.5 rounded-full bg-slate-950" />
                    )}
                  </div>
                  <span className="text-xs font-bold text-white">Samco Trade API v3.2</span>
                </div>
                <span
                  className={`rounded px-2 py-0.5 text-[10px] font-mono border ${
                    providerStatus?.credentials_present && providerStatus?.authenticated
                      ? "border-teal/60 bg-teal-glow text-teal font-bold"
                      : "border-slate-700 bg-surface text-slate-400 font-medium"
                  }`}
                >
                  {providerStatus?.credentials_present && providerStatus?.authenticated
                    ? "REAL-TIME (WSS)"
                    : "UNAVAILABLE"}
                </span>
              </div>
              <p className="mt-1.5 text-[11px] text-slate-400 pl-5 font-sans leading-relaxed">
                Zero-subscription retail trading API. Real-time streaming ticks via WebSocket (`wss://stream.samco.in`). Up to 30 years historical OHLCV for NSE equities.
              </p>
            </div>
          </div>

          {/* Operational Status / Actionable Notice */}
          <div className="p-3 bg-surface-elevated/50 border-t border-border text-xs font-mono">
            {selectedProvider === "samco" && (!providerStatus?.credentials_present || !providerStatus?.authenticated) ? (
              <div className="rounded border border-amber-900/50 bg-amber-950/20 p-2.5 space-y-1 text-amber-300">
                <div className="flex items-center space-x-1.5 font-bold">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                  <span>CREDENTIALS MISSING (SAFE FALLBACK ACTIVE)</span>
                </div>
                <p className="text-[11px] text-amber-200/80 font-sans leading-normal">
                  SAMCO_API_KEY and SAMCO_API_SECRET are missing in your environment. No fake ticks will be generated. All queries will safely route to Yahoo Finance.
                </p>
              </div>
            ) : selectedProvider === "yfinance" ? (
              <div className="flex items-center space-x-1.5 text-slate-400 text-[11px]">
                <Info className="h-3.5 w-3.5 text-primary shrink-0" />
                <span>Yahoo Finance research mode active. Historical and 15m delayed data.</span>
              </div>
            ) : (
              <div className="flex items-center space-x-1.5 text-teal text-[11px] font-bold">
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                <span>Live stream connected & verified. Real-time ticks active.</span>
              </div>
            )}
          </div>

          {/* Footer Link to Settings */}
          <div className="p-2.5 bg-surface border-t border-border flex items-center justify-between text-[11px] font-mono text-slate-400">
            <span>Configure API keys & IP Whitelist:</span>
            <Link
              href="/settings"
              onClick={() => setIsOpen(false)}
              className="flex items-center space-x-1 text-primary hover:underline font-bold"
            >
              <span>Settings</span>
              <ExternalLink className="h-3 w-3" />
            </Link>
          </div>
        </div>
      )}
    </div>
  );
};
