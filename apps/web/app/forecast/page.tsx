"use client";

import React, { useEffect, useState } from "react";
import {
  TrendingUp,
  Sliders,
  Search,
  ShieldAlert,
  Loader2,
  Percent,
  BarChart2,
  Info,
} from "lucide-react";
import {
  fetchInstruments,
  fetchInstrumentForecast,
  Instrument,
  ForecastResponse,
} from "@/lib/api";

export default function ForecastPage() {
  const [instruments, setInstruments] = useState<Instrument[]>([]);
  const [selectedInstId, setSelectedInstId] = useState<number | null>(null);
  const [timeframe, setTimeframe] = useState<string>("1d");
  const [minSimilarity, setMinSimilarity] = useState<number>(0.6);
  const [crossInstrument, setCrossInstrument] = useState<boolean>(false);

  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);

  useEffect(() => {
    fetchInstruments({ limit: 50 })
      .then((res) => {
        setInstruments(res.items);
        if (res.items.length > 0) {
          setSelectedInstId((curr) => (curr !== null ? curr : (res.items[0]?.id ?? null)));
        }
      })
      .catch((err) => setError(`Failed to load instruments: ${err.message}`));
  }, []);

  const handleComputeForecast = async () => {
    if (!selectedInstId) return;

    setLoading(true);
    setError(null);
    try {
      const res = await fetchInstrumentForecast(selectedInstId, {
        timeframe,
        crossInstrument,
        minSimilarity,
        topK: 20,
      });
      setForecast(res);
    } catch (err: any) {
      console.error("Forecast calculation failed:", err);
      setError(err.message || "Failed to derive historical analogue forecast.");
    } finally {
      setLoading(false);
    }
  };

  const selectedInst = instruments.find((i) => i.id === selectedInstId);

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <div className="inline-flex items-center space-x-2 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-medium text-primary font-mono mb-2">
          <span>EMPIRICAL DISTRIBUTION ENGINE</span>
          <span>•</span>
          <span>WILSON CONFIDENCE INTERVALS</span>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          Statistical Outcome Forecast
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Derives mathematical forward return distributions, quantiles, and uncertainty intervals from
          independent historical analogue setups.
        </p>
      </div>

      {/* Query Parameters */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
        <h2 className="text-sm font-semibold text-white uppercase font-mono tracking-wider flex items-center space-x-2">
          <Sliders className="h-4 w-4 text-primary" />
          <span>Forecast Model Parameters</span>
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs font-mono">
          <div>
            <label className="block text-slate-400 mb-1">TARGET ASSET</label>
            <select
              value={selectedInstId || ""}
              onChange={(e) => setSelectedInstId(Number(e.target.value))}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-white focus:outline-none focus:border-primary"
            >
              {instruments.map((inst) => (
                <option key={inst.id} value={inst.id}>
                  {inst.symbol} ({inst.exchange_code}) - {inst.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-slate-400 mb-1">TIMEFRAME</label>
            <select
              value={timeframe}
              onChange={(e) => setTimeframe(e.target.value)}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-white focus:outline-none focus:border-primary"
            >
              <option value="1d">1D (Daily)</option>
              <option value="1wk">1WK (Weekly)</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-400 mb-1">
              MIN SIMILARITY GATE: {Math.round(minSimilarity * 100)}%
            </label>
            <input
              type="range"
              min="0.4"
              max="0.85"
              step="0.05"
              value={minSimilarity}
              onChange={(e) => setMinSimilarity(parseFloat(e.target.value))}
              className="w-full h-2 bg-surface-elevated rounded-lg appearance-none cursor-pointer accent-primary mt-2"
            />
          </div>

          <div className="flex flex-col justify-end">
            <label className="flex items-center space-x-2 text-xs font-mono text-slate-300 cursor-pointer p-2 rounded bg-surface-elevated border border-border">
              <input
                type="checkbox"
                checked={crossInstrument}
                onChange={(e) => setCrossInstrument(e.target.checked)}
                className="rounded border-border text-primary focus:ring-primary"
              />
              <span>Cross-Instrument Pool</span>
            </label>
          </div>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-border">
          <div className="text-xs text-slate-500 font-mono">
            {selectedInst ? `Analyzing ${selectedInst.provider_ticker}` : "Select asset"}
          </div>
          <button
            onClick={handleComputeForecast}
            disabled={loading || !selectedInstId}
            className="flex items-center space-x-2 rounded-lg bg-primary hover:bg-primary-hover px-5 py-2 text-xs font-mono font-bold text-slate-950 transition-colors disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            <span>{loading ? "Synthesizing Distribution..." : "Generate Outcome Distribution"}</span>
          </button>
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="rounded-lg border border-red-900/50 bg-red-950/20 p-4 text-xs font-mono text-red-300">
          <div className="flex items-center space-x-2">
            <ShieldAlert className="h-4 w-4 text-red-400" />
            <span>{error}</span>
          </div>
        </div>
      )}

      {/* Forecast Table */}
      {forecast && (
        <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-border pb-4">
            <div>
              <h2 className="text-base font-bold text-white flex items-center space-x-2">
                <BarChart2 className="h-5 w-5 text-emerald-400" />
                <span>
                  {forecast.query_symbol} ({forecast.query_exchange}) Forward Return Distributions
                </span>
              </h2>
              <p className="text-xs text-slate-400 font-mono mt-1">
                Derived from {forecast.independent_samples} independent historical matches (≥ {Math.round(minSimilarity * 100)}% similarity)
              </p>
            </div>
            <span className="rounded bg-surface-elevated px-2 py-1 text-xs font-mono text-primary border border-border self-start sm:self-auto">
              {forecast.timeframe.toUpperCase()}
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="border-b border-border bg-surface-elevated uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-3">Horizon</th>
                  <th className="px-4 py-3">Sample (N)</th>
                  <th className="px-4 py-3">Median Return</th>
                  <th className="px-4 py-3">Mean Return (95% CI)</th>
                  <th className="px-4 py-3">Positive % (Wilson 95% CI)</th>
                  <th className="px-4 py-3">Quantiles (P10 / P50 / P90)</th>
                  <th className="px-4 py-3">Excursions (Avg MFE / MAE)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {Object.entries(forecast.horizons).map(([hKey, hStat]) => {
                  const hasSamples = hStat.sample_size > 0;
                  const medianRet = hStat.median_return != null ? (hStat.median_return * 100).toFixed(2) : "N/A";
                  const meanRet = hStat.mean_return != null ? (hStat.mean_return * 100).toFixed(2) : "N/A";
                  const posPct =
                    hStat.positive_outcome_fraction != null
                      ? `${(hStat.positive_outcome_fraction * 100).toFixed(1)}%`
                      : "N/A";

                  const ciWilson = hStat.positive_outcome_ci_95
                    ? `[${(hStat.positive_outcome_ci_95[0] * 100).toFixed(0)}%, ${(hStat.positive_outcome_ci_95[1] * 100).toFixed(0)}%]`
                    : "";

                  const p10 = hStat.quantiles["p10"] != null ? (Number(hStat.quantiles["p10"]) * 100).toFixed(1) : "-";
                  const p50 = hStat.quantiles["p50"] != null ? (Number(hStat.quantiles["p50"]) * 100).toFixed(1) : "-";
                  const p90 = hStat.quantiles["p90"] != null ? (Number(hStat.quantiles["p90"]) * 100).toFixed(1) : "-";

                  const mfe = hStat.mean_mfe != null ? `+${(hStat.mean_mfe * 100).toFixed(1)}%` : "-";
                  const mae = hStat.mean_mae != null ? `${(hStat.mean_mae * 100).toFixed(1)}%` : "-";

                  return (
                    <tr key={hKey} className="hover:bg-surface-elevated transition-colors">
                      <td className="px-4 py-3 font-bold text-white">T + {hKey} BARS</td>
                      <td className="px-4 py-3 text-slate-300">{hStat.sample_size}</td>
                      <td className={`px-4 py-3 font-bold ${Number(hStat.median_return) >= 0 ? "text-emerald-400" : "text-red-400"}`}>
                        {hasSamples ? `${medianRet}%` : "N/A"}
                      </td>
                      <td className="px-4 py-3 text-slate-300">
                        {hasSamples ? `${meanRet}%` : "N/A"}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center space-x-2">
                          <span className="font-bold text-white">{posPct}</span>
                          <span className="text-[10px] text-slate-500">{ciWilson}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-slate-400">
                        {hasSamples ? `${p10}% / ${p50}% / ${p90}%` : "N/A"}
                      </td>
                      <td className="px-4 py-3 text-slate-400">
                        <span className="text-emerald-400/90">{mfe}</span> /{" "}
                        <span className="text-red-400/90">{mae}</span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Compliance & Regulatory Disclaimer */}
          <div className="rounded border border-border bg-surface-elevated/40 p-4 text-xs font-mono space-y-1">
            <span className="text-amber-400 font-bold">COMPLIANCE PROTOCOL:</span>
            <p className="text-slate-400">{forecast.regulatory_disclaimer}</p>
          </div>
        </div>
      )}

      {/* Empty State before search */}
      {!forecast && !loading && !error && (
        <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-surface/50 p-16 text-center shadow-inner">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-surface-elevated text-primary mb-4 border border-border">
            <TrendingUp className="h-6 w-6" />
          </div>
          <h3 className="text-base font-bold text-white">Select an Asset to Generate Forecast</h3>
          <p className="mt-2 max-w-xl text-xs leading-relaxed text-slate-400">
            ECHO computes exact outcome percentiles and Wilson score uncertainty intervals across matching
            historical windows. Click <strong className="text-slate-200">Generate Outcome Distribution</strong> above.
          </p>
        </div>
      )}
    </div>
  );
}
