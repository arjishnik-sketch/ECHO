"use client";

import React, { useEffect, useState } from "react";
import { Zap, TrendingUp, TrendingDown, Clock, ShieldCheck, ArrowRight } from "lucide-react";
import { fetchSignals, SignalPayload, SignalListResponse } from "@/lib/api";
import { formatTimeAgo, formatPercentage } from "@/lib/formatters";

interface SignalStreamPanelProps {
  onSelectSymbol?: (symbol: string) => void;
  className?: string;
}

export const SignalStreamPanel: React.FC<SignalStreamPanelProps> = ({
  onSelectSymbol,
  className = "",
}) => {
  const [signals, setSignals] = useState<SignalPayload[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchSignals()
      .then((res) => {
        if (res && res.items) {
          setSignals(res.items.slice(0, 8));
        }
      })
      .catch((err) => console.error("SignalStream fetch error:", err))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className={`flex flex-col border border-border bg-surface rounded-lg overflow-hidden ${className}`}>
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border px-3 py-2 bg-surface-elevated">
        <div className="flex items-center space-x-2">
          <Zap className="h-4 w-4 text-amber-400" />
          <span className="text-xs font-mono font-bold tracking-wider text-white uppercase">
            Active Intelligence Signals
          </span>
          <span className="rounded bg-surface px-1.5 py-0.2 text-[10px] font-mono text-slate-400">
            {signals.length}
          </span>
        </div>
        <span className="text-[10px] text-slate-500 font-mono">DETERMINISTIC & PROBABILISTIC</span>
      </div>

      {/* Signals Feed */}
      <div className="flex-1 overflow-y-auto divide-y divide-[#111827] scrollbar-thin">
        {loading ? (
          <div className="p-6 text-center text-xs font-mono text-slate-500 animate-pulse">
            Connecting to signal synthesis engine...
          </div>
        ) : signals.length === 0 ? (
          <div className="p-6 text-center text-xs font-mono text-slate-500">
            No active signals synthesized in current window
          </div>
        ) : (
          signals.map((sig, idx) => {
            const isBull = sig.direction?.toUpperCase() === "BULLISH";
            const isBear = sig.direction?.toUpperCase() === "BEARISH";
            return (
              <div
                key={sig.signal_id || idx}
                onClick={() => onSelectSymbol?.(sig.symbol)}
                className="p-3 hover:bg-surface-elevated/80 transition-colors cursor-pointer group"
              >
                <div className="flex items-center justify-between text-xs font-mono">
                  <div className="flex items-center space-x-2">
                    <span className="font-bold text-white group-hover:text-primary transition-colors">
                      {sig.symbol}
                    </span>
                    <span className="rounded bg-surface-elevated px-1 text-[9px] text-slate-400 border border-border">
                      {sig.timeframe || "1d"}
                    </span>
                    <span
                      className={`inline-flex items-center space-x-1 px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                        isBull
                          ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                          : isBear
                          ? "bg-coral/10 text-coral border border-coral/30"
                          : "bg-slate-500/10 text-slate-400 border border-slate-500/30"
                      }`}
                    >
                      {isBull ? (
                        <TrendingUp className="h-3 w-3" />
                      ) : isBear ? (
                        <TrendingDown className="h-3 w-3" />
                      ) : null}
                      <span>{sig.direction?.toUpperCase()}</span>
                    </span>
                  </div>

                  <div className="flex items-center space-x-2 text-[10px] text-slate-500">
                    <Clock className="h-3 w-3" />
                    <span>{formatTimeAgo(sig.generation_timestamp)}</span>
                  </div>
                </div>

                <div className="mt-1.5 flex items-center justify-between text-[11px] font-mono">
                  <div className="flex items-center space-x-3 text-slate-400">
                    <span>
                      Evidence:{" "}
                      <span className="text-slate-200 font-bold tabular-nums">
                        {sig.evidence_components ? `${sig.evidence_components.length} factors` : "1.00"}
                      </span>
                    </span>
                    <span>
                      Rule:{" "}
                      <span className="text-slate-200 font-bold">
                        {sig.rule_version || "v1.0"}
                      </span>
                    </span>
                  </div>

                  <span className="text-primary opacity-0 group-hover:opacity-100 transition-opacity flex items-center text-[10px]">
                    Inspect <ArrowRight className="h-3 w-3 ml-0.5" />
                  </span>
                </div>

                {sig.rationale && (
                  <p className="mt-1 text-[11px] text-slate-400 line-clamp-1 font-sans">
                    {sig.rationale}
                  </p>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
