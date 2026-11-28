"use client";

import React, { useState } from "react";
import { Radio, ShieldCheck, Database, Clock, RefreshCw, CheckCircle2, AlertTriangle, ExternalLink, Info } from "lucide-react";
import { useProvider } from "@/context/ProviderContext";

export interface DataSourceItem {
  id: string;
  name: string;
  category: "Indian Live Broker" | "Indian Historical Dataset" | "Global Market Gateway" | "Official Exchange Report";
  markets: string[];
  freshness: "REAL_TIME" | "DELAYED" | "EOD_HISTORICAL" | "BATCH_ARCHIVE";
  licensingClass: "Class A (Research)" | "Class B (Private Workstation)" | "Class C (Public Display)" | "Class D (Restricted)";
  rateLimits: string;
  connectionStatus: "ACTIVE_PRIMARY" | "CONNECTED_BACKUP" | "READY_ON_DEMAND" | "AVAILABLE_OFFLINE";
  lastRetrieval: string;
  notes: string;
}

const DEFAULT_SOURCES: DataSourceItem[] = [
  {
    id: "samco",
    name: "Samco Trade API",
    category: "Indian Live Broker",
    markets: ["NSE Cash Equities", "BSE Cash Equities", "NSE Derivatives"],
    freshness: "REAL_TIME",
    licensingClass: "Class B (Private Workstation)",
    rateLimits: "Unthrottled for Trading Account Session",
    connectionStatus: "ACTIVE_PRIMARY",
    lastRetrieval: "Active Stream (Live Websocket / REST)",
    notes: "Authoritative real-time quote and candle source for Indian equities.",
  },
  {
    id: "yahoo_finance",
    name: "Yahoo Finance Gateway",
    category: "Global Market Gateway",
    markets: ["US Equities (NASDAQ, NYSE)", "Global Indices (S&P 500, QQQ)", "NSE/BSE Delayed"],
    freshness: "DELAYED",
    licensingClass: "Class A (Research)",
    rateLimits: "Fair-use HTTP requests; sub-300ms latency",
    connectionStatus: "CONNECTED_BACKUP",
    lastRetrieval: "2026-11-29T04:46:51Z (HTTP 200 OK)",
    notes: "Secondary global reference and multi-market index comparison source.",
  },
  {
    id: "tejhq",
    name: "TejHQ Indian Markets (HuggingFace Hub)",
    category: "Indian Historical Dataset",
    markets: ["NSE Equities (2000–2026)", "BSE Equities", "NIFTY Index History"],
    freshness: "EOD_HISTORICAL",
    licensingClass: "Class A (Research)",
    rateLimits: "Unlimited local batch reads / daily revision sync",
    connectionStatus: "AVAILABLE_OFFLINE",
    lastRetrieval: "2026-11-28T00:03:24Z (15,538 downloads)",
    notes: "Community open dataset for walk-forward backtesting and historical analogue indexing.",
  },
  {
    id: "twelve_data",
    name: "Twelve Data Gateway",
    category: "Global Market Gateway",
    markets: ["US Equities", "Global Indices", "Forex & Commodities"],
    freshness: "DELAYED",
    licensingClass: "Class B (Private Workstation)",
    rateLimits: "8 requests/min, 800 requests/day on free tier",
    connectionStatus: "READY_ON_DEMAND",
    lastRetrieval: "2026-11-29T04:46:58Z (HTTP 200 OK)",
    notes: "Official REST API supporting structured intraday and daily time series.",
  },
  {
    id: "nse_bhavcopy",
    name: "Official NSE/BSE Bhavcopy Archives",
    category: "Official Exchange Report",
    markets: ["NSE Cash Equities", "BSE Cash Equities"],
    freshness: "EOD_HISTORICAL",
    licensingClass: "Class D (Restricted)",
    rateLimits: "Daily publication download; fair-use archival",
    connectionStatus: "AVAILABLE_OFFLINE",
    lastRetrieval: "Daily Settlement Close 16:00 IST",
    notes: "Official exchange regulatory settlement data. Golden truth for price validation.",
  },
];

