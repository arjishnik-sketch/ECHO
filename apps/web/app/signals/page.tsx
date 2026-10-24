"use client";

import React, { useEffect, useState, useCallback } from "react";
import {
  Zap,
  TrendingUp,
  TrendingDown,
  Minus,
  AlertCircle,
  RefreshCw,
  Filter,
  ChevronDown,
  ChevronUp,
  ShieldAlert,
  Loader2,
  Clock,
  Layers,
} from "lucide-react";
import { fetchSignals, SignalPayload } from "@/lib/api";

export default function SignalsPage() {
  const [signals, setSignals] = useState<SignalPayload[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedDirection, setSelectedDirection] = useState<string>("");
  const [selectedMarket, setSelectedMarket] = useState<string>("");
  const [timeframe, setTimeframe] = useState<string>("1d");

  // Track expanded rows for evidence breakdown
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const loadSignals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchSignals({
        market: selectedMarket || undefined,
        direction: selectedDirection || undefined,
        timeframe,
      });
      setSignals(res.items);
    } catch (err: any) {
      console.error("Failed to load signals:", err);
      setError(err.message || "Failed to load signals from backend.");
    } finally {
      setLoading(false);
    }
  }, [selectedMarket, selectedDirection, timeframe]);

  useEffect(() => {
    loadSignals();
  }, [loadSignals]);

  const toggleExpand = (id: string) => {
    setExpandedId(expandedId === id ? null : id);
  };

  const getDirectionBadge = (dir: string) => {
    switch (dir.toLowerCase()) {
      case "bullish":
        return (
          <span className="inline-flex items-center space-x-1.5 rounded-full bg-emerald-950/70 px-2.5 py-0.5 text-xs font-bold text-emerald-400 border border-emerald-800/50">
            <TrendingUp className="h-3.5 w-3.5" />
            <span>BULLISH</span>
          </span>
        );
      case "bearish":
        return (
          <span className="inline-flex items-center space-x-1.5 rounded-full bg-red-950/70 px-2.5 py-0.5 text-xs font-bold text-red-400 border border-red-800/50">
            <TrendingDown className="h-3.5 w-3.5" />
            <span>BEARISH</span>
          </span>
        );
      case "insufficient_evidence":
        return (
          <span className="inline-flex items-center space-x-1.5 rounded-full bg-amber-950/70 px-2.5 py-0.5 text-xs font-bold text-amber-400 border border-amber-800/50">
            <AlertCircle className="h-3.5 w-3.5" />
            <span>INSUFFICIENT DATA</span>
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center space-x-1.5 rounded-full bg-slate-800 px-2.5 py-0.5 text-xs font-bold text-slate-300 border border-border">
            <Minus className="h-3.5 w-3.5" />
            <span>NEUTRAL</span>
          </span>
        );
    }
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="inline-flex items-center space-x-2 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-medium text-primary font-mono mb-2">
            <span>RULE ENGINE v1.0.0 ACTIVE</span>
            <span>•</span>
            <span>DETERMINISTIC CONFLUENCE</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Cross-Market Signals
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Explainable signals generated from trend, momentum, relative volume, volatility regime,
            and historical analogue confluence.
          </p>
        </div>

        <button
          onClick={loadSignals}
          disabled={loading}
          className="inline-flex items-center space-x-2 rounded-lg border border-border bg-surface-elevated px-4 py-2 text-xs font-mono font-medium text-slate-300 hover:text-white hover:bg-slate-800 transition-colors self-start sm:self-auto"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin text-primary" : ""}`} />
          <span>Refresh Signals</span>
        </button>
      </div>

      {/* Filter Toolbar */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-border bg-surface p-4 shadow">
        <div className="flex items-center space-x-2 text-xs font-mono text-slate-400">
          <Filter className="h-3.5 w-3.5 text-primary" />
          <span>FILTER:</span>
        </div>

        {/* Direction Filter */}
        <select
          value={selectedDirection}
          onChange={(e) => setSelectedDirection(e.target.value)}
          className="rounded border border-border bg-surface-elevated px-3 py-1.5 text-xs font-mono text-white focus:outline-none focus:border-primary"
        >
          <option value="">All Directions</option>
          <option value="bullish">Bullish Only</option>
          <option value="bearish">Bearish Only</option>
          <option value="neutral">Neutral Only</option>
          <option value="insufficient_evidence">Insufficient Data Only</option>
        </select>

        {/* Market Filter */}
        <select
          value={selectedMarket}
          onChange={(e) => setSelectedMarket(e.target.value)}
          className="rounded border border-border bg-surface-elevated px-3 py-1.5 text-xs font-mono text-white focus:outline-none focus:border-primary"
        >
          <option value="">All Exchanges</option>
          <option value="NSE">NSE (India)</option>
          <option value="BSE">BSE (India)</option>
          <option value="NASDAQ">NASDAQ (US)</option>
          <option value="NYSE">NYSE (US)</option>
        </select>

        {/* Timeframe Filter */}
        <select
          value={timeframe}
          onChange={(e) => setTimeframe(e.target.value)}
          className="rounded border border-border bg-surface-elevated px-3 py-1.5 text-xs font-mono text-white focus:outline-none focus:border-primary"
        >
          <option value="1d">1D (Daily)</option>
          <option value="1wk">1WK (Weekly)</option>
        </select>

        <span className="text-xs text-slate-500 font-mono ml-auto">
          {signals.length} Signals Evaluated
        </span>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="rounded-lg border border-red-900/50 bg-red-950/20 p-4 text-xs font-mono text-red-300">
          <div className="flex items-center space-x-2">
            <ShieldAlert className="h-4 w-4 text-red-400" />
            <span>{error}</span>
          </div>
        </div>
      )}

      {/* Signals Table */}
      <div className="overflow-hidden rounded-xl border border-border bg-surface shadow-xl">
        {loading ? (
          <div className="flex h-64 flex-col items-center justify-center space-y-3 text-slate-400 font-mono text-xs">
            <Loader2 className="h-6 w-6 animate-spin text-primary" />
            <span>Evaluating deterministic multi-factor signals across universe...</span>
          </div>
        ) : signals.length === 0 ? (
          <div className="flex h-64 flex-col items-center justify-center text-slate-500 font-mono text-xs">
            <Zap className="h-8 w-8 text-slate-600 mb-2" />
            <span>No market signals found matching current criteria.</span>
          </div>
        ) : (
          <div className="divide-y divide-border">
            {signals.map((sig) => {
              const isExpanded = expandedId === sig.signal_id;

              return (
                <div key={sig.signal_id} className="transition-colors hover:bg-surface-elevated/30">
                  {/* Row Summary */}
                  <div
                    onClick={() => toggleExpand(sig.signal_id)}
                    className="flex flex-col sm:flex-row sm:items-center justify-between p-5 cursor-pointer gap-4"
                    role="button"
                    tabIndex={0}
                  >
                    <div className="flex items-center space-x-4">
                      <div>
                        <div className="flex items-center space-x-2">
                          <span className="font-mono text-base font-bold text-white">{sig.symbol}</span>
                          <span className="font-mono text-xs rounded bg-surface-elevated px-2 py-0.5 text-slate-400 border border-border">
                            {sig.exchange_code}
                          </span>
                          <span className="font-mono text-xs text-primary font-bold">
                            {sig.timeframe.toUpperCase()}
                          </span>
                        </div>
                        <div className="text-xs text-slate-400 mt-1 line-clamp-1">{sig.rationale}</div>
                      </div>
                    </div>

                    <div className="flex items-center space-x-4">
                      {getDirectionBadge(sig.direction)}

                      <div className="text-right text-[11px] font-mono text-slate-500 hidden sm:block">
                        <div>{new Date(sig.generation_timestamp).toISOString().split("T")[0]}</div>
                        <div className="text-[10px] text-amber-400">{sig.data_freshness.toUpperCase()}</div>
                      </div>

                      {isExpanded ? (
                        <ChevronUp className="h-4 w-4 text-slate-400" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-slate-400" />
                      )}
                    </div>
                  </div>

                  {/* Expanded Evidence Drawer */}
                  {isExpanded && (
                    <div className="border-t border-border bg-surface-elevated/50 p-6 space-y-4">
                      <div>
                        <h4 className="text-xs font-mono font-bold text-slate-300 uppercase tracking-wider mb-2">
                          Supporting Evidence Breakdown
                        </h4>
                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                          {sig.evidence_components.map((comp) => (
                            <div key={comp.category} className="rounded border border-border bg-surface p-3">
                              <div className="flex items-center justify-between">
                                <span className="text-xs font-bold text-white">{comp.category}</span>
                                <span
                                  className={`text-[10px] font-mono font-bold px-1.5 py-0.5 rounded ${
                                    comp.score > 0.3
                                      ? "text-emerald-400 bg-emerald-950/60"
                                      : comp.score < -0.3
                                      ? "text-red-400 bg-red-950/60"
                                      : "text-slate-400 bg-slate-800"
                                  }`}
                                >
                                  Score: {comp.score.toFixed(2)}
                                </span>
                              </div>
                              <p className="mt-1 text-[11px] text-slate-300">{comp.assessment}</p>
                              {comp.details && Object.keys(comp.details).length > 0 && (
                                <div className="mt-2 text-[10px] font-mono text-slate-500 border-t border-border/50 pt-1">
                                  {Object.entries(comp.details)
                                    .filter(([k]) => k !== "notes")
                                    .slice(0, 3)
                                    .map(([k, v]) => (
                                      <span key={k} className="mr-2">
                                        {k}: <span className="text-slate-300">{String(v)}</span>
                                      </span>
                                    ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>

                      {/* Invalidation & Risk Bounds */}
                      <div className="rounded border border-border bg-surface p-4 text-xs font-mono space-y-2">
                        <div className="flex items-start space-x-2">
                          <span className="text-amber-400 font-bold flex-shrink-0">INVALIDATION:</span>
                          <span className="text-slate-300">{sig.invalidation_conditions}</span>
                        </div>
                        <div className="flex items-center justify-between text-[11px] text-slate-500 pt-2 border-t border-border">
                          <span>Rule Engine: {sig.rule_version} • Validity: {sig.expiry_bars} bars</span>
                          <span>
                            Risk Model: {sig.risk_assumptions.fee_bps} bps fee •{" "}
                            {sig.risk_assumptions.slippage_bps} bps slippage
                          </span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
