"use client";

import React, { useState, useEffect } from "react";
import { Radio, ShieldCheck, Database, Clock, RefreshCw, CheckCircle2, AlertTriangle, ExternalLink, Info, Loader2 } from "lucide-react";
import { useProvider } from "@/context/ProviderContext";
import { fetchProvidersTelemetry, ProviderTelemetryItem } from "@/lib/api";

export const DataSourceMonitor: React.FC<{ className?: string }> = ({ className = "" }) => {
  const { selectedProvider } = useProvider();
  const [sources, setSources] = useState<ProviderTelemetryItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);

  const loadTelemetry = () => {
    setRefreshing(true);
    fetchProvidersTelemetry()
      .then(setSources)
      .catch((err) => console.error("Telemetry fetch error:", err))
      .finally(() => {
        setLoading(false);
        setRefreshing(false);
      });
  };

  useEffect(() => {
    loadTelemetry();
  }, []);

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
              Live telemetry, licensing classification, authentic ping latency, and active provider routing.
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-3 text-xs">
          <button
            onClick={loadTelemetry}
            disabled={refreshing}
            className="flex items-center space-x-1 rounded border border-border bg-[#070b14] px-2.5 py-1 text-slate-300 hover:text-white transition-colors"
          >
            <RefreshCw className={`h-3 w-3 ${refreshing ? "animate-spin text-primary" : "text-slate-400"}`} />
            <span>Check Telemetry</span>
          </button>
          <span className="rounded bg-[#070b14] border border-border px-2.5 py-1 text-slate-400">
            Active Provider: <strong className="text-primary uppercase">{selectedProvider}</strong>
          </span>
        </div>
      </div>

      {/* Grid of Monitored Data Providers */}
      <div className="p-5 space-y-4">
        {loading ? (
          <div className="flex h-48 flex-col items-center justify-center space-y-2 text-slate-500">
            <Loader2 className="h-6 w-6 animate-spin text-primary" />
            <span className="text-xs">Testing provider reachability and measuring authentic round-trip latency...</span>
          </div>
        ) : (
          sources.map((src) => {
            const isSelected = src.id === selectedProvider;
            const isReachable = src.reachability_status === "REACHABLE";
            const isAuthReq = src.reachability_status === "AUTHENTICATION_REQUIRED";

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

                  {/* Reachability Badge */}
                  <div className="flex items-center space-x-2">
                    <span
                      className={`flex items-center space-x-1.5 text-[11px] font-semibold ${
                        isReachable
                          ? "text-emerald-400"
                          : isAuthReq
                          ? "text-amber-400"
                          : "text-coral"
                      }`}
                    >
                      <span
                        className={`h-2 w-2 rounded-full ${
                          isReachable
                            ? "bg-emerald-400 animate-pulse"
                            : isAuthReq
                            ? "bg-amber-400"
                            : "bg-coral"
                        }`}
                      ></span>
                      <span>{src.connection_status.replace(/_/g, " ")}</span>
                    </span>
                  </div>
                </div>

                {/* Attributes Grid */}
                <div className="mt-3 grid grid-cols-1 md:grid-cols-4 gap-3 text-xs border-t border-border/50 pt-3 text-slate-400">
                  <div>
                    <span className="text-[10px] uppercase text-slate-500 block">Round-Trip Latency</span>
                    <span className="text-slate-200 text-[11px] font-mono">
                      {src.latency_ms !== null && src.latency_ms !== undefined
                        ? `${src.latency_ms.toFixed(1)} ms`
                        : "N/A (Offline/Auth Req)"}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase text-slate-500 block">Licensing Stance</span>
                    <span className="text-primary text-[11px] font-semibold">{src.licensing_class}</span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase text-slate-500 block">Rate Quota / Limits</span>
                    <span className="text-slate-200 text-[11px]">{src.rate_limits}</span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase text-slate-500 block">Last Reachability Ping</span>
                    <span className="text-slate-200 text-[11px] font-mono">
                      {new Date(src.last_checked_utc).toLocaleTimeString("en-US", { hour12: false })} UTC
                    </span>
                  </div>
                </div>

                {/* Notes and Security Status */}
                <div className="mt-2.5 flex items-center justify-between text-[11px] text-slate-500 pt-1">
                  <span>{src.notes}</span>
                  <span className="text-slate-400">Status: {src.reachability_status}</span>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Licensing Disclaimer Footer */}
      <div className="border-t border-border bg-[#070b14] px-5 py-3 text-[11px] text-slate-400 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <Info className="h-4 w-4 text-primary shrink-0" />
          <span>
            API keys and private broker tokens remain securely stored on the backend. No credentials exposed to client-side code.
          </span>
        </div>
        <span className="text-slate-500 uppercase tracking-wider">Mission 13.1 Truth Enforced</span>
      </div>
    </div>
  );
};
