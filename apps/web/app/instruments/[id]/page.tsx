"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  TrendingUp,
  Search,
  History,
  Zap,
  Clock,
  Globe,
  Loader2,
  ShieldAlert,
  ArrowRight,
} from "lucide-react";
import {
  fetchCandles,
  fetchInstruments,
  fetchInstrumentSignal,
  fetchInstrumentAnalysis,
  Instrument,
  CandlesResponse,
  SignalPayload,
  FeatureAnalysisResponse,
} from "@/lib/api";
import { CandleChart } from "@/components/CandleChart";

export default function InstrumentDetailPage() {
  const params = useParams();
  const instrumentId = Number(params.id);

  const [instrument, setInstrument] = useState<Instrument | null>(null);
  const [candlesData, setCandlesData] = useState<CandlesResponse | null>(null);
  const [signal, setSignal] = useState<SignalPayload | null>(null);
  const [analysis, setAnalysis] = useState<FeatureAnalysisResponse | null>(null);

  const [timeframe, setTimeframe] = useState<string>("1d");
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!instrumentId) return;

    setLoading(true);
    setError(null);

    Promise.all([
      fetchInstruments({ limit: 100 })
        .then((res) => {
          const inst = res.items.find((i) => i.id === instrumentId);
          if (inst) setInstrument(inst);
          return inst;
        }),
      fetchCandles(instrumentId, timeframe, 200).then(setCandlesData),
      fetchInstrumentSignal(instrumentId, timeframe).then(setSignal).catch(() => null),
      fetchInstrumentAnalysis(instrumentId, timeframe).then(setAnalysis).catch(() => null),
    ])
      .catch((err) => {
        console.error("Failed to load instrument detail:", err);
        setError(err.message || "Failed to load instrument records.");
      })
      .finally(() => setLoading(false));
  }, [instrumentId, timeframe]);

  if (loading) {
    return (
      <div className="flex h-96 flex-col items-center justify-center space-y-3 font-mono text-xs text-slate-400">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
        <span>Loading instrument details and historical candlestick records...</span>
      </div>
    );
  }

  if (error || !instrument) {
    return (
      <div className="rounded-xl border border-red-900/50 bg-red-950/20 p-8 text-center text-red-300 font-mono text-xs">
        <ShieldAlert className="h-8 w-8 mx-auto text-red-400 mb-2" />
        <p>{error || "Instrument not found."}</p>
        <Link href="/markets" className="mt-4 inline-block text-primary hover:underline">
          Return to Markets Explorer
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Instrument Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-border pb-4">
        <div>
          <div className="flex items-center space-x-3">
            <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
              {instrument.name}
            </h1>
            <span className="font-mono text-xs rounded bg-surface-elevated px-2.5 py-1 text-primary border border-border">
              {instrument.symbol} : {instrument.exchange_code}
            </span>
            <span className="font-mono text-xs text-slate-500">[{instrument.provider_ticker}]</span>
          </div>
          <div className="flex items-center space-x-4 text-xs font-mono text-slate-400 mt-2">
            <span>Currency: {instrument.currency}</span>
            <span>•</span>
            <span className="uppercase">Asset: {instrument.asset_type}</span>
            <span>•</span>
            <span className="text-emerald-400">STATUS: ACTIVE</span>
          </div>
        </div>

        {/* Timeframe & Action Shortcuts */}
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-1.5 rounded-lg border border-border bg-surface p-1">
            {(["1d", "1wk"] as const).map((tf) => (
              <button
                key={tf}
                onClick={() => setTimeframe(tf)}
                className={`rounded px-3 py-1 text-xs font-mono font-medium transition-all ${
                  timeframe === tf
                    ? "bg-primary text-slate-950 font-bold"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                {tf.toUpperCase()}
              </button>
            ))}
          </div>

          <Link
            href="/analogue"
            className="flex items-center space-x-1.5 rounded-lg border border-border bg-surface-elevated px-3 py-2 text-xs font-mono text-primary hover:bg-slate-800 transition-colors"
          >
            <Search className="h-3.5 w-3.5" />
            <span>Search Analogues</span>
          </Link>
        </div>
      </div>

      {/* Candlestick Chart */}
      {candlesData && candlesData.candles.length > 0 && (
        <div className="space-y-2">
          <CandleChart
            candles={candlesData.candles}
            symbol={`${instrument.symbol} (${instrument.exchange_code})`}
            timeframe={timeframe}
          />
          <div className="flex items-center justify-between text-[11px] font-mono text-slate-500 px-2">
            <span>
              Provider: {candlesData.metadata.provider_source} • {candlesData.metadata.data_freshness.toUpperCase()}
            </span>
            <span>{candlesData.metadata.freshness_explanation}</span>
          </div>
        </div>
      )}

      {/* Signal Evidence & Rationale Card */}
      {signal && (
        <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
          <div className="flex items-center justify-between border-b border-border pb-3">
            <h2 className="text-base font-bold text-white flex items-center space-x-2">
              <Zap className="h-4 w-4 text-primary" />
              <span>Deterministic Signal Assessment</span>
            </h2>
            <div className="flex items-center space-x-2">
              <span className="text-xs font-mono text-slate-500">DIRECTION:</span>
              <span
                className={`text-xs font-mono font-bold px-2.5 py-0.5 rounded-full ${
                  signal.direction === "bullish"
                    ? "bg-emerald-950/70 text-emerald-400 border border-emerald-800/50"
                    : signal.direction === "bearish"
                    ? "bg-red-950/70 text-red-400 border border-red-800/50"
                    : "bg-slate-800 text-slate-300 border border-border"
                }`}
              >
                {signal.direction.toUpperCase()}
              </span>
            </div>
          </div>

          <p className="text-xs text-slate-300 leading-relaxed font-mono">{signal.rationale}</p>

          {/* Evidence Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {signal.evidence_components.map((comp) => (
              <div key={comp.category} className="rounded border border-border bg-surface-elevated/40 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-white">{comp.category}</span>
                  <span className="text-[10px] font-mono text-primary font-bold">
                    Score: {comp.score.toFixed(2)}
                  </span>
                </div>
                <p className="mt-1 text-[11px] text-slate-400">{comp.assessment}</p>
              </div>
            ))}
          </div>

          <div className="rounded border border-border bg-surface-elevated/40 p-3 text-xs font-mono space-y-1">
            <span className="text-amber-400 font-bold">INVALIDATION BOUND:</span>
            <span className="text-slate-300 ml-2">{signal.invalidation_conditions}</span>
          </div>
        </div>
      )}

      {/* Feature Analysis Metrics */}
      {analysis && (
        <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
          <h2 className="text-base font-bold text-white">Current Feature Matrix</h2>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs font-mono">
            {Object.entries(analysis.features).map(([name, val]) => (
              <div key={name} className="rounded border border-border bg-surface-elevated/40 p-3">
                <span className="text-[10px] text-slate-500 uppercase">{name}</span>
                <div className="text-sm font-bold text-white mt-1">
                  {val !== null ? (typeof val === "number" ? val.toFixed(4) : String(val)) : "N/A"}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