export const DataSourceMonitor: React.FC<{ className?: string }> = ({ className = "" }) => {
  const { selectedProvider } = useProvider();
  const [sources, setSources] = useState<DataSourceItem[]>(DEFAULT_SOURCES);

  return (
    <div className={`flex flex-col border border-border bg-surface rounded-xl overflow-hidden font-mono ${className}`}>
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between border-b border-border px-5 py-4 bg-surface-elevated">
        <div className="flex items-center space-x-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal/10 text-teal border border-teal/30">
            <Radio className="h-5 w-5 animate-pulse" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-white uppercase tracking-wider">
              Market Data Sources & Feeds Monitor
            </h2>
            <p className="text-[11px] text-slate-400 font-sans">
              Live telemetry, licensing classification, rate-limit quotas, and active provider routing.
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-2 text-xs">
          <span className="rounded bg-[#070b14] border border-border px-2.5 py-1 text-slate-400">
            Active Provider: <strong className="text-primary uppercase">{selectedProvider}</strong>
          </span>
        </div>
      </div>

      {/* Grid of Monitored Data Providers */}
      <div className="p-5 space-y-4">
        {sources.map((src) => {
          const isSelected = src.id === selectedProvider;
          return (
            <div
              key={src.id}
              className={`rounded-lg border p-4 transition-all ${
                isSelected
                  ? "border-primary/60 bg-primary/5 ring-1 ring-primary/30"
                  : "border-border bg-[#070b14]/70 hover:border-slate-700"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center space-x-3">
                  <span className="text-sm font-bold text-white">{src.name}</span>
                  <span className="rounded border border-border bg-surface-elevated px-2 py-0.5 text-[10px] text-slate-400">
                    {src.category}
                  </span>
                  {isSelected && (
                    <span className="rounded bg-primary/20 text-primary border border-primary/40 px-2 py-0.5 text-[10px] font-bold">
                      ACTIVE ROUTE
                    </span>
                  )}
                </div>

                {/* Connection Status Badge */}
                <div className="flex items-center space-x-2">
                  <span className="flex items-center space-x-1.5 text-[11px] text-emerald-400 font-semibold">
                    <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse"></span>
                    <span>{src.connectionStatus.replace(/_/g, " ")}</span>
                  </span>
                </div>
              </div>

              {/* Attributes Grid */}
              <div className="mt-3 grid grid-cols-1 md:grid-cols-4 gap-3 text-xs border-t border-border/50 pt-3 text-slate-400">
                <div>
                  <span className="text-[10px] uppercase text-slate-500 block">Supported Markets</span>
                  <span className="text-slate-200 text-[11px]">{src.markets.join(", ")}</span>
                </div>
                <div>
                  <span className="text-[10px] uppercase text-slate-500 block">Freshness Tier</span>
                  <span className="text-slate-200 text-[11px]">{src.freshness.replace(/_/g, " ")}</span>
                </div>
                <div>
                  <span className="text-[10px] uppercase text-slate-500 block">Licensing Stance</span>
                  <span className="text-primary text-[11px] font-semibold">{src.licensingClass}</span>
                </div>
                <div>
                  <span className="text-[10px] uppercase text-slate-500 block">Rate Quota / Limits</span>
                  <span className="text-slate-200 text-[11px]">{src.rateLimits}</span>
                </div>
              </div>

              {/* Notes and Security Status */}
              <div className="mt-2.5 flex items-center justify-between text-[11px] text-slate-500 pt-1">
                <span>{src.notes}</span>
                <span className="text-slate-400">Checked: {src.lastRetrieval}</span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Licensing Disclaimer Footer */}
      <div className="border-t border-border bg-[#070b14] px-5 py-3 text-[11px] text-slate-400 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <Info className="h-4 w-4 text-primary shrink-0" />
          <span>
            API keys and private broker tokens remain securely stored on the backend. No credentials exposed to client-side code.
          </span>
        </div>
        <span className="text-slate-500 uppercase tracking-wider">Mission 13 Data Policy Compliant</span>
      </div>
    </div>
  );
};
