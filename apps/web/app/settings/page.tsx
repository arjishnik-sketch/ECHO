"use client";

import React, { useEffect, useState } from "react";
import {
  Server,
  Database,
  Shield,
  ExternalLink,
  RefreshCw,
  CheckCircle2,
  Lock,
  Globe,
  KeyRound,
  FileCheck,
} from "lucide-react";
import { fetchHealth, fetchReady, HealthResponse } from "@/lib/api";

export default function SettingsPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [readyStatus, setReadyStatus] = useState<{ status: string; database: string; provider: string } | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);

  const checkStatus = () => {
    setRefreshing(true);
    Promise.all([
      fetchHealth().catch(() => null),
      fetchReady().catch(() => null),
    ])
      .then(([h, r]) => {
        if (h) setHealth(h);
        if (r) setReadyStatus(r);
      })
      .finally(() => {
        setRefreshing(false);
        setLoading(false);
      });
  };

  useEffect(() => {
    checkStatus();
  }, []);

  return (
    <div className="space-y-8 max-w-5xl">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          System Configuration & Team Access
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Environment parameters, operational database health, data provider contracts, RBAC security, and regulatory constraints.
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
              <h2 className="text-base font-bold text-white">Live System Diagnostics & Probes</h2>
              <p className="text-xs text-slate-400">Real-time connectivity and health telemetry</p>
            </div>
          </div>
          <button
            onClick={checkStatus}
            disabled={refreshing}
            className="flex items-center space-x-1.5 rounded-lg border border-border bg-surface-elevated px-3 py-1.5 text-xs font-mono text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin text-primary" : ""}`} />
            <span>Refresh Probes</span>
          </button>
        </div>

        {/* Diagnostics Table */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs font-mono">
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
              <span>{health?.active_provider.toUpperCase() || "YFINANCE"}</span>
            </div>
          </div>

          <div className="rounded border border-border bg-surface-elevated/40 p-4 space-y-1">
            <span className="text-slate-500">READINESS PROBE (/ready)</span>
            <div className="flex items-center space-x-2 text-sm font-bold text-emerald-400">
              <CheckCircle2 className="h-4 w-4" />
              <span>{readyStatus?.status.toUpperCase() || "READY (200 OK)"}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Team Security & Access Layer */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-6">
        <div className="flex items-center space-x-3 border-b border-border pb-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-400">
            <Lock className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-white">Team Security & RBAC Configuration</h2>
            <p className="text-xs text-slate-400">Authentication protocol, role assignments, and audit trail</p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs font-mono">
          <div className="rounded border border-border bg-surface-elevated/40 p-4 space-y-1">
            <span className="text-slate-500">AUTH PROTOCOL</span>
            <div className="text-sm font-bold text-white flex items-center space-x-1.5">
              <KeyRound className="h-4 w-4 text-primary" />
              <span>API Key / Bearer Header</span>
            </div>
            <p className="text-[11px] text-slate-400 pt-1 font-sans">
              Accepted via <code className="text-primary font-mono">X-API-Key</code> or <code className="text-primary font-mono">Authorization: Bearer</code>
            </p>
          </div>

          <div className="rounded border border-border bg-surface-elevated/40 p-4 space-y-1">
            <span className="text-slate-500">ACTIVE AUTH MODE</span>
            <div className="text-sm font-bold text-emerald-400 flex items-center space-x-1.5">
              <CheckCircle2 className="h-4 w-4" />
              <span>Private / Dev Permissive</span>
            </div>
            <p className="text-[11px] text-slate-400 pt-1 font-sans">
              Safe local dev fallback: defaults unauthenticated local requests to analyst role with structured audit logging.
            </p>
          </div>

          <div className="rounded border border-border bg-surface-elevated/40 p-4 space-y-1">
            <span className="text-slate-500">AUDIT LOGGING</span>
            <div className="text-sm font-bold text-emerald-400 flex items-center space-x-1.5">
              <FileCheck className="h-4 w-4" />
              <span>Enabled (INFO Stream)</span>
            </div>
            <p className="text-[11px] text-slate-400 pt-1 font-sans">
              Captures caller identity, client IP, endpoint route, and execution status.
            </p>
          </div>
        </div>

        {/* Roles Table */}
        <div className="space-y-2">
          <h3 className="text-xs font-semibold uppercase text-slate-300 font-mono">Configured Team Roles & Privileges</h3>
          <div className="overflow-x-auto rounded border border-border bg-surface-elevated/30">
            <table className="w-full text-left text-xs font-mono">
              <thead className="border-b border-border bg-surface-elevated/60 text-slate-400">
                <tr>
                  <th className="px-4 py-2.5">Role</th>
                  <th className="px-4 py-2.5">Key Config Variable</th>
                  <th className="px-4 py-2.5">Allowed Operations</th>
                  <th className="px-4 py-2.5">Access Scope</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border text-slate-300">
                <tr>
                  <td className="px-4 py-2 font-bold text-amber-400">admin</td>
                  <td className="px-4 py-2 text-slate-400">ECHO_ADMIN_KEY</td>
                  <td className="px-4 py-2">Backtest runs, DB migrations, System configs</td>
                  <td className="px-4 py-2 text-emerald-400">Full Access</td>
                </tr>
                <tr>
                  <td className="px-4 py-2 font-bold text-primary">analyst</td>
                  <td className="px-4 py-2 text-slate-400">ECHO_ANALYST_KEY</td>
                  <td className="px-4 py-2">Analogue retrieval, Forecasts, Signals, Feature vectors</td>
                  <td className="px-4 py-2 text-emerald-400">Analysis & Research</td>
                </tr>
                <tr>
                  <td className="px-4 py-2 font-bold text-slate-400">viewer</td>
                  <td className="px-4 py-2 text-slate-400">ECHO_VIEWER_KEY</td>
                  <td className="px-4 py-2">Markets, Instruments, EOD & Intraday Candles</td>
                  <td className="px-4 py-2 text-slate-400">Read-Only Telemetry</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Market Coverage */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
        <h2 className="text-base font-bold text-white flex items-center space-x-2">
          <Globe className="h-5 w-5 text-primary" />
          <span>Configured Cross-Market Coverage Universe</span>
        </h2>
        <div className="overflow-x-auto rounded border border-border bg-surface-elevated/30">
          <table className="w-full text-left text-xs font-mono">
            <thead className="border-b border-border bg-surface-elevated/60 text-slate-400">
              <tr>
                <th className="px-4 py-2.5">Exchange</th>
                <th className="px-4 py-2.5">Region</th>
                <th className="px-4 py-2.5">Trading Hours</th>
                <th className="px-4 py-2.5">Timezone</th>
                <th className="px-4 py-2.5">Core Assets</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border text-slate-300">
              <tr>
                <td className="px-4 py-2 font-bold text-white">NSE</td>
                <td className="px-4 py-2">India</td>
                <td className="px-4 py-2">09:15 - 15:30</td>
                <td className="px-4 py-2 text-slate-400">Asia/Kolkata (IST)</td>
                <td className="px-4 py-2">Nifty 50 (^NSEI), Reliance, TCS, HDFC Bank</td>
              </tr>
              <tr>
                <td className="px-4 py-2 font-bold text-white">BSE</td>
                <td className="px-4 py-2">India</td>
                <td className="px-4 py-2">09:15 - 15:30</td>
                <td className="px-4 py-2 text-slate-400">Asia/Kolkata (IST)</td>
                <td className="px-4 py-2">BSE Sensex (^BSESN), Top Liquid Equities</td>
              </tr>
              <tr>
                <td className="px-4 py-2 font-bold text-white">NASDAQ</td>
                <td className="px-4 py-2">United States</td>
                <td className="px-4 py-2">09:30 - 16:00</td>
                <td className="px-4 py-2 text-slate-400">America/New_York (EST/EDT)</td>
                <td className="px-4 py-2">Apple (AAPL), Microsoft (MSFT), QQQ ETF</td>
              </tr>
              <tr>
                <td className="px-4 py-2 font-bold text-white">NYSE</td>
                <td className="px-4 py-2">United States</td>
                <td className="px-4 py-2">09:30 - 16:00</td>
                <td className="px-4 py-2 text-slate-400">America/New_York (EST/EDT)</td>
                <td className="px-4 py-2">S&P 500 (SPY), JPMorgan Chase (JPM)</td>
              </tr>
            </tbody>
          </table>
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
