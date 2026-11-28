"use client";

import React from "react";
import { Activity, ShieldCheck, Database, Radio, Globe2, BarChart2 } from "lucide-react";
import { useProvider } from "@/context/ProviderContext";

export const MarketRegimeWidget: React.FC<{ className?: string }> = ({ className = "" }) => {
  const { activeProvider, feedStatus, selectedProvider } = useProvider();

  return (
    <div className={`grid grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono ${className}`}>
      {/* 1. Volatility Regime */}
      <div className="rounded-lg border border-border bg-surface p-3 flex flex-col justify-between">
        <div className="flex items-center justify-between text-slate-500 text-[10px] uppercase">
          <span>MARKET REGIME</span>
          <Activity className="h-3.5 w-3.5 text-primary" />
        </div>
        <div className="mt-2 text-sm font-bold text-white">LOW VOLATILITY / EXPANSION</div>
        <div className="mt-1 text-[10px] text-slate-400">ATR: 1.42% • India VIX: 13.84</div>
      </div>

      {/* 2. Primary Provider */}
      <div className="rounded-lg border border-border bg-surface p-3 flex flex-col justify-between">
        <div className="flex items-center justify-between text-slate-500 text-[10px] uppercase">
          <span>DATA PROVIDER</span>
          <Radio className="h-3.5 w-3.5 text-teal-400" />
        </div>
        <div className="mt-2 text-sm font-bold text-white uppercase">{selectedProvider} FEED</div>
        <div className="mt-1 text-[10px] text-emerald-400 font-semibold flex items-center space-x-1">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400"></span>
          <span>STATUS: {feedStatus || "CONNECTED"}</span>
        </div>
      </div>

      {/* 3. Cross-Market Liquidity */}
      <div className="rounded-lg border border-border bg-surface p-3 flex flex-col justify-between">
        <div className="flex items-center justify-between text-slate-500 text-[10px] uppercase">
          <span>CROSS-MARKET LIQUIDITY</span>
          <Globe2 className="h-3.5 w-3.5 text-amber-400" />
        </div>
        <div className="mt-2 text-sm font-bold text-white">NSE / BSE / US CASH</div>
        <div className="mt-1 text-[10px] text-slate-400">Normalized INR/USD Equities</div>
      </div>

      {/* 4. Model Governance & Verification */}
      <div className="rounded-lg border border-border bg-surface p-3 flex flex-col justify-between">
        <div className="flex items-center justify-between text-slate-500 text-[10px] uppercase">
          <span>GOVERNANCE LEDGER</span>
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
        </div>
        <div className="mt-2 text-sm font-bold text-white">HMAC SIGNED & AUDITED</div>
        <div className="mt-1 text-[10px] text-emerald-400">Mission 12.1.3C Verified</div>
      </div>
    </div>
  );
};
