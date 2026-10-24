"use client";

import React from "react";
import { History, BarChart3, Sliders, Activity } from "lucide-react";

export default function BacktestingPage() {
  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div>
        <div className="inline-flex items-center space-x-2 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-medium text-primary font-mono mb-2">
          <span>SCHEDULED FOR PROMPT 4</span>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          Historical Backtesting
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Simulate analogue-triggered trade execution with explicit transaction costs, slippage models,
          and out-of-sample walk-forward validation.
        </p>
      </div>

      {/* Deliberate Empty State */}
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-surface/50 p-16 text-center shadow-inner">
        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-surface-elevated text-primary mb-4 border border-border">
          <History className="h-6 w-6" />
        </div>
        <h3 className="text-base font-bold text-white">Backtesting Engine Ready for Model Orchestration</h3>
        <p className="mt-2 max-w-lg text-xs leading-relaxed text-slate-400">
          No simulation runs have been recorded. In Prompt 4, the backtesting engine will execute vector-based
          and event-driven historical testing across Indian and US equity universes without lookahead bias.
        </p>

        <div className="mt-8 grid grid-cols-1 sm:grid-cols-3 gap-4 max-w-2xl w-full text-left">
          <div className="rounded border border-border bg-surface p-4">
            <div className="flex items-center space-x-2 text-xs font-mono font-bold text-slate-300">
              <Sliders className="h-3.5 w-3.5 text-primary" />
              <span>Slippage & Costs</span>
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              STT, exchange fees, SEBI charges, and spread execution modeling.
            </p>
          </div>
          <div className="rounded border border-border bg-surface p-4">
            <div className="flex items-center space-x-2 text-xs font-mono font-bold text-slate-300">
              <BarChart3 className="h-3.5 w-3.5 text-primary" />
              <span>Performance Analytics</span>
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              Sharpe, Sortino, Calmar, max drawdown, and profit factor statistics.
            </p>
          </div>
          <div className="rounded border border-border bg-surface p-4">
            <div className="flex items-center space-x-2 text-xs font-mono font-bold text-slate-300">
              <Activity className="h-3.5 w-3.5 text-primary" />
              <span>Walk-Forward</span>
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              Purged cross-validation to prevent pattern overfitting.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
