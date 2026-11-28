"use client";

import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import {
  fetchMarketDiscovery,
  ModeADiscoveryResponse,
  ModeADiscoveryOpportunity,
} from "@/lib/api";
import { useProvider } from "@/context/ProviderContext";
import {
  Compass,
  TrendingUp,
  TrendingDown,
  Activity,
  Zap,
  Volume2,
  ShieldAlert,
  ArrowRight,
  RefreshCw,
  SlidersHorizontal,
  ChevronRight,
  Info,
} from "lucide-react";

export default function AutonomousDiscoveryPage() {
  const { providerChangeKey } = useProvider();
  const [exchange, setExchange] = useState<string>("NSE");
  const [discovery, setDiscovery] = useState<ModeADiscoveryResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<string>("top_ranked");

  const loadDiscovery = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchMarketDiscovery({ exchange });
      setDiscovery(data);
    } catch (err: any) {
      setError(err?.message || "Failed to load autonomous discovery");
    } finally {
      setLoading(false);
    }
  }, [exchange]);

  useEffect(() => {
    loadDiscovery();
  }, [loadDiscovery, providerChangeKey]);

  const getStanceColor = (bias: string) => {
    switch (bias.toLowerCase()) {
      case "bullish":
        return "text-emerald-400 bg-emerald-950/60 border-emerald-800/80";
      case "bearish":
        return "text-rose-400 bg-rose-950/60 border-rose-800/80";
      default:
        return "text-slate-300 bg-slate-900 border-slate-700";
    }
  };

  const getVolColor = (regime: string) => {
    switch (regime.toLowerCase()) {
      case "low":
        return "text-blue-400 bg-blue-950/40 border-blue-900/60";
      case "expanding":
        return "text-amber-400 bg-amber-950/40 border-amber-900/60";
      case "extreme":
        return "text-rose-400 bg-rose-950/40 border-rose-900/60";
      default:
        return "text-emerald-400 bg-emerald-950/40 border-emerald-900/60";
    }
  };

  const currentList: ModeADiscoveryOpportunity[] = discovery
    ? (discovery as any)[activeTab] || discovery.top_ranked
    : [];

  return (
    <div className="space-y-6">
      {/* Page Title & Controls */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-border pb-5">
        <div>
          <div className="flex items-center space-x-3">
            <div className="p-2 rounded-lg bg-primary/10 border border-primary/20 text-primary">
              <Compass className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-foreground">
                Autonomous Market Discovery (Mode A)
              </h1>
              <p className="text-sm text-muted-foreground">
                Self-directed Indian equity scanner identifying emergent setups, unusual volume, and risk-adjusted opportunities.
              </p>
            </div>
          </div>
        </div>

        {/* Exchange Filter & Refresh */}
        <div className="flex items-center space-x-3">
          <div className="flex items-center rounded-lg bg-surface border border-border p-1">
            <button
              onClick={() => setExchange("NSE")}
              className={`px-3 py-1.5 text-xs font-semibold rounded-md transition-colors ${
                exchange === "NSE"
                  ? "bg-primary text-primary-foreground shadow"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              NSE Equities
            </button>
            <button
              onClick={() => setExchange("BSE")}
              className={`px-3 py-1.5 text-xs font-semibold rounded-md transition-colors ${
                exchange === "BSE"
                  ? "bg-primary text-primary-foreground shadow"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              BSE Equities
            </button>
            <button
              onClick={() => setExchange("ALL")}
              className={`px-3 py-1.5 text-xs font-semibold rounded-md transition-colors ${
                exchange === "ALL"
                  ? "bg-primary text-primary-foreground shadow"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              All India
            </button>
          </div>

          <button
            onClick={loadDiscovery}
            disabled={loading}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg border border-border bg-surface text-foreground hover:bg-surface-elevated text-xs font-medium transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin text-primary" : ""}`} />
            <span>Scan Now</span>
          </button>
        </div>
      </div>

      {/* Benchmark & Market Regime Ribbon */}
      {discovery && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="p-4 rounded-xl border border-border bg-surface">
            <span className="text-xs font-medium text-muted-foreground">Macro Regime</span>
            <div className="mt-1 flex items-center justify-between">
              <span className="text-base font-bold text-foreground">
                {discovery.market_regime.replace(/_/g, " ")}
              </span>
              <span className="text-xs px-2 py-0.5 rounded font-mono border border-primary/30 bg-primary/10 text-primary">
                {discovery.benchmark_status.macro_posture.replace(/_/g, " ")}
              </span>
            </div>
          </div>

          <div className="p-4 rounded-xl border border-border bg-surface">
            <span className="text-xs font-medium text-muted-foreground">NIFTY 50 Benchmark</span>
            <div className="mt-1 flex items-baseline space-x-2">
              <span className="text-lg font-bold font-mono text-foreground">
                {discovery.benchmark_status.nifty50.toLocaleString("en-IN")}
              </span>
              <span
                className={`text-xs font-mono font-medium ${
                  discovery.benchmark_status.change_pct >= 0 ? "text-emerald-400" : "text-rose-400"
                }`}
              >
                {discovery.benchmark_status.change_pct >= 0 ? "+" : ""}
                {discovery.benchmark_status.change_pct.toFixed(2)}%
              </span>
            </div>
          </div>

          <div className="p-4 rounded-xl border border-border bg-surface">
            <span className="text-xs font-medium text-muted-foreground">India VIX Volatility</span>
            <div className="mt-1 flex items-baseline space-x-2">
              <span className="text-lg font-bold font-mono text-foreground">
                {discovery.benchmark_status.india_vix.toFixed(2)}
              </span>
              <span className="text-xs px-2 py-0.5 rounded font-mono border border-emerald-900 bg-emerald-950/40 text-emerald-400">
                NORMAL REGIME
              </span>
            </div>
          </div>

          <div className="p-4 rounded-xl border border-border bg-surface">
            <span className="text-xs font-medium text-muted-foreground">Discovery Yield</span>
            <div className="mt-1 flex items-baseline justify-between">
              <span className="text-lg font-bold font-mono text-primary">
                {discovery.matched_opportunities_count} Setups
              </span>
              <span className="text-xs text-muted-foreground">
                from {discovery.total_instruments_scanned} scanned
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Category Tabs */}
      <div className="flex items-center space-x-2 overflow-x-auto pb-1 border-b border-border text-xs">
        {[
          { key: "top_ranked", label: "Top Ranked", icon: Zap },
          { key: "bullish_candidates", label: "Bullish Setups", icon: TrendingUp },
          { key: "bearish_candidates", label: "Bearish Breakdowns", icon: TrendingDown },
          { key: "emerging_momentum", label: "Emerging Momentum", icon: Activity },
          { key: "unusual_volume", label: "Unusual Volume", icon: Volume2 },
          { key: "sector_opportunities", label: "Sector Leadership", icon: SlidersHorizontal },
          { key: "high_risk_candidates", label: "High Risk / High Vol", icon: ShieldAlert },
          { key: "fundamental_improvement", label: "Fundamental Turnaround", icon: Activity },
          { key: "corporate_event_opportunities", label: "Corporate Catalysts", icon: Info },
          { key: "divergence_candidates", label: "Divergence Setups", icon: SlidersHorizontal },
        ].map((tab) => {
          const Icon = tab.icon;
          const count = discovery ? ((discovery as any)[tab.key] || []).length : 0;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`flex items-center space-x-2 px-3.5 py-2 rounded-lg font-medium transition-colors whitespace-nowrap ${
                activeTab === tab.key
                  ? "bg-surface-elevated text-primary border border-border shadow-sm"
                  : "text-muted-foreground hover:text-foreground hover:bg-surface"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{tab.label}</span>
              <span className="px-1.5 py-0.2 rounded-full font-mono text-[10px] bg-surface border border-border text-muted-foreground">
                {count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Error Notice */}
      {error && (
        <div className="p-4 rounded-xl border border-rose-800/80 bg-rose-950/30 text-rose-300 text-sm flex items-center space-x-3">
          <Info className="h-5 w-5 text-rose-400 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Loading Skeleton */}
      {loading && !discovery && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="p-6 rounded-xl border border-border bg-surface animate-pulse h-48" />
          ))}
        </div>
      )}

      {/* Opportunities Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {currentList.map((opp) => (
          <div
            key={opp.instrument_id}
            className="p-5 rounded-xl border border-border bg-surface hover:border-primary/40 transition-all group flex flex-col justify-between space-y-4"
          >
            <div>
              {/* Header row: Symbol, Name, EAS Score & Bias */}
              <div className="flex items-start justify-between">
                <div>
                  <div className="flex items-center space-x-2">
                    <span className="text-lg font-bold font-mono text-foreground tracking-tight">
                      {opp.symbol}
                    </span>
                    <span className="text-[11px] px-2 py-0.5 rounded font-mono border border-border text-muted-foreground">
                      {opp.exchange}
                    </span>
                    <span className="text-xs text-muted-foreground truncate max-w-[180px]">
                      {opp.name}
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    Sector: <span className="text-foreground font-medium">{opp.sector || "Equity"}</span>
                  </div>
                </div>

                <div className="text-right flex flex-col items-end">
                  <div className="flex items-center space-x-1.5">
                    <span className="text-xs text-muted-foreground">EAS Score:</span>
                    <span className="text-base font-bold font-mono text-primary">
                      {opp.expected_attractiveness_score.toFixed(1)}
                    </span>
                  </div>
                  <div className="mt-1 flex items-center space-x-1">
                    <span
                      className={`text-[11px] font-semibold uppercase px-2 py-0.5 rounded border ${getStanceColor(
                        opp.directional_bias
                      )}`}
                    >
                      {opp.directional_bias}
                    </span>
                    <span
                      className={`text-[10px] uppercase px-1.5 py-0.5 rounded border ${getVolColor(
                        opp.volatility_regime
                      )}`}
                    >
                      {opp.volatility_regime} VOL
                    </span>
                  </div>
                </div>
              </div>

              {/* Verified Price & Return expectations */}
              <div className="mt-4 p-3 rounded-lg bg-surface-elevated/60 border border-border/80 grid grid-cols-3 gap-2 text-center text-xs">
                <div>
                  <span className="text-muted-foreground block text-[11px]">Latest Price</span>
                  <span className="font-mono font-bold text-foreground text-sm">
                    ₹{opp.latest_price.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                  </span>
                </div>
                <div>
                  <span className="text-muted-foreground block text-[11px]">10d Target Return</span>
                  <span
                    className={`font-mono font-bold text-sm ${
                      opp.expected_return_pct >= 0 ? "text-emerald-400" : "text-rose-400"
                    }`}
                  >
                    {opp.expected_return_pct >= 0 ? "+" : ""}
                    {opp.expected_return_pct.toFixed(1)}%
                  </span>
                </div>
                <div>
                  <span className="text-muted-foreground block text-[11px]">Downside Risk</span>
                  <span className="font-mono font-bold text-rose-400 text-sm">
                    -{opp.downside_risk_pct.toFixed(1)}%
                  </span>
                </div>
              </div>

              {/* Trigger Tags */}
              <div className="mt-3 flex flex-wrap gap-1.5">
                {opp.signals.map((sig) => (
                  <span
                    key={sig}
                    className="text-[10px] font-mono px-2 py-0.5 rounded bg-primary/10 border border-primary/20 text-primary"
                  >
                    {sig.replace(/_/g, " ")}
                  </span>
                ))}
              </div>

              {/* Supporting & Contradictory Evidence */}
              <div className="mt-3 space-y-1 text-xs">
                {opp.supporting_evidence.slice(0, 2).map((ev, i) => (
                  <p key={i} className="text-slate-300 flex items-center space-x-1.5">
                    <span className="text-emerald-400 font-bold">✓</span>
                    <span className="truncate">{ev}</span>
                  </p>
                ))}
                {opp.contradictory_evidence.slice(0, 1).map((ev, i) => (
                  <p key={i} className="text-slate-400 flex items-center space-x-1.5">
                    <span className="text-rose-400 font-bold">✗</span>
                    <span className="truncate">{ev}</span>
                  </p>
                ))}
              </div>
            </div>

            {/* Action footer: Transition to Mode B */}
            <div className="pt-3 border-t border-border flex items-center justify-between text-xs">
              <span className="text-[11px] text-muted-foreground font-mono">
                Analogues: {opp.analogues_count} (sim: {(opp.top_analogue_similarity || 0.7).toFixed(2)})
              </span>

              <Link
                href={`/instruments/${opp.instrument_id}`}
                className="flex items-center space-x-1 text-primary hover:text-primary-hover font-semibold transition-colors group-hover:translate-x-0.5"
              >
                <span>Deep Analysis (Mode B)</span>
                <ChevronRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        ))}
      </div>

      {currentList.length === 0 && !loading && (
        <div className="p-12 text-center rounded-xl border border-border bg-surface text-muted-foreground text-sm">
          No opportunities currently match the selected criteria for {exchange}.
        </div>
      )}
    </div>
  );
}
