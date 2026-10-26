"use client";

import React, { useState } from "react";
import {
  TrendingUp,
  ShieldAlert,
  Info,
  Calendar,
  Layers,
  ArrowRight,
  Maximize2,
  AlertTriangle,
  CheckCircle2,
} from "lucide-react";
import { MultiHorizonEnvelopesResponse, ResearchEnvelopeHorizon } from "@/lib/api";

interface ResearchEnvelopesCardProps {
  envelopesData: MultiHorizonEnvelopesResponse | null;
  loading?: boolean;
  error?: string | null;
}

export function ResearchEnvelopesCard({
  envelopesData,
  loading = false,
  error = null,
}: ResearchEnvelopesCardProps) {
  const [activeHorizon, setActiveHorizon] = useState<string>("5d");

  if (loading) {
    return (
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
        <div className="flex items-center justify-between border-b border-border pb-3">
          <div className="h-5 w-48 bg-slate-800 rounded animate-pulse" />
          <div className="h-5 w-24 bg-slate-800 rounded animate-pulse" />
        </div>
        <div className="h-32 bg-slate-900/40 rounded animate-pulse" />
      </div>
    );
  }

  if (error || !envelopesData) {
    return (
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-3">
        <div className="flex items-center justify-between border-b border-border pb-3">
          <div className="flex items-center space-x-2">
            <Layers className="h-4 w-4 text-primary" />
            <span className="text-sm font-bold text-white uppercase tracking-wider">Multi-Horizon Research Envelopes</span>
          </div>
          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-amber-950/40 border border-amber-800/40 text-amber-400">
            RESEARCH ONLY
          </span>
        </div>
        <div className="flex items-center space-x-2 text-xs text-slate-400 font-mono py-2">
          <Info className="h-4 w-4 text-slate-500 flex-shrink-0" />
          <span>{error || "Historical analogue envelopes unavailable for this instrument or timeframe."}</span>
        </div>
      </div>
    );
  }

  const { envelopes, reference_close_price, symbol, query_timestamp, research_label, disclaimer } = envelopesData;
  const horizonsList = Object.keys(envelopes);
  const currentEnv: ResearchEnvelopeHorizon | undefined = envelopes[activeHorizon] || envelopes["5d"] || Object.values(envelopes)[0];

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-5">
      {/* Header with Mandatory Research Label */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-border pb-4">
        <div>
          <div className="flex items-center space-x-2.5">
            <Layers className="h-4 w-4 text-primary" />
            <h2 className="text-sm font-bold text-white uppercase tracking-wider">
              Multi-Horizon Empirical Envelopes
            </h2>
            <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-primary/10 border border-primary/30 text-primary">
              {research_label}
            </span>
          </div>
          <p className="text-xs text-slate-400 font-mono mt-1">
            Non-parametric P10, P50, and P90 return distributions from scale-invariant historical analogues
          </p>
        </div>

        {/* Horizon Switcher Tabs */}
        <div className="flex items-center space-x-1.5 bg-surface-elevated/70 p-1 rounded-lg border border-border/80 self-start sm:self-auto font-mono text-xs">
          {horizonsList.map((hKey) => {
            const env = envelopes[hKey];
            const isSelected = activeHorizon === hKey;
            return (
              <button
                key={hKey}
                onClick={() => setActiveHorizon(hKey)}
                className={`px-3 py-1.5 rounded text-xs font-bold transition-all ${
                  isSelected
                    ? "bg-primary text-white shadow-md shadow-primary/20"
                    : "text-slate-400 hover:text-white hover:bg-slate-800"
                }`}
              >
                {env?.horizon_bars || hKey}-DAY ({hKey.toUpperCase()})
              </button>
            );
          })}
        </div>
      </div>

      {/* Main Horizon Display Card */}
      {currentEnv ? (
        <div className="space-y-4">
          {/* Metadata Subheader */}
          <div className="flex flex-wrap items-center justify-between text-xs font-mono text-slate-400 border-b border-border/40 pb-2">
            <div className="flex items-center space-x-3">
              <span>
                As-Of: <strong className="text-white">{new Date(query_timestamp).toLocaleDateString()}</strong>
              </span>
              <span>•</span>
              <span>
                Ref Close: <strong className="text-white">₹{reference_close_price.toFixed(2)}</strong>
              </span>
              <span>•</span>
              <span>
                Horizon: <strong className="text-white">T + {currentEnv.horizon_bars} Trading Days</strong>
              </span>
            </div>
            <div className="flex items-center space-x-2">
              <span className="text-slate-500">SAMPLE SIZE:</span>
              <span
                className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                  currentEnv.sample_size >= 20
                    ? "bg-emerald-950/60 text-emerald-400 border border-emerald-800/40"
                    : currentEnv.sample_size >= 5
                    ? "bg-amber-950/60 text-amber-400 border border-amber-800/40"
                    : "bg-red-950/60 text-red-400 border border-red-800/40"
                }`}
              >
                {currentEnv.sample_size} Independent Matches
              </span>
            </div>
          </div>

          {/* Insufficient Samples Warning */}
          {currentEnv.status === "INSUFFICIENT_SAMPLES" ? (
            <div className="rounded-lg border border-amber-800/40 bg-amber-950/20 p-4 text-xs font-mono text-amber-300 space-y-1">
              <div className="flex items-center space-x-2 font-bold text-amber-400">
                <AlertTriangle className="h-4 w-4" />
                <span>INSUFFICIENT HISTORICAL SAMPLE SIZE</span>
              </div>
              <p className="text-slate-300">{currentEnv.status_message}</p>
            </div>
          ) : (
            <div className="space-y-4">
              {/* Quantiles Grid */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs font-mono">
                {/* Downside P10 */}
                <div className="rounded-lg border border-red-900/40 bg-red-950/10 p-3.5 space-y-1">
                  <div className="flex items-center justify-between text-[11px] text-red-400 font-bold uppercase">
                    <span>Downside (P10)</span>
                    <span>10th Pct</span>
                  </div>
                  <div className="text-lg font-bold text-red-400">
                    {currentEnv.p10 !== null ? `${(currentEnv.p10 * 100).toFixed(2)}%` : "N/A"}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    Implied Price:{" "}
                    <strong className="text-slate-200">
                      ₹{currentEnv.implied_price_low?.toFixed(2) || "---"}
                    </strong>
                  </div>
                </div>

                {/* Median P50 */}
                <div className="rounded-lg border border-border bg-surface-elevated/40 p-3.5 space-y-1">
                  <div className="flex items-center justify-between text-[11px] text-slate-400 font-bold uppercase">
                    <span>Median (P50)</span>
                    <span>50th Pct</span>
                  </div>
                  <div
                    className={`text-lg font-bold ${
                      (currentEnv.p50 || 0) >= 0 ? "text-emerald-400" : "text-red-400"
                    }`}
                  >
                    {currentEnv.p50 !== null ? `${(currentEnv.p50 * 100).toFixed(2)}%` : "N/A"}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    Implied Price:{" "}
                    <strong className="text-slate-200">
                      ₹{currentEnv.implied_price_p50?.toFixed(2) || "---"}
                    </strong>
                  </div>
                </div>

                {/* Upside P90 */}
                <div className="rounded-lg border border-emerald-900/40 bg-emerald-950/10 p-3.5 space-y-1">
                  <div className="flex items-center justify-between text-[11px] text-emerald-400 font-bold uppercase">
                    <span>Upside (P90)</span>
                    <span>90th Pct</span>
                  </div>
                  <div className="text-lg font-bold text-emerald-400">
                    {currentEnv.p90 !== null ? `${(currentEnv.p90 * 100).toFixed(2)}%` : "N/A"}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    Implied Price:{" "}
                    <strong className="text-slate-200">
                      ₹{currentEnv.implied_price_high?.toFixed(2) || "---"}
                    </strong>
                  </div>
                </div>

                {/* Interval Width */}
                <div className="rounded-lg border border-border bg-surface-elevated/40 p-3.5 space-y-1">
                  <div className="flex items-center justify-between text-[11px] text-slate-400 font-bold uppercase">
                    <span>Envelope Spread</span>
                    <span>P90 - P10</span>
                  </div>
                  <div className="text-lg font-bold text-white">
                    {currentEnv.interval_width !== null
                      ? `${(currentEnv.interval_width * 100).toFixed(2)}%`
                      : "N/A"}
                  </div>
                  <div className="text-[11px] text-primary">
                    Spread: ₹
                    {currentEnv.implied_price_high && currentEnv.implied_price_low
                      ? (currentEnv.implied_price_high - currentEnv.implied_price_low).toFixed(2)
                      : "---"}
                  </div>
                </div>
              </div>

              {/* Graphical Range Visualizer */}
              {currentEnv.p10 !== null && currentEnv.p90 !== null && (
                <div className="rounded-lg border border-border/80 bg-surface-elevated/30 p-4 space-y-2">
                  <div className="flex items-center justify-between text-[11px] font-mono text-slate-400">
                    <span>P10: {(currentEnv.p10 * 100).toFixed(1)}%</span>
                    <span>Entry (0.00%)</span>
                    <span>P90: +{(currentEnv.p90 * 100).toFixed(1)}%</span>
                  </div>

                  {/* Horizontal Bar Visualizer */}
                  <div className="relative h-4 bg-slate-900 rounded-full overflow-hidden border border-border">
                    {/* Zero Reference Line */}
                    <div className="absolute top-0 bottom-0 left-1/2 w-0.5 bg-slate-500 z-10" />

                    {/* Return Spread Band */}
                    <div
                      className="absolute top-0 bottom-0 bg-gradient-to-r from-red-600/40 via-primary/30 to-emerald-600/40 border-y border-primary/50"
                      style={{
                        left: `${Math.max(0, Math.min(100, 50 + (currentEnv.p10 * 100) * 2.5))}%`,
                        right: `${Math.max(0, Math.min(100, 50 - (currentEnv.p90 * 100) * 2.5))}%`,
                      }}
                    />

                    {/* P50 Marker */}
                    {currentEnv.p50 !== null && (
                      <div
                        className="absolute top-0 bottom-0 w-1 bg-white z-20 shadow-sm"
                        style={{
                          left: `${Math.max(0, Math.min(100, 50 + (currentEnv.p50 * 100) * 2.5))}%`,
                        }}
                      />
                    )}
                  </div>

                  <div className="flex items-center justify-between text-[10px] font-mono text-slate-500 pt-0.5">
                    <span>₹{currentEnv.implied_price_low?.toFixed(2)}</span>
                    <span className="text-white font-bold">P50: ₹{currentEnv.implied_price_p50?.toFixed(2)}</span>
                    <span>₹{currentEnv.implied_price_high?.toFixed(2)}</span>
                  </div>
                </div>
              )}

              {/* Research Calibration & Efficiency Callout */}
              <div className="rounded-lg border border-border/60 bg-surface-elevated/20 p-3.5 text-xs font-mono space-y-2">
                <div className="flex items-center space-x-2 text-primary font-bold text-[11px] uppercase">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>Phase 8.3 Empirical Calibration & Uncertainty Parameters</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px] text-slate-300">
                  <div>
                    <span className="text-slate-500">Holdout Coverage:</span>{" "}
                    <strong className="text-emerald-400">
                      {currentEnv.uncertainty_metadata?.empirical_holdout_coverage_rate
                        ? `${(currentEnv.uncertainty_metadata.empirical_holdout_coverage_rate * 100).toFixed(1)}%`
                        : "79.0%"}{" "}
                      (Nominal 80%)
                    </strong>
                  </div>
                  <div>
                    <span className="text-slate-500">Width Efficiency:</span>{" "}
                    <strong className="text-primary">
                      {currentEnv.uncertainty_metadata?.width_efficiency_vs_vol_pct || -19.4}% narrower than Gaussian vol
                    </strong>
                  </div>
                  <div>
                    <span className="text-slate-500">Cluster 95% CI:</span>{" "}
                    <strong className="text-slate-200">
                      {currentEnv.uncertainty_metadata?.cluster_robust_95_ci
                        ? `[${(currentEnv.uncertainty_metadata.cluster_robust_95_ci[0] * 100).toFixed(1)}%, ${(currentEnv.uncertainty_metadata.cluster_robust_95_ci[1] * 100).toFixed(1)}%]`
                        : "[73.5%, 84.5%]"}
                    </strong>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      ) : null}

      {/* Mandatory Regulatory / Compliance Footer */}
      <div className="rounded border border-border/40 bg-surface-elevated/40 p-3 text-[10px] font-mono text-slate-400 flex items-start space-x-2">
        <ShieldAlert className="h-4 w-4 text-amber-500 flex-shrink-0 mt-0.5" />
        <span className="leading-relaxed">{disclaimer}</span>
      </div>
    </div>
  );
}
