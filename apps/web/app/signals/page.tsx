"use client";

import React from "react";
import { Zap, ShieldCheck, Clock, Layers } from "lucide-react";

export default function SignalsPage() {
  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div>
        <div className="inline-flex items-center space-x-2 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-medium text-primary font-mono mb-2">
          <span>SCHEDULED FOR PROMPT 3</span>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          Cross-Market Signals
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Automated multi-timeframe concordance, macro regime classification, and statistical confluence scores.
        </p>
      </div>

      {/* Deliberate Empty State */}
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-surface/50 p-16 text-center shadow-inner">
        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-surface-elevated text-amber-400 mb-4 border border-border">
          <Zap className="h-6 w-6" />
        </div>
        <h3 className="text-base font-bold text-white">No Active Signals Generated</h3>
        <p className="mt-2 max-w-lg text-xs leading-relaxed text-slate-400">
          In strict compliance with ECHO integrity guidelines, signals are never simulated or fabricated with
          synthetic numbers. Live and retrospective signals will populate automatically once the Prompt 3
          analytical scoring engine evaluates historical analogue clusters.
        </p>
        <div className="mt-6 grid grid-cols-1 sm:grid-cols-3 gap-4 max-w-2xl w-full text-left">
          <div className="rounded border border-border bg-surface p-4">
            <div className="flex items-center space-x-2 text-xs font-mono font-bold text-slate-300">
              <Layers className="h-3.5 w-3.5 text-primary" />
              <span>Multi-Timeframe</span>
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              Concordance verification across 15m, 1h, and 1d candles.
            </p>
          </div>
          <div className="rounded border border-border bg-surface p-4">
            <div className="flex items-center space-x-2 text-xs font-mono font-bold text-slate-300">
              <Clock className="h-3.5 w-3.5 text-primary" />
              <span>Macro Regime</span>
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              Cross-asset volatility and trend persistence classification.
            </p>
          </div>
          <div className="rounded border border-border bg-surface p-4">
            <div className="flex items-center space-x-2 text-xs font-mono font-bold text-slate-300">
              <ShieldCheck className="h-3.5 w-3.5 text-primary" />
              <span>Empirical Edge</span>
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              Minimum 70% historical distribution win-rate requirement.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
