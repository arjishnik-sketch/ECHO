"use client";

import React, { useState } from "react";
import { Search, History, Sparkles, Filter, Info, ShieldAlert } from "lucide-react";

export default function AnalogueExplorerPage() {
  const [targetSymbol, setTargetSymbol] = useState("RELIANCE");
  const [lookbackWindow, setLookbackWindow] = useState("30");
  const [metric, setMetric] = useState("dtw");

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div>
        <div className="inline-flex items-center space-x-2 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-medium text-primary font-mono mb-2">
          <span>SCHEDULED FOR PROMPT 2</span>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          Historical Analogue Explorer
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Empirical pattern matching engine: identify structurally comparable historical market regimes
          and inspect empirical forward outcome distributions.
        </p>
      </div>

      {/* Query Configuration Mockup Form (Disabled / Ready State) */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl">
        <h2 className="text-sm font-semibold text-white uppercase font-mono tracking-wider mb-4 flex items-center space-x-2">
          <Filter className="h-4 w-4 text-primary" />
          <span>Analogue Search Criteria</span>
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-xs font-mono text-slate-400 mb-1">TARGET SYMBOL / TICKER</label>
            <input
              type="text"
              value={targetSymbol}
              onChange={(e) => setTargetSymbol(e.target.value)}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-primary"
            />
          </div>
          <div>
            <label className="block text-xs font-mono text-slate-400 mb-1">LOOKBACK WINDOW (BARS)</label>
            <select
              value={lookbackWindow}
              onChange={(e) => setLookbackWindow(e.target.value)}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-primary"
            >
              <option value="15">15 Bars (Short-term structure)</option>
              <option value="30">30 Bars (Intermediate swing)</option>
              <option value="60">60 Bars (Quarterly regime)</option>
              <option value="90">90 Bars (Multi-month cycle)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-mono text-slate-400 mb-1">SIMILARITY METRIC</label>
            <select
              value={metric}
              onChange={(e) => setMetric(e.target.value)}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-primary"
            >
              <option value="dtw">Dynamic Time Warping (DTW)</option>
              <option value="euclidean">Normalized Euclidean Distance (Z-score)</option>
              <option value="cosine">Cosine Vector Similarity</option>
            </select>
          </div>
        </div>

        <div className="mt-5 flex justify-end">
          <button
            disabled
            className="flex items-center space-x-2 rounded-lg bg-surface-elevated px-4 py-2 text-xs font-mono font-semibold text-slate-500 cursor-not-allowed border border-border"
          >
            <Search className="h-3.5 w-3.5" />
            <span>Search Historical Analogues (Activates in Prompt 2)</span>
          </button>
        </div>
      </div>

      {/* Deliberate Empty State */}
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-surface/50 p-12 text-center shadow-inner">
        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-surface-elevated text-primary mb-4 border border-border">
          <History className="h-6 w-6" />
        </div>
        <h3 className="text-base font-bold text-white">Analogue Retrieval Engine Ready for Pipeline Integration</h3>
        <p className="mt-2 max-w-xl text-xs leading-relaxed text-slate-400">
          No historical analogues have been computed yet. In Prompt 2, the historical feature engineering
          pipeline will index rolling normalized windows across NSE and US equities, calculate DTW distance
          matrices, and extract forward return distributions without synthetic interpolation.
        </p>
        <div className="mt-6 flex items-center space-x-2 rounded bg-surface-elevated px-3 py-1.5 text-[11px] font-mono text-slate-400 border border-border">
          <Info className="h-3.5 w-3.5 text-primary" />
          <span>Core mathematical algorithms: FastDTW, Euclidean Z-score, multi-horizon distribution fit.</span>
        </div>
      </div>
    </div>
  );
}
