"use client";

import React, { useEffect, useState } from "react";
import { Database, Clock, ExternalLink } from "lucide-react";
import { fetchHealth, HealthResponse } from "@/lib/api";
import { ProviderSelector } from "@/components/ProviderSelector";
import { MarketStatusBadge } from "@/components/MarketStatusBadge";

export const Header: React.FC = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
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
  }, []);

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-border bg-surface/85 px-6 backdrop-blur-xl">
      {/* Title & Exchange Scope */}
      <div className="flex items-center space-x-3">
        <h1 className="text-sm font-semibold tracking-wide text-white">
          ECHO Intelligence
        </h1>
        <span className="rounded bg-surface-elevated px-2 py-0.5 text-[10px] font-mono font-medium text-slate-400 border border-border">
          INDIAN & GLOBAL EQUITIES
        </span>
      </div>

      {/* Reusable Terminal Header Controls */}
      <div className="flex items-center space-x-3">
        {/* Indian Market Session Indicator */}
        <MarketStatusBadge />

        {/* Persistent Provider Selector with 3 Facts & Feedback */}
        <ProviderSelector />

        {/* Database Connectivity Status */}
        <div
          className="flex items-center space-x-1.5 text-xs font-mono bg-surface-elevated/70 px-2.5 py-1.5 rounded-lg border border-border"
          title={health?.database_connected ? "PostgreSQL 16 connection verified" : "Database connection pending"}
        >
          <Database
            className={`h-3.5 w-3.5 ${
              health?.database_connected ? "text-emerald-400" : "text-amber-400"
            }`}
          />
          <span className={health?.database_connected ? "text-emerald-400" : "text-amber-400"}>
            {health?.database_connected ? "PG: OK" : "PG: DOWN"}
          </span>
        </div>

        {/* Normalized UTC Clock */}
        <div className="flex items-center space-x-1.5 text-xs font-mono text-slate-400 bg-surface-elevated/70 px-2.5 py-1.5 rounded-lg border border-border tabular-nums hidden sm:flex">
          <Clock className="h-3.5 w-3.5 text-primary" />
          <span>{currentTime || "UTC"}</span>
        </div>

        {/* Swagger Docs Link */}
        <a
          href="http://localhost:8000/api/v1/docs"
          target="_blank"
          rel="noreferrer"
          className="flex items-center space-x-1 text-xs text-slate-400 hover:text-primary transition-colors font-mono px-2 py-1.5 rounded hover:bg-surface-elevated"
          title="Interactive API Swagger Documentation"
        >
          <span>DOCS</span>
          <ExternalLink className="h-3 w-3" />
        </a>
      </div>
    </header>
  );
};
