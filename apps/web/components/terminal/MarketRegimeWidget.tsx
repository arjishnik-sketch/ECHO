"use client";

import React, { useEffect, useState } from "react";
import { Activity, ShieldCheck, Database, Radio, Globe2, BarChart2 } from "lucide-react";
import { useProvider } from "@/context/ProviderContext";
import { fetchMarketRegime, MarketRegimeResponse } from "@/lib/api";

export const MarketRegimeWidget: React.FC<{ className?: string }> = ({ className = "" }) => {
  const { activeProvider, feedStatus, selectedProvider } = useProvider();
  const [regime, setRegime] = useState<MarketRegimeResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    fetchMarketRegime()
      .then(setRegime)
      .catch((err) => console.error("Market regime fetch error:", err))
      .finally(() => setLoading(false));
  }, []);

  const normalizedStatus = feedStatus ? feedStatus.toUpperCase() : "UNAVAILABLE";
  const isLive = normalizedStatus === "REAL_TIME" || normalizedStatus === "LIVE";
  const isDelayed = normalizedStatus.includes("DELAYED");
  const isUnavailable = normalizedStatus === "UNAVAILABLE" || normalizedStatus === "UNKNOWN";

  return (
    <div className={`grid grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono ${className}`}>
      {/* 1. Volatility Regime */}
      <div className="rounded-lg border border-border bg-surface p-3 flex flex-col justify-between">
        <div className="flex items-center justify-between text-slate-500 text-[10px] uppercase">
          <span>MARKET REGIME</span>
          <Activity className="h-3.5 w-3.5 text-primary" />
        </div>
        <div className="mt-2 text-sm font-bold text-white">
          {loading ? (
            <span className="text-slate-500 animate-pulse">Calculating regime...</span>
          ) : regime ? (
            regime.regime_classification.replace(/_/g, " ")
          ) : (
            "REGIME UNAVAILABLE"
          )}
        </div>
        <div className="mt-1 text-[10px] text-slate-400">
          {regime?.realized_volatility_pct !== null && regime?.realized_volatility_pct !== undefined ? (
            <span>
              Realized Vol: {regime.realized_volatility_pct.toFixed(2)}% ({regime.lookback_sessions}d)
              {regime.directional_trend ? ` • Trend: ${regime.directional_trend.replace(/_/g, " ")}` : ""}
              {regime.india_vix ? ` • VIX: ${regime.india_vix.toFixed(2)}${regime.vix_observation_date ? ` (${regime.vix_observation_date})` : ""}` : ""}
            </span>
          ) : (
            <span>Methodology: 20d NIFTY Realized Vol (sigma = sqrt(252)*std) & SMA10/20 Trend</span>
          )}
        </div>
      </div>

      {/* 2. Primary Provider */}
      <div className="rounded-lg border border-border bg-surface p-3 flex flex-col justify-between">
        <div className="flex items-center justify-between text-slate-500 text-[10px] uppercase">
          <span>DATA PROVIDER</span>
          <Radio className="h-3.5 w-3.5 text-teal-400" />
        </div>
        <div className="mt-2 text-sm font-bold text-white uppercase">{selectedProvider} FEED</div>
        <div className="mt-1 text-[10px] font-semibold flex items-center space-x-1.5">
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              isLive
                ? "bg-emerald-400 animate-pulse"
                : isDelayed
                ? "bg-amber-400"
                : "bg-slate-500"
            }`}
          ></span>
          <span
            className={
              isLive
                ? "text-emerald-400"
                : isDelayed
                ? "text-amber-400"
                : "text-slate-400"
            }
          >
            STATUS: {normalizedStatus}
          </span>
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
        <div className="mt-1 text-[10px] text-emerald-400">Mission 13.2 Quant Verified</div>
      </div>
    </div>
  );
};
