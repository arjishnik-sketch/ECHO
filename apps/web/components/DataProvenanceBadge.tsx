"use client";

import React from "react";
import { Server, Clock, AlertTriangle, ShieldCheck } from "lucide-react";

interface DataProvenanceBadgeProps {
  provider?: string;
  providerName?: string;
  feedStatus: "REAL_TIME" | "DELAYED" | "HISTORICAL" | "STALE" | "UNAVAILABLE" | string;
  sourceTimestamp?: string | null;
  sourceTime?: string | null;
  latencyMs?: number | null;
  label?: string;
  className?: string;
  showExplanation?: boolean;
}

export const DataProvenanceBadge: React.FC<DataProvenanceBadgeProps> = ({
  provider,
  providerName,
  feedStatus,
  sourceTimestamp,
  sourceTime,
  latencyMs,
  label,
  className = "",
  showExplanation = false,
}) => {
  const actualProvider = provider || providerName || "Yahoo Finance";
  const actualSourceTimestamp = sourceTimestamp || sourceTime;
  const normalizedStatus = (
    feedStatus === "REALTIME" ? "REAL_TIME" :
    feedStatus === "DELAYED_15M" ? "DELAYED" :
    feedStatus
  ) as "REAL_TIME" | "DELAYED" | "HISTORICAL" | "STALE" | "UNAVAILABLE";

  const isRealtime = normalizedStatus === "REAL_TIME";
  const isDelayed = normalizedStatus === "DELAYED";

  const statusColors = {
    REAL_TIME: "border-teal/50 bg-teal-glow text-teal",
    DELAYED: "border-amber-800/50 bg-amber-950/40 text-amber-300",
    HISTORICAL: "border-border bg-surface-elevated text-slate-300",
    STALE: "border-orange-800/50 bg-orange-950/40 text-orange-400",
    UNAVAILABLE: "border-border bg-surface-elevated text-slate-500",
  }[normalizedStatus] || "border-border bg-surface-elevated text-slate-400";

  const sourceTimeStr = actualSourceTimestamp
    ? new Date(actualSourceTimestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
    : null;

  return (
    <div className={`inline-flex flex-col space-y-1 font-mono text-xs ${className}`}>
      <div className={`inline-flex items-center space-x-2 rounded border px-2.5 py-1 ${statusColors}`}>
        <Server className="h-3.5 w-3.5 shrink-0" />
        {label && <span className="text-[10px] text-slate-400 uppercase font-semibold">{label}:</span>}
        <span className="font-bold uppercase tracking-wider">{actualProvider}</span>
        <span>•</span>
        <span className="font-semibold">{normalizedStatus}</span>
        {sourceTimeStr && (
          <>
            <span>•</span>
            <span className="text-[10px] tabular-nums text-slate-400">{sourceTimeStr}</span>
          </>
        )}
        {latencyMs !== undefined && latencyMs !== null && (
          <span className="text-[10px] tabular-nums text-slate-500 hidden sm:inline">
            ({latencyMs}ms)
          </span>
        )}
      </div>

      {showExplanation && isDelayed && (
        <span className="text-[10px] text-amber-400/80 font-sans">
          Exchange data delayed 15 minutes by provider policy for non-professional analytical research.
        </span>
      )}
    </div>
  );
};
