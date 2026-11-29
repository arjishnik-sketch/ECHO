"use client";

import React, { useState, useEffect } from "react";
import { Radio, ShieldCheck, Database, Clock, RefreshCw, CheckCircle2, AlertTriangle, ExternalLink, Info, Loader2, ShieldAlert } from "lucide-react";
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
              Multi-dimensional telemetry: configuration, authentication, reachability, payload validity, and verified licensing.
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
            const isAuthOk = src.authentication_status === "AUTHENTICATED" || src.authentication_status === "NOT_APPLICABLE";
            const isAuthReq = src.authentication_status === "AUTH_REQUIRED" || src.authentication_status === "CONFIGURED_NOT_VERIFIED";
            const isDemo = src.authentication_status === "DEMO_ONLY";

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

                  {/* Multi-Dimensional Operational Badges */}
                  <div className="flex flex-wrap items-center gap-2">
                    {/* Reachability */}
                    <span
                      className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[10px] font-semibold border ${
                        isReachable
                          ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                          : "bg-coral/10 text-coral border-coral/30"
                      }`}
                    >
                      <span className={`h-1.5 w-1.5 rounded-full ${isReachable ? "bg-emerald-400" : "bg-coral"}`}></span>
                      <span>REACHABLE: {isReachable ? "YES" : "NO"}</span>
                    </span>

                    {/* Authentication */}
                    <span
                      className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[10px] font-semibold border ${
                        isAuthOk
                          ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                          : isDemo
                          ? "bg-sky-500/10 text-sky-400 border-sky-500/30"
                          : "bg-amber-500/10 text-amber-400 border-amber-500/30"
                      }`}
                    >
                      <span>AUTH: {src.authentication_status.replace(/_/g, " ")}</span>
                    </span>

                    {/* Payload Validity */}
                    <span
                      className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[10px] font-semibold border ${
                        src.payload_validity === "VALID"
                          ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                          : src.payload_validity === "UNCHECKED"
                          ? "bg-slate-500/10 text-slate-400 border-slate-500/30"
                          : "bg-coral/10 text-coral border-coral/30"
                      }`}
                    >
                      <span>PAYLOAD: {src.payload_validity}</span>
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
                        : "N/A (Offline/Auth Barrier)"}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase text-slate-500 block">Licensing Stance</span>
                    <span className="text-amber-300 text-[11px] font-semibold flex items-center space-x-1">
                      <span>{src.licensing_status}</span>
                      <span className="text-slate-500 font-normal">({src.licensing_class})</span>
                    </span>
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
                  <span className="text-slate-400">Availability: {src.data_availability}</span>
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
            API keys remain securely stored in backend environment configuration. Accessibility does not constitute commercial redistribution license.
          </span>
        </div>
        <span className="text-slate-500 uppercase tracking-wider">Mission 13.2 Truth Enforced</span>
      </div>
    </div>
  );
};
