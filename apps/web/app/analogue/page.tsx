"use client";

import React, { useEffect, useState } from "react";
import {
  Search,
  History,
  Filter,
  Info,
  ShieldAlert,
  Loader2,
  TrendingUp,
  Percent,
  Layers,
  ArrowUpRight,
  ArrowDownRight,
  Sliders,
} from "lucide-react";
import {
  fetchInstruments,
  fetchInstrumentAnalysis,
  fetchInstrumentAnalogues,
  fetchInstrumentForecast,
  fetchInstrumentResearchEnvelopes,
  Instrument,
  FeatureAnalysisResponse,
  AnalogueSearchResponse,
  ForecastResponse,
  MultiHorizonEnvelopesResponse,
} from "@/lib/api";
import { ResearchEnvelopesCard } from "@/components/ResearchEnvelopesCard";

export default function AnalogueExplorerPage() {
  const [instruments, setInstruments] = useState<Instrument[]>([]);
  const [selectedInstId, setSelectedInstId] = useState<number | null>(null);
  const [timeframe, setTimeframe] = useState<string>("1d");
  const [minSimilarity, setMinSimilarity] = useState<number>(0.6);
  const [crossInstrument, setCrossInstrument] = useState<boolean>(false);
  const [topK, setTopK] = useState<number>(15);

  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [analysis, setAnalysis] = useState<FeatureAnalysisResponse | null>(null);
  const [searchResult, setSearchResult] = useState<AnalogueSearchResponse | null>(null);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [envelopes, setEnvelopes] = useState<MultiHorizonEnvelopesResponse | null>(null);

  // Load available instruments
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

  const handleExecuteSearch = async () => {
    if (!selectedInstId) return;

    setLoading(true);
    setError(null);

    try {
      const [analysisData, analoguesData, forecastData, envelopesData] = await Promise.all([
        fetchInstrumentAnalysis(selectedInstId, timeframe),
        fetchInstrumentAnalogues(selectedInstId, {
          timeframe,
          crossInstrument,
          minSimilarity,
          topK,
        }),
        fetchInstrumentForecast(selectedInstId, {
          timeframe,
          crossInstrument,
          minSimilarity,
          topK,
        }),
        fetchInstrumentResearchEnvelopes(selectedInstId, {
          timeframe,
          crossInstrument,
          minSimilarity,
          topK,
        }).catch(() => null),
      ]);

      setAnalysis(analysisData);
      setSearchResult(analoguesData);
      setForecast(forecastData);
      setEnvelopes(envelopesData);
    } catch (err: any) {
      console.error("Analogue search failed:", err);
      setError(err.message || "Failed to execute historical analogue retrieval.");
      setAnalysis(null);
      setSearchResult(null);
      setForecast(null);
      setEnvelopes(null);
    } finally {
      setLoading(false);
    }
  };

  const selectedInst = instruments.find((i) => i.id === selectedInstId);

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div>
        <div className="inline-flex items-center space-x-2 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-medium text-primary font-mono mb-2">
          <span>ANALOGUE ENGINE ACTIVE</span>
          <span>•</span>
          <span>PROMPT 2/4 OPERATIONAL</span>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          Historical Analogue Explorer
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Deterministic similarity retrieval: vectorizes scale-invariant market states, applies temporal
          de-overlapping, and computes empirical forward outcome distributions.
        </p>
      </div>

      {/* Query Configuration Form */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
        <h2 className="text-sm font-semibold text-white uppercase font-mono tracking-wider flex items-center space-x-2">
          <Filter className="h-4 w-4 text-primary" />
          <span>Analogue Search Criteria</span>
        </h2>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {/* Target Instrument */}
          <div>
            <label className="block text-xs font-mono text-slate-400 mb-1">TARGET INSTRUMENT</label>
            <select
              value={selectedInstId || ""}
              onChange={(e) => setSelectedInstId(Number(e.target.value))}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-primary"
            >
              {instruments.map((inst) => (
                <option key={inst.id} value={inst.id}>
                  {inst.symbol} ({inst.exchange_code}) - {inst.name}
                </option>
              ))}
            </select>
          </div>

          {/* Timeframe */}
          <div>
            <label className="block text-xs font-mono text-slate-400 mb-1">TIMEFRAME</label>
            <select
              value={timeframe}
              onChange={(e) => setTimeframe(e.target.value)}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-primary"
            >
              <option value="1d">1D (Daily Candles)</option>
              <option value="1wk">1WK (Weekly Candles)</option>
            </select>
          </div>

          {/* Min Similarity */}
          <div>
            <label className="block text-xs font-mono text-slate-400 mb-1">
              MIN SIMILARITY: {Math.round(minSimilarity * 100)}%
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

          {/* Cross Instrument Toggle */}
          <div className="flex flex-col justify-end">
            <label className="flex items-center space-x-2 text-xs font-mono text-slate-300 cursor-pointer p-2 rounded bg-surface-elevated border border-border">
              <input
                type="checkbox"
                checked={crossInstrument}
                onChange={(e) => setCrossInstrument(e.target.checked)}
                className="rounded border-border text-primary focus:ring-primary"
              />
              <span>Cross-Instrument Match</span>
            </label>
          </div>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-border">
          <div className="text-xs text-slate-500 font-mono">
            {selectedInst ? `Evaluating ${selectedInst.provider_ticker}` : "Select instrument"}
          </div>
          <button
            onClick={handleExecuteSearch}
            disabled={loading || !selectedInstId}
            className="flex items-center space-x-2 rounded-lg bg-primary hover:bg-primary-hover px-5 py-2 text-xs font-mono font-bold text-slate-950 transition-colors disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            <span>{loading ? "Searching Historical States..." : "Execute Analogue Search"}</span>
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

      {/* Query Market State Analysis Card */}
      {analysis && (
        <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
          <div className="flex items-center justify-between border-b border-border pb-3">
            <div>
              <h2 className="text-base font-bold text-white">Current Market State Features</h2>
              <p className="text-xs text-slate-400 font-mono">
                Query Bar: {new Date(analysis.query_timestamp).toUTCString()} • Close: {analysis.close_price}
              </p>
            </div>
            <span className="rounded bg-surface-elevated px-2.5 py-1 text-xs font-mono text-primary border border-border">
              {analysis.symbol} : {analysis.timeframe.toUpperCase()}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs font-mono">
            <div className="rounded border border-border bg-surface-elevated/40 p-3">
              <span className="text-slate-500">1-BAR RETURN</span>
              <div className="text-sm font-bold text-white mt-1">
                {analysis.features["ret_1"] !== null
                  ? `${(Number(analysis.features["ret_1"]) * 100).toFixed(2)}%`
                  : "N/A"}
              </div>
            </div>

            <div className="rounded border border-border bg-surface-elevated/40 p-3">
              <span className="text-slate-500">5-BAR RETURN</span>
              <div className="text-sm font-bold text-white mt-1">
                {analysis.features["ret_5"] !== null
                  ? `${(Number(analysis.features["ret_5"]) * 100).toFixed(2)}%`
                  : "N/A"}
              </div>
            </div>

            <div className="rounded border border-border bg-surface-elevated/40 p-3">
              <span className="text-slate-500">REL VOLUME (20)</span>
              <div className="text-sm font-bold text-amber-300 mt-1">
                {analysis.features["rel_volume"] !== null
                  ? `${Number(analysis.features["rel_volume"]).toFixed(2)}x`
                  : "N/A"}
              </div>
            </div>

            <div className="rounded border border-border bg-surface-elevated/40 p-3">
              <span className="text-slate-500">VOL SURPRISE (Z)</span>
              <div className="text-sm font-bold text-white mt-1">
                {analysis.features["volume_surprise"] !== null
                  ? Number(analysis.features["volume_surprise"]).toFixed(2)
                  : "N/A"}
              </div>
            </div>

            <div className="rounded border border-border bg-surface-elevated/40 p-3">
              <span className="text-slate-500">VOLATILITY (20)</span>
              <div className="text-sm font-bold text-white mt-1">
                {analysis.features["volatility"] !== null
                  ? `${(Number(analysis.features["volatility"]) * 100).toFixed(2)}%`
                  : "N/A"}
              </div>
            </div>

            <div className="rounded border border-border bg-surface-elevated/40 p-3">
              <span className="text-slate-500">SMA 20 DISTANCE</span>
              <div className="text-sm font-bold text-white mt-1">
                {analysis.features["dist_sma20"] !== null
                  ? `${(Number(analysis.features["dist_sma20"]) * 100).toFixed(2)}%`
                  : "N/A"}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Multi-Horizon Research Envelopes (Phase 8.3 Integration) */}
      {(envelopes || loading) && (
        <ResearchEnvelopesCard envelopesData={envelopes} loading={loading} />
      )}

      {/* Outcome Distributions Table */}
      {forecast && (
        <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-border pb-4">
            <div>
              <h2 className="text-base font-bold text-white flex items-center space-x-2">
                <TrendingUp className="h-5 w-5 text-emerald-400" />
                <span>Empirical Forward Outcome Distributions</span>
              </h2>
              <p className="text-xs text-slate-400 font-mono mt-1">
                Evaluated {searchResult?.total_candidates_evaluated || 0} historical windows •{" "}
                {forecast.independent_samples} independent de-overlapped observations
              </p>
            </div>
            <div className="text-xs font-mono text-slate-400">
              Threshold: ≥ {Math.round(minSimilarity * 100)}% Similarity
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="border-b border-border bg-surface-elevated uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-3">Forward Horizon</th>
                  <th className="px-4 py-3">Samples (Indep)</th>
                  <th className="px-4 py-3">Median Return</th>
                  <th className="px-4 py-3">Mean Return (95% CI)</th>
                  <th className="px-4 py-3">Positive % (Wilson 95% CI)</th>
                  <th className="px-4 py-3">Quantiles (P10 / P50 / P90)</th>
                  <th className="px-4 py-3">Avg MFE / MAE</th>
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

          {/* Compliance Disclaimer */}
          <div className="mt-4 rounded border border-border bg-surface-elevated/40 p-3 text-[11px] text-slate-400 font-mono">
            <span className="font-bold text-slate-300">STATISTICAL PROTOCOL:</span> {forecast.regulatory_disclaimer}
          </div>
        </div>
      )}

      {/* Analogue Matches List Table */}
      {searchResult && searchResult.matches.length > 0 && (
        <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
          <div className="flex items-center justify-between border-b border-border pb-3">
            <h2 className="text-base font-bold text-white">Top Historical Matches</h2>
            <div className="text-xs font-mono text-slate-400">
              Showing top {searchResult.matches.length} candidates (sorted by similarity)
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="border-b border-border bg-surface-elevated uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-3">Match Date (UTC)</th>
                  <th className="px-4 py-3">Instrument</th>
                  <th className="px-4 py-3">Similarity</th>
                  <th className="px-4 py-3">Distance</th>
                  <th className="px-4 py-3">Independence</th>
                  <th className="px-4 py-3">Forward Returns (T+1 / T+5 / T+10 / T+20)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {searchResult.matches.map((m) => {
                  const ret1 = m.forward_returns["1"] !== null ? `${(m.forward_returns["1"] * 100).toFixed(1)}%` : "-";
                  const ret5 = m.forward_returns["5"] !== null ? `${(m.forward_returns["5"] * 100).toFixed(1)}%` : "-";
                  const ret10 = m.forward_returns["10"] !== null ? `${(m.forward_returns["10"] * 100).toFixed(1)}%` : "-";
                  const ret20 = m.forward_returns["20"] !== null ? `${(m.forward_returns["20"] * 100).toFixed(1)}%` : "-";

                  return (
                    <tr key={m.match_id} className="hover:bg-surface-elevated transition-colors">
                      <td className="px-4 py-3 text-slate-300">
                        {new Date(m.window_end_timestamp).toISOString().split("T")[0]}
                      </td>
                      <td className="px-4 py-3 font-bold text-white">
                        {m.symbol} <span className="text-slate-500 font-normal">({m.exchange_code})</span>
                      </td>
                      <td className="px-4 py-3 font-bold text-primary">
                        {(m.similarity_score * 100).toFixed(1)}%
                      </td>
                      <td className="px-4 py-3 text-slate-400">{m.weighted_distance.toFixed(3)}</td>
                      <td className="px-4 py-3">
                        {m.is_independent ? (
                          <span className="rounded bg-emerald-950/60 px-2 py-0.5 text-[10px] font-semibold text-emerald-400 border border-emerald-800/40">
                            INDEPENDENT
                          </span>
                        ) : (
                          <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-semibold text-slate-500 border border-border">
                            OVERLAPPED
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-slate-300">
                        {ret1} / {ret5} / {ret10} / {ret20}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Initial Empty State before search */}
      {!analysis && !loading && !error && (
        <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-surface/50 p-16 text-center shadow-inner">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-surface-elevated text-primary mb-4 border border-border">
            <History className="h-6 w-6" />
          </div>
          <h3 className="text-base font-bold text-white">Historical Analogue Engine Ready</h3>
          <p className="mt-2 max-w-xl text-xs leading-relaxed text-slate-400">
            Select an instrument above and click <strong className="text-slate-200">Execute Analogue Search</strong>.
            The engine will extract normalized returns, volume surprise, volatility, ATR movement, and candle
            geometry to discover statistically matching historical regimes without lookahead leakage.
          </p>
        </div>
      )}
    </div>
  );
}
