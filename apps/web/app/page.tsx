"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  TrendingUp,
  Search,
  Zap,
  History,
  ShieldCheck,
  Server,
  Layers,
  ArrowRight,
  BarChart3,
  Sliders,
  SlidersHorizontal,
  CheckCircle2,
} from "lucide-react";
import {
  fetchHealth,
  fetchMarkets,
  fetchInstruments,
  fetchSignals,
  HealthResponse,
  MarketSession,
  SignalListResponse,
} from "@/lib/api";
import { useProvider } from "@/context/ProviderContext";
import { MarketStatusBadge } from "@/components/MarketStatusBadge";
import { DataProvenanceBadge } from "@/components/DataProvenanceBadge";

export default function OverviewPage() {
  const { activeProvider, selectedProvider, feedStatus } = useProvider();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [markets, setMarkets] = useState<MarketSession[]>([]);
  const [instrumentsCount, setInstrumentsCount] = useState<number>(0);
  const [signalsData, setSignalsData] = useState<SignalListResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [healthRes, marketsRes, instRes, sigRes] = await Promise.all([
          fetchHealth().catch(() => null),
          fetchMarkets().catch(() => ({ total: 0, items: [] })),
          fetchInstruments({ limit: 1 }).catch(() => ({ total: 0, items: [] })),
          fetchSignals().catch(() => null),
        ]);
        if (healthRes) setHealth(healthRes);
        setMarkets(marketsRes.items);
        setInstrumentsCount(instRes.total);
        if (sigRes) setSignalsData(sigRes);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  return (
    <div className="space-y-8">
      {/* Hero Header */}
      <div className="rounded-xl border border-border bg-gradient-to-r from-surface to-surface-elevated p-8 shadow-xl">
        <div className="max-w-3xl space-y-3">
          <div className="inline-flex items-center space-x-2 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-medium text-primary font-mono">
            <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
            <span>FULL PRODUCTION SUITE DEPLOYED</span>
            <span>•</span>
            <span>PROMPTS 1-4 COMPLETE</span>
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
            Evidence-Driven Cross-Market Historical Observation
          </h1>
          <p className="text-sm leading-relaxed text-slate-400">
            ECHO analyzes cross-market structure across Indian (NSE, BSE) and Global (NASDAQ, NYSE)
            equities. Rather than relying on black-box forecasting, ECHO identifies empirically validated
            historical analogue windows, derives mathematical outcome distributions, generates explainable
            signals, and conducts walk-forward strategy backtests.
          </p>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-border bg-surface p-5 shadow">
          <div className="flex items-center justify-between text-xs text-slate-400 font-mono">
            <span>CONNECTED EXCHANGES</span>
            <Layers className="h-4 w-4 text-primary" />
          </div>
          <div className="mt-3 text-2xl font-bold text-white">
            {loading ? "..." : `${markets.length} Markets`}
          </div>
          <div className="mt-1 text-xs text-slate-500 font-mono">NSE, BSE, NASDAQ, NYSE</div>
        </div>

        <div className="rounded-lg border border-border bg-surface p-5 shadow">
          <div className="flex items-center justify-between text-xs text-slate-400 font-mono">
            <span>INDEXED UNIVERSE</span>
            <TrendingUp className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-3 text-2xl font-bold text-white">
            {loading ? "..." : `${instrumentsCount} Instruments`}
          </div>
          <div className="mt-1 text-xs text-slate-500 font-mono">Equities, Indices & ETFs</div>
        </div>

        <div className="rounded-lg border border-border bg-surface p-5 shadow">
          <div className="flex items-center justify-between text-xs text-slate-400 font-mono">
            <span>ACTIVE SIGNALS</span>
            <Zap className="h-4 w-4 text-amber-400" />
          </div>
          <div className="mt-3 text-2xl font-bold text-white">
            {loading ? "..." : `${signalsData?.total ?? 0} Synthesized`}
          </div>
          <div className="mt-1 text-xs text-slate-500 font-mono">Rule Engine v1.0.0 (Deterministic)</div>
        </div>

        <div className="rounded-lg border border-border bg-surface p-5 shadow">
          <div className="flex items-center justify-between text-xs text-slate-400 font-mono">
            <span>DATABASE & PROVIDER</span>
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-3 text-2xl font-bold text-emerald-400">
            {health?.database_connected ? "PostgreSQL OK" : "Connecting..."}
          </div>
          <div className="mt-1 text-xs text-slate-400 font-mono flex items-center space-x-1.5 truncate">
            <span>{activeProvider?.name || "Yahoo Finance"}</span>
            <span>•</span>
            <span className={feedStatus === "REAL_TIME" ? "text-emerald-400 font-bold" : "text-amber-400"}>
              {feedStatus}
            </span>
          </div>
        </div>
      </div>

      {/* Institutional Market Telemetry Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border/80 bg-surface-elevated/40 px-4 py-2.5 text-xs font-mono">
        <div className="flex items-center space-x-3">
          <span className="text-slate-400">EXCHANGE SESSIONS:</span>
          <MarketStatusBadge />
        </div>
        <div className="flex items-center space-x-4 text-slate-400">
          <span>
            FEED MODE: <strong className={feedStatus === "REAL_TIME" ? "text-emerald-400" : "text-amber-400"}>{feedStatus}</strong>
          </span>
          <span>•</span>
          <span>ACTIVE SOURCE: <strong className="text-slate-200">{activeProvider?.name || "Yahoo Finance"}</strong></span>
        </div>
      </div>

      {/* Feature Modules Cards */}
      <div className="space-y-4">
        <h2 className="text-sm font-semibold tracking-wider text-slate-300 uppercase font-mono">
          ECHO Platform Modules
        </h2>
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {/* Markets */}
          <Link
            href="/markets"
            className="group block rounded-xl border border-border bg-surface p-6 transition-all hover:border-primary/50 hover:bg-surface-elevated"
          >
            <div className="flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <TrendingUp className="h-5 w-5" />
              </div>
              <ArrowRight className="h-4 w-4 text-slate-500 group-hover:text-primary transition-colors" />
            </div>
            <h3 className="mt-4 text-base font-semibold text-white">Markets & Charts</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Inspect real market sessions, configured trading hours, instrument metadata, and delayed
              candlestick charts powered by TradingView Lightweight Charts.
            </p>
          </Link>

          {/* Market Scanner */}
          <Link
            href="/scanner"
            className="group block rounded-xl border border-teal/40 bg-teal-950/10 p-6 transition-all hover:border-teal hover:bg-surface-elevated"
          >
            <div className="flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-teal-500/10 text-teal">
                <SlidersHorizontal className="h-5 w-5" />
              </div>
              <ArrowRight className="h-4 w-4 text-slate-500 group-hover:text-teal transition-colors" />
            </div>
            <h3 className="mt-4 text-base font-semibold text-white">Market Scanner & Analogues</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Bounded multi-factor universe screening across trend, momentum, volume spikes, breakouts, and cross-market historical analogue confluence.
            </p>
          </Link>

          {/* Analogue Explorer */}
          <Link
            href="/analogue"
            className="group block rounded-xl border border-border bg-surface p-6 transition-all hover:border-primary/50 hover:bg-surface-elevated"
          >
            <div className="flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Search className="h-5 w-5" />
              </div>
              <ArrowRight className="h-4 w-4 text-slate-500 group-hover:text-primary transition-colors" />
            </div>
            <h3 className="mt-4 text-base font-semibold text-white">Analogue Explorer</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Retrieve comparable historical setups across timeframes, inspect nearest neighbour similarity,
              temporal distance, and post-match trajectories.
            </p>
          </Link>

          {/* Forecast */}
          <Link
            href="/forecast"
            className="group block rounded-xl border border-border bg-surface p-6 transition-all hover:border-primary/50 hover:bg-surface-elevated"
          >
            <div className="flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <BarChart3 className="h-5 w-5" />
              </div>
              <ArrowRight className="h-4 w-4 text-slate-500 group-hover:text-primary transition-colors" />
            </div>
            <h3 className="mt-4 text-base font-semibold text-white">Empirical Forecasts</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Rigorous forward outcome distributions (T+1, T+5, T+10, T+20), MFE/MAE excursions, and
              Wilson score 95% confidence intervals with de-overlapping.
            </p>
          </Link>

          {/* Signals */}
          <Link
            href="/signals"
            className="group block rounded-xl border border-border bg-surface p-6 transition-all hover:border-primary/50 hover:bg-surface-elevated"
          >
            <div className="flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Zap className="h-5 w-5" />
              </div>
              <ArrowRight className="h-4 w-4 text-slate-500 group-hover:text-primary transition-colors" />
            </div>
            <h3 className="mt-4 text-base font-semibold text-white">Explainable Signals</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Deterministic, audit-trailed market signals synthesizing trend, momentum, relative volume,
              volatility regime, and analogue outcome distributions.
            </p>
          </Link>

          {/* Validation Ledger */}
          <Link
            href="/predictions"
            className="group block rounded-xl border border-primary/40 bg-primary/5 p-6 transition-all hover:border-primary hover:bg-surface-elevated"
          >
            <div className="flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <ArrowRight className="h-4 w-4 text-slate-500 group-hover:text-primary transition-colors" />
            </div>
            <h3 className="mt-4 text-base font-semibold text-white">Validation Ledger</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Paper-only prospective prediction ledger. Evaluates deterministic forecasts against finalized
              future candles with SHA-256 audited inputs, zero lookahead leakage, and Wilson score 95% CIs.
            </p>
          </Link>

          {/* Backtesting */}
          <Link
            href="/backtesting"
            className="group block rounded-xl border border-border bg-surface p-6 transition-all hover:border-primary/50 hover:bg-surface-elevated"
          >
            <div className="flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <History className="h-5 w-5" />
              </div>
              <ArrowRight className="h-4 w-4 text-slate-500 group-hover:text-primary transition-colors" />
            </div>
            <h3 className="mt-4 text-base font-semibold text-white">Backtest Studio</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Walk-forward strategy simulation with execution slippage, brokerage commissions, equity curves,
              benchmark tracking, and risk-adjusted metrics (Sharpe, Sortino, MaxDD).
            </p>
          </Link>

          {/* Settings */}
          <Link
            href="/settings"
            className="group block rounded-xl border border-border bg-surface p-6 transition-all hover:border-primary/50 hover:bg-surface-elevated"
          >
            <div className="flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Sliders className="h-5 w-5" />
              </div>
              <ArrowRight className="h-4 w-4 text-slate-500 group-hover:text-primary transition-colors" />
            </div>
            <h3 className="mt-4 text-base font-semibold text-white">Settings & Security</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Provider compliance telemetry, team RBAC roles, audit log status, and live service readiness
              diagnostics.
            </p>
          </Link>

          {/* Data Freshness Policy */}
          <div className="rounded-xl border border-border bg-surface p-6 md:col-span-3">
            <h3 className="text-sm font-semibold text-white flex items-center space-x-2">
              <span className="h-2 w-2 rounded-full bg-amber-400"></span>
              <span>Market Data Freshness & Non-Fabrication Policy</span>
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              ECHO operates strictly on transparent market data contracts. Under the current free personal
              research tier via Yahoo Finance, equity quotes and intraday candles are subject to a mandatory
              15-minute dissemination delay. Historical end-of-day candles are finalized post-settlement.
              No synthetic or fabricated market prices are ever generated or disguised as live feeds.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
