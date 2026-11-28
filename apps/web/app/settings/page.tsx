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
  AlertTriangle,
  Radio,
  Sliders,
  Check,
  AlertCircle,
  Terminal,
  Activity,
  Layers,
} from "lucide-react";
import {
  fetchHealth,
  fetchReady,
  fetchProviderQualification,
  HealthResponse,
  ProviderQualificationSummary,
} from "@/lib/api";
import { useProvider } from "@/context/ProviderContext";
import { DataProvenanceBadge } from "@/components/DataProvenanceBadge";
import { DataSourceMonitor } from "@/components/DataSourceMonitor";

export default function SettingsPage() {
  const {
    selectedProvider,
    activeProvider,
    feedStatus,
    isSwitching,
    switchProvider,
  } = useProvider();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [readyStatus, setReadyStatus] = useState<{ status: string; database: string; provider: string } | null>(null);
  const [qualSummary, setQualSummary] = useState<ProviderQualificationSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);

  const checkStatus = () => {
    setRefreshing(true);
    Promise.all([
      fetchHealth().catch(() => null),
      fetchReady().catch(() => null),
      fetchProviderQualification().catch(() => null),
    ])
      .then(([h, r, q]) => {
        if (h) setHealth(h);
        if (r) setReadyStatus(r);
        if (q) setQualSummary(q);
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
              <span>{activeProvider?.name.toUpperCase() || health?.active_provider.toUpperCase() || "YFINANCE"}</span>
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

      {/* Mission 13 Data Sources & Feeds Monitor */}
      <DataSourceMonitor />

      {/* Provider Switcher & Runtime Routing (Phase 5) */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-6">
        <div className="flex items-center justify-between border-b border-border pb-4">
          <div className="flex items-center space-x-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-teal-500/10 text-teal-400">
              <Sliders className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Market Data Provider Switcher & Runtime Routing</h2>
              <p className="text-xs text-slate-400">Authoritative backend feed controls with persistent client preference routing</p>
            </div>
          </div>
          <div className="flex items-center space-x-2">
            <DataProvenanceBadge
              providerName={activeProvider?.name || "Yahoo Finance"}
              feedStatus={feedStatus}
              label="Authoritative"
            />
          </div>
        </div>

        {/* 3-Fact Semantic Status Overview */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs font-mono">
          <div className="rounded border border-border bg-surface-elevated/30 p-3.5 space-y-1">
            <span className="text-slate-500">1. SELECTED PROVIDER (CLIENT)</span>
            <div className="text-sm font-bold text-white flex items-center space-x-2">
              <span className="capitalize">{selectedProvider}</span>
              <span className="text-[10px] text-slate-400 font-normal">(localStorage)</span>
            </div>
            <p className="text-[11px] text-slate-400 font-sans">
              Active terminal UI view preference for charts, indicators, and queries.
            </p>
          </div>

          <div className="rounded border border-border bg-surface-elevated/30 p-3.5 space-y-1">
            <span className="text-slate-500">2. ACTIVE PROVIDER (BACKEND)</span>
            <div className="text-sm font-bold text-sky-400 flex items-center space-x-2">
              <span>{activeProvider?.name || "Yahoo Finance"}</span>
              <span className="text-[10px] text-slate-400 font-normal">[{activeProvider?.code}]</span>
            </div>
            <p className="text-[11px] text-slate-400 font-sans">
              Authoritative backend provider handling live data pipeline and stream bindings.
            </p>
          </div>

          <div className="rounded border border-border bg-surface-elevated/30 p-3.5 space-y-1">
            <span className="text-slate-500">3. VERIFIED FEED MODE</span>
            <div className="text-sm font-bold flex items-center space-x-2">
              <span className={feedStatus === "REAL_TIME" ? "text-emerald-400" : "text-amber-400"}>
                {feedStatus}
              </span>
              <span className="text-[10px] text-slate-400 font-normal">
                {feedStatus === "REAL_TIME" ? "(Zero Delay)" : "(15m Exchange Delay)"}
              </span>
            </div>
            <p className="text-[11px] text-slate-400 font-sans">
              Timeliness level verified by provider handshake and streaming telemetry.
            </p>
          </div>
        </div>

        {/* Provider Selection Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* Yahoo Finance Card */}
          <div
            className={`rounded-xl border p-5 transition-all space-y-4 ${
              selectedProvider === "yfinance"
                ? "border-sky-500/60 bg-sky-950/10 ring-1 ring-sky-500/40"
                : "border-border bg-surface-elevated/30 hover:border-slate-700"
            }`}
          >
            <div className="flex items-start justify-between">
              <div>
                <div className="flex items-center space-x-2">
                  <h3 className="font-bold text-white text-base">Yahoo Finance</h3>
                  <span className="rounded bg-amber-950/80 px-2 py-0.5 text-[10px] font-mono font-bold text-amber-300 border border-amber-800/60">
                    DELAYED (15M)
                  </span>
                </div>
                <p className="text-xs text-slate-400 mt-1">
                  Global historical and research baseline adapter.
                </p>
              </div>
              {selectedProvider === "yfinance" && (
                <span className="flex items-center space-x-1 text-sky-400 text-xs font-mono font-bold">
                  <Check className="h-4 w-4" />
                  <span>ACTIVE</span>
                </span>
              )}
            </div>

            <div className="space-y-1.5 text-xs font-mono text-slate-300">
              <div className="flex justify-between border-b border-border/50 pb-1">
                <span className="text-slate-500">Market Coverage:</span>
                <span className="text-white">NSE, BSE, NASDAQ, NYSE</span>
              </div>
              <div className="flex justify-between border-b border-border/50 pb-1">
                <span className="text-slate-500">Historical Candles:</span>
                <span className="text-emerald-400">Daily, Weekly, Monthly (Complete)</span>
              </div>
              <div className="flex justify-between border-b border-border/50 pb-1">
                <span className="text-slate-500">Credentials:</span>
                <span className="text-emerald-400">None required (Free Public API)</span>
              </div>
              <div className="flex justify-between pb-1">
                <span className="text-slate-500">Live Streaming:</span>
                <span className="text-slate-400">Simulated / Polled only</span>
              </div>
            </div>

            <button
              onClick={() => switchProvider("yfinance")}
              disabled={isSwitching || selectedProvider === "yfinance"}
              className={`w-full py-2 px-3 rounded-lg text-xs font-mono font-semibold transition-all ${
                selectedProvider === "yfinance"
                  ? "bg-slate-800 text-slate-400 cursor-default"
                  : "bg-sky-600 hover:bg-sky-500 text-white shadow"
              }`}
            >
              {selectedProvider === "yfinance" ? "Currently Selected" : "Switch to Yahoo Finance"}
            </button>
          </div>

          {/* Samco Trade API Card */}
          <div
            className={`rounded-xl border p-5 transition-all space-y-4 ${
              selectedProvider === "samco"
                ? "border-teal-500/60 bg-teal-950/10 ring-1 ring-teal-500/40"
                : "border-border bg-surface-elevated/30 hover:border-slate-700"
            }`}
          >
            <div className="flex items-start justify-between">
              <div>
                <div className="flex items-center space-x-2">
                  <h3 className="font-bold text-white text-base">Samco Trade API</h3>
                  <span
                    className={`rounded px-2 py-0.5 text-[10px] font-mono font-bold border ${
                      activeProvider?.is_authenticated
                        ? "bg-teal-950 text-teal-300 border-teal-800"
                        : "bg-slate-800 text-slate-400 border-slate-700"
                    }`}
                  >
                    {activeProvider?.is_authenticated ? "REAL-TIME READY" : "REQUIRES CREDENTIALS"}
                  </span>
                </div>
                <p className="text-xs text-slate-400 mt-1">
                  Primary Indian equity streaming provider for NSE & BSE cash instruments.
                </p>
              </div>
              {selectedProvider === "samco" && (
                <span className="flex items-center space-x-1 text-teal-400 text-xs font-mono font-bold">
                  <Check className="h-4 w-4" />
                  <span>ACTIVE</span>
                </span>
              )}
            </div>

            <div className="space-y-1.5 text-xs font-mono text-slate-300">
              <div className="flex justify-between border-b border-border/50 pb-1">
                <span className="text-slate-500">Market Coverage:</span>
                <span className="text-white">NSE & BSE Cash Equities / Indices</span>
              </div>
              <div className="flex justify-between border-b border-border/50 pb-1">
                <span className="text-slate-500">Real-Time Ticks:</span>
                <span className="text-teal-400">WebSocket Streaming (L1 Quotes)</span>
              </div>
              <div className="flex justify-between border-b border-border/50 pb-1">
                <span className="text-slate-500">Credential Status:</span>
                <span
                  className={
                    activeProvider?.has_credentials
                      ? "text-emerald-400 font-bold"
                      : "text-amber-400 font-bold"
                  }
                >
                  {activeProvider?.has_credentials ? "Configured in Environment" : "Missing (.env)"}
                </span>
              </div>
              <div className="flex justify-between pb-1">
                <span className="text-slate-500">Global Equities:</span>
                <span className="text-slate-400">Auto-routes to YFinance</span>
              </div>
            </div>

            <button
              onClick={() => switchProvider("samco")}
              disabled={isSwitching || selectedProvider === "samco"}
              className={`w-full py-2 px-3 rounded-lg text-xs font-mono font-semibold transition-all ${
                selectedProvider === "samco"
                  ? "bg-slate-800 text-slate-400 cursor-default"
                  : "bg-teal-600 hover:bg-teal-500 text-white shadow"
              }`}
            >
              {selectedProvider === "samco" ? "Currently Selected" : "Switch to Samco Trade API"}
            </button>
          </div>
        </div>

        {/* Samco Account & IP Whitelist Setup Runbook */}
        <div className="rounded-lg border border-border/80 bg-surface-elevated/40 p-4 space-y-3">
          <div className="flex items-center space-x-2 text-white font-mono text-xs font-bold">
            <Terminal className="h-4 w-4 text-teal-400" />
            <span>SAMCO TRADE API SETUP & PUBLIC IP WHITELIST RUNBOOK</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs font-mono">
            <div className="rounded border border-border/60 bg-surface/60 p-3 space-y-1.5">
              <div className="font-bold text-teal-400">1. Developer Registration</div>
              <p className="text-[11px] text-slate-400 font-sans">
                Open a free trading account at Samco Securities. Log in to the Samco Developer Portal and generate API Key and Secret Key for personal trading.
              </p>
            </div>
            <div className="rounded border border-border/60 bg-surface/60 p-3 space-y-1.5">
              <div className="font-bold text-teal-400">2. Static IP Whitelist</div>
              <p className="text-[11px] text-slate-400 font-sans">
                Samco requires registering your public IP address in the developer portal. Verify your public IP via <code className="text-teal-300">curl ifconfig.me</code> and add it to the whitelist.
              </p>
            </div>
            <div className="rounded border border-border/60 bg-surface/60 p-3 space-y-1.5">
              <div className="font-bold text-teal-400">3. Environment Variables</div>
              <p className="text-[11px] text-slate-400 font-sans">
                Add to <code className="text-teal-300">.env</code>: <code className="text-slate-300">SAMCO_API_KEY</code>, <code className="text-slate-300">SAMCO_SECRET_KEY</code>, <code className="text-slate-300">SAMCO_USER_ID</code>, <code className="text-slate-300">SAMCO_PASSWORD</code>, <code className="text-slate-300">SAMCO_YOB</code>.
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Indian Market Data Provider Qualification Spike (Phase 1) */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-6">
        <div className="flex items-center justify-between border-b border-border pb-4">
          <div className="flex items-center space-x-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-500/10 text-amber-400">
              <Radio className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Indian Market Data Provider Qualification (Phase 1)</h2>
              <p className="text-xs text-slate-400">Zero-cost NSE & BSE equity providers audit and read-only integration spike</p>
            </div>
          </div>
          <span className="rounded bg-amber-950/60 px-2.5 py-1 text-[11px] font-mono text-amber-400 border border-amber-800/40">
            AUDIT & DIAGNOSTIC SPIKE
          </span>
        </div>

        {/* Qualification Matrix Table */}
        <div className="space-y-3">
          <h3 className="text-xs font-semibold uppercase text-slate-300 font-mono">Provider Capability & Entitlement Matrix</h3>
          <div className="overflow-x-auto rounded border border-border bg-surface-elevated/30">
            <table className="w-full text-left text-xs font-mono">
              <thead className="border-b border-border bg-surface-elevated/60 text-slate-400">
                <tr>
                  <th className="px-3 py-2.5">Provider</th>
                  <th className="px-3 py-2.5">Feed Mode</th>
                  <th className="px-3 py-2.5">Credentials</th>
                  <th className="px-3 py-2.5">Auth Handshake</th>
                  <th className="px-3 py-2.5">NSE Coverage</th>
                  <th className="px-3 py-2.5">BSE Coverage</th>
                  <th className="px-3 py-2.5">Rate Limits</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border text-slate-300">
                {qualSummary?.providers.map((p) => {
                  let badgeColor = "bg-slate-800 text-slate-400 border-slate-700";
                  if (p.feed_status === "REAL_TIME") {
                    badgeColor = "bg-emerald-950/80 text-emerald-400 border-emerald-800/60";
                  } else if (p.feed_status === "DELAYED") {
                    badgeColor = "bg-amber-950/80 text-amber-300 border-amber-800/60";
                  } else if (p.feed_status === "STALE") {
                    badgeColor = "bg-yellow-950/80 text-yellow-300 border-yellow-800/60";
                  }

                  return (
                    <tr key={p.provider_id} className="hover:bg-surface-elevated/50 transition-colors">
                      <td className="px-3 py-3">
                        <div className="font-bold text-white">{p.name}</div>
                        <div className="text-[10px] text-slate-500 font-mono">id: {p.provider_id}</div>
                      </td>
                      <td className="px-3 py-3">
                        <span className={`inline-block rounded px-2 py-0.5 text-[10px] font-bold border ${badgeColor}`}>
                          {p.feed_status}
                        </span>
                      </td>
                      <td className="px-3 py-3">
                        {p.credentials_present ? (
                          <span className="text-emerald-400 font-bold">Present in Env</span>
                        ) : (
                          <span className="text-slate-500">Absent (Scaffolding OK)</span>
                        )}
                      </td>
                      <td className="px-3 py-3">
                        {p.authenticated ? (
                          <span className="text-emerald-400 font-bold">Verified (200 OK)</span>
                        ) : (
                          <span className="text-slate-500">Unauthenticated</span>
                        )}
                      </td>
                      <td className="px-3 py-3 text-slate-300">{p.nse_coverage}</td>
                      <td className="px-3 py-3 text-slate-300">{p.bse_coverage}</td>
                      <td className="px-3 py-3 text-slate-400 text-[11px]">{p.rate_limits}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Qualification Verdict & Recommendation */}
        {qualSummary && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs font-mono">
            <div className="rounded border border-primary/30 bg-primary/5 p-4 space-y-2">
              <div className="flex items-center space-x-2 text-primary font-bold">
                <CheckCircle2 className="h-4 w-4" />
                <span>QUALIFICATION VERDICT & PRIMARY RECOMMENDATION</span>
              </div>
              <p className="text-slate-300 font-sans leading-relaxed text-xs">
                {qualSummary.recommendation}
              </p>
            </div>

            <div className="rounded border border-amber-900/40 bg-amber-950/20 p-4 space-y-2">
              <div className="flex items-center space-x-2 text-amber-400 font-bold">
                <AlertTriangle className="h-4 w-4" />
                <span>PRE-INDEXING BLOCKERS & CHECKLIST</span>
              </div>
              <ul className="space-y-1 text-slate-400 font-sans text-xs">
                {qualSummary.blockers_for_indexing.map((blocker, idx) => (
                  <li key={idx} className="flex items-start space-x-1.5">
                    <span className="text-amber-400">•</span>
                    <span>{blocker}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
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
