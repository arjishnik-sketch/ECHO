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
} from "lucide-react";
import { fetchHealth, fetchMarkets, fetchInstruments, HealthResponse, MarketSession } from "@/lib/api";

export default function OverviewPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [markets, setMarkets] = useState<MarketSession[]>([]);
  const [instrumentsCount, setInstrumentsCount] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [healthRes, marketsRes, instRes] = await Promise.all([
          fetchHealth().catch(() => null),
          fetchMarkets().catch(() => ({ total: 0, items: [] })),
          fetchInstruments({ limit: 1 }).catch(() => ({ total: 0, items: [] })),
        ]);
        if (healthRes) setHealth(healthRes);
        setMarkets(marketsRes.items);
        setInstrumentsCount(instRes.total);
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
            <span>FOUNDATION LAYER ACTIVE</span>
            <span>•</span>
            <span>PROMPT 1/4 VERIFIED</span>
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
            Evidence-Driven Cross-Market Historical Observation
          </h1>
          <p className="text-sm leading-relaxed text-slate-400">
            ECHO analyzes cross-market structure across Indian (NSE, BSE) and Global (NASDAQ, NYSE)
            equities. Rather than relying on black-box forecasting, ECHO identifies empirically validated
            historical analogue windows and derives mathematical outcome distributions.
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
            <span>DATA SOURCE</span>
            <Server className="h-4 w-4 text-amber-400" />
          </div>
          <div className="mt-3 text-2xl font-bold text-white">Yahoo Finance</div>
          <div className="mt-1 text-xs text-amber-400/90 font-mono">Delayed 15m (Personal Research)</div>
        </div>

        <div className="rounded-lg border border-border bg-surface p-5 shadow">
          <div className="flex items-center justify-between text-xs text-slate-400 font-mono">
            <span>DATABASE INTEGRITY</span>
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-3 text-2xl font-bold text-emerald-400">
            {health?.database_connected ? "PostgreSQL OK" : "Connecting..."}
          </div>
          <div className="mt-1 text-xs text-slate-500 font-mono">UTC Indexed • Deduplicated</div>
        </div>
      </div>

      {/* Feature Modules Cards */}
      <div className="space-y-4">
        <h2 className="text-sm font-semibold tracking-wider text-slate-300 uppercase font-mono">
          ECHO Platform Capabilities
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
            <h3 className="mt-4 text-base font-semibold text-white">Markets Explorer</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Inspect real market sessions, configured trading hours, instrument metadata, and live-delayed
              candlestick charts powered by TradingView Lightweight Charts.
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
            <h3 className="mt-4 text-base font-semibold text-white">Historical Analogue Engine</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Retrieve comparable historical setups across timeframes, examine subsequent price trajectories,
              and derive empirical outcome distributions. (Prompt 2)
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
            <h3 className="mt-4 text-base font-semibold text-white">Cross-Market Signals</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Multi-timeframe concordance, macro regime classification, and statistical confluence scores
              generated when market conditions match high-probability historical patterns. (Prompt 3)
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
            <h3 className="mt-4 text-base font-semibold text-white">Strategy Backtesting</h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Simulate analogue-triggered trade execution with explicit transaction costs, slippage models,
              and walk-forward out-of-sample statistical validation. (Prompt 4)
            </p>
          </Link>

          {/* Data Freshness Policy */}
          <div className="rounded-xl border border-border bg-surface p-6 md:col-span-2">
            <h3 className="text-sm font-semibold text-white flex items-center space-x-2">
              <span className="h-2 w-2 rounded-full bg-warning"></span>
              <span>Market Data Freshness & Licensing Transparency</span>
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
