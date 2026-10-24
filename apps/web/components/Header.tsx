"use client";

import React, { useEffect, useState } from "react";
import { Database, Clock, Server, ExternalLink, Activity } from "lucide-react";
import { fetchHealth, fetchStreamingStatus, HealthResponse, StreamingStatusResponse } from "@/lib/api";

export const Header: React.FC = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [streamStatus, setStreamStatus] = useState<StreamingStatusResponse | null>(null);
  const [currentTime, setCurrentTime] = useState<string>("");

  useEffect(() => {
    const updateClock = () => {
      const now = new Date();
      setCurrentTime(now.toUTCString().replace("GMT", "UTC"));
    };
    updateClock();
    const interval = setInterval(updateClock, 1000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch((err) => console.error("Header health check failed:", err));

    fetchStreamingStatus()
      .then(setStreamStatus)
      .catch((err) => console.debug("Streaming status fetch:", err));
  }, []);

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-border bg-surface/80 px-8 backdrop-blur-md">
      {/* Title */}
      <div className="flex items-center space-x-3">
        <h1 className="text-sm font-semibold tracking-wide text-slate-200">
          Cross-Market Historical Observation
        </h1>
        <span className="rounded bg-surface-elevated px-2 py-0.5 text-[11px] font-mono text-slate-400 border border-border">
          INDIAN & GLOBAL EQUITIES
        </span>
      </div>

      {/* Status Indicators */}
      <div className="flex items-center space-x-4">
        {/* UTC Clock */}
        <div className="flex items-center space-x-2 text-xs font-mono text-slate-400 bg-surface-elevated/70 px-3 py-1.5 rounded border border-border">
          <Clock className="h-3.5 w-3.5 text-primary" />
          <span>{currentTime || "Synchronizing..."}</span>
        </div>

        {/* Database Status */}
        <div className="flex items-center space-x-2 text-xs font-mono bg-surface-elevated/70 px-3 py-1.5 rounded border border-border">
          <Database className={`h-3.5 w-3.5 ${health?.database_connected ? "text-emerald-400" : "text-amber-400"}`} />
          <span className={health?.database_connected ? "text-emerald-400" : "text-amber-400"}>
            {health?.database_connected ? "PG: CONNECTED" : "PG: PENDING"}
          </span>
        </div>

        {/* Data Provider Pill */}
        <div className="flex items-center space-x-2 text-xs font-mono bg-surface-elevated/70 px-3 py-1.5 rounded border border-border">
          <Server className="h-3.5 w-3.5 text-primary" />
          <span className="text-slate-300">PROVIDER:</span>
          <span className={health?.active_provider === "yfinance" ? "text-amber-300" : "text-emerald-400"}>
            {health?.active_provider ? health.active_provider.toUpperCase() : "YFINANCE"}{" "}
            {health?.active_provider === "yfinance" ? "(DELAYED 15M)" : "(QUALIFIED SPIKE)"}
          </span>
        </div>

        {/* Live Stream Status Pill */}
        <div className="flex items-center space-x-2 text-xs font-mono bg-surface-elevated/70 px-3 py-1.5 rounded border border-border">
          <Activity
            className={`h-3.5 w-3.5 ${
              streamStatus?.state === "CONNECTED"
                ? "text-emerald-400 animate-pulse"
                : streamStatus?.state === "DEGRADED"
                ? "text-amber-400"
                : "text-slate-500"
            }`}
          />
          <span className="text-slate-400">FEED:</span>
          <span
            className={
              streamStatus?.state === "CONNECTED"
                ? "text-emerald-400 font-semibold"
                : streamStatus?.state === "DEGRADED"
                ? "text-amber-400"
                : streamStatus?.state === "UNAVAILABLE"
                ? "text-slate-400"
                : "text-slate-500"
            }
          >
            {streamStatus?.state === "CONNECTED"
              ? "LIVE"
              : streamStatus?.state === "DEGRADED"
              ? "DEGRADED"
              : streamStatus?.state === "UNAVAILABLE"
              ? "STREAM: UNAVAILABLE"
              : "DISCONNECTED"}
          </span>
        </div>

        {/* Swagger Docs Link */}
        <a
          href="http://localhost:8000/api/v1/docs"
          target="_blank"
          rel="noreferrer"
          className="flex items-center space-x-1.5 text-xs text-slate-400 hover:text-primary transition-colors font-mono"
        >
          <span>API DOCS</span>
          <ExternalLink className="h-3 w-3" />
        </a>
      </div>
    </header>
  );
};
