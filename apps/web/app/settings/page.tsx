"use client";

import React, { useEffect, useState } from "react";
import { Server, Database, Shield, ExternalLink, RefreshCw, CheckCircle2, AlertTriangle } from "lucide-react";
import { fetchHealth, HealthResponse } from "@/lib/api";

export default function SettingsPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);

  const checkStatus = () => {
    setRefreshing(true);
    fetchHealth()
      .then(setHealth)
      .catch((err) => console.error(err))
      .finally(() => {
        setRefreshing(false);
        setLoading(false);
      });
  };

  useEffect(() => {
    checkStatus();
  }, []);

  return (
    <div className="space-y-8 max-w-4xl">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          System Configuration & Diagnostics
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Environment parameters, operational database health, data provider contracts, and regulatory constraints.
        </p>
      </div>

      {/* Diagnostics Card */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-6">
        <div className="flex items-center justify-between border-b border-border pb-4">
          <div className="flex items-center space-x-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <Server className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Live System Diagnostics</h2>
              <p className="text-xs text-slate-400">Real-time connectivity and health telemetry</p>
            </div>
          </div>
          <button
            onClick={checkStatus}
            disabled={refreshing}
            className="flex items-center space-x-1.5 rounded-lg border border-border bg-surface-elevated px-3 py-1.5 text-xs font-mono text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin text-primary" : ""}`} />
            <span>Refresh Health</span>
          </button>
        </div>

        {/* Diagnostics Table */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs font-mono">
          <div className="rounded border border-border bg-surface-elevated/40 p-4 space-y-1">
            <span className="text-slate-500">BACKEND SERVICE STATUS</span>
            <div className="flex items-center space-x-2 text-sm font-bold text-emerald-400">
              <CheckCircle2 className="h-4 w-4" />
              <span>{health?.status.toUpperCase() || "CONNECTING..."}</span>
            </div>
          </div>

          <div className="rounded border border-border bg-surface-elevated/40 p-4 space-y-1">
            <span className="text-slate-500">POSTGRESQL DATABASE</span>
            <div className="flex items-center space-x-2 text-sm font-bold text-emerald-400">
              <Database className="h-4 w-4" />
              <span>{health?.database_connected ? "CONNECTED (5432)" : "OFFLINE"}</span>
            </div>
          </div>

          <div className="rounded border border-border bg-surface-elevated/40 p-4 space-y-1">
            <span className="text-slate-500">ACTIVE DATA PROVIDER</span>
            <div className="flex items-center space-x-2 text-sm font-bold text-amber-300">
              <Server className="h-4 w-4" />
              <span>{health?.active_provider.toUpperCase() || "YFINANCE"} (OPERATIONAL)</span>
            </div>
          </div>

          <div className="rounded border border-border bg-surface-elevated/40 p-4 space-y-1">
            <span className="text-slate-500">ACTIVE ENVIRONMENT</span>
            <div className="flex items-center space-x-2 text-sm font-bold text-white">
              <span>{health?.environment.toUpperCase() || "DEVELOPMENT"} (v{health?.version || "0.1.0"})</span>
            </div>
          </div>
        </div>
      </div>

      {/* Provider Policy Card */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
        <h2 className="text-base font-bold text-white flex items-center space-x-2">
          <Shield className="h-5 w-5 text-amber-400" />
          <span>Data Provider Terms & Permitted Usage Policy</span>
        </h2>
        <div className="space-y-3 text-xs leading-relaxed text-slate-400">
          <p>
            <strong className="text-slate-200">Personal Research Notice:</strong> The active market data feed
            utilizes Yahoo Finance API bindings. Under Yahoo Finance terms of service, data is provided solely for
            personal, non-commercial analytical research and prototyping. Redistribution, commercial hosting, or
            unlicensed enterprise consumption is strictly prohibited.
          </p>
          <p>
            <strong className="text-slate-200">Latency & Delay Protocol:</strong> All price quotes and intraday
            candlesticks delivered by this provider incorporate a mandatory 15-minute dissemination delay imposed
            by global exchanges (NSE, BSE, NASDAQ, NYSE). ECHO explicitly marks all incoming candles with
            <code className="mx-1 rounded bg-surface-elevated px-1.5 py-0.5 text-amber-300 font-mono">delayed_15m</code>
            and refuses to represent delayed feeds as live market data.
          </p>
        </div>
      </div>

      {/* API Reference */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
        <h2 className="text-base font-bold text-white">External Documentation & Endpoints</h2>
        <div className="flex flex-wrap gap-4">
          <a
            href="http://localhost:8000/api/v1/docs"
            target="_blank"
            rel="noreferrer"
            className="flex items-center space-x-2 rounded-lg border border-border bg-surface-elevated px-4 py-2.5 text-xs font-mono text-primary hover:bg-slate-800 transition-colors"
          >
            <span>Interactive OpenAPI (Swagger)</span>
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
          <a
            href="http://localhost:8000/api/v1/redoc"
            target="_blank"
            rel="noreferrer"
            className="flex items-center space-x-2 rounded-lg border border-border bg-surface-elevated px-4 py-2.5 text-xs font-mono text-primary hover:bg-slate-800 transition-colors"
          >
            <span>ReDoc Documentation</span>
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>
    </div>
  );
}
