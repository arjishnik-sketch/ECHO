"use client";

import React, { useEffect, useState, useCallback, useRef } from "react";
import Link from "next/link";
import {
  SlidersHorizontal,
  Play,
  RotateCcw,
  StopCircle,
  Filter,
  Layers,
  Activity,
  Search,
  CheckCircle2,
  AlertCircle,
  TrendingUp,
  TrendingDown,
  Zap,
  BarChart2,
  Clock,
  ExternalLink,
  ChevronRight,
  X,
  Loader2,
  ShieldAlert,
  Info,
} from "lucide-react";
import {
  fetchScannerCoverage,
  createScannerRun,
  fetchScannerRuns,
  fetchScannerRun,
  cancelScannerRun,
  fetchScannerResults,
  fetchCrossMarketAnalogues,
  ScannerCoverageReport,
  ScannerRunRead,
  ScannerResultRead,
  ScannerResultsListResponse,
  CrossMarketAnalogueResponse,
  ScannerConditionsPayload,
} from "@/lib/api";
import { useProvider } from "@/context/ProviderContext";
import { MovementBadge } from "@/components/MovementBadge";
import { DataProvenanceBadge } from "@/components/DataProvenanceBadge";

export default function MarketScannerPage() {
  const { selectedProvider, activeProvider, feedStatus } = useProvider();

  // Coverage and recent runs
  const [coverage, setCoverage] = useState<ScannerCoverageReport | null>(null);
  const [recentRuns, setRecentRuns] = useState<ScannerRunRead[]>([]);
  const [activeRun, setActiveRun] = useState<ScannerRunRead | null>(null);

  // Results
  const [resultsData, setResultsData] = useState<ScannerResultsListResponse | null>(null);
  const [loadingResults, setLoadingResults] = useState<boolean>(false);
  const [selectedCategory, setSelectedCategory] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [minScore, setMinScore] = useState<number>(0);

  // Scan configuration
  const [exchange, setExchange] = useState<string>("ALL");
  const [maxInstruments, setMaxInstruments] = useState<number>(50);
  const [batchSize, setBatchSize] = useState<number>(25);

  // Conditions checkboxes
  const [condAboveSma20, setCondAboveSma20] = useState<boolean>(true);
  const [condAboveSma50, setCondAboveSma50] = useState<boolean>(false);
  const [condAboveSma200, setCondAboveSma200] = useState<boolean>(false);
  const [condBullishAlignment, setCondBullishAlignment] = useState<boolean>(false);
  const [condGoldenCross, setCondGoldenCross] = useState<boolean>(false);

  const [condRsiOversold, setCondRsiOversold] = useState<boolean>(false);
  const [condRsiOverbought, setCondRsiOverbought] = useState<boolean>(false);
  const [condRsiBullishCross, setCondRsiBullishCross] = useState<boolean>(false);
  const [condMacdBullishCross, setCondMacdBullishCross] = useState<boolean>(false);

  const [condElevatedVolume, setCondElevatedVolume] = useState<boolean>(false);
  const [condVolumeSpike, setCondVolumeSpike] = useState<boolean>(false);

  const [condBreakout20dHigh, setCondBreakout20dHigh] = useState<boolean>(false);
  const [condBreakdown20dLow, setCondBreakdown20dLow] = useState<boolean>(false);

  const [condVolatilityExpansion, setCondVolatilityExpansion] = useState<boolean>(false);
  const [condRequireAnalogues, setCondRequireAnalogues] = useState<boolean>(false);

  // Launch state
  const [isLaunching, setIsLaunching] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Cross-Market Analogue Drawer State
  const [analogueTarget, setAnalogueTarget] = useState<ScannerResultRead | null>(null);
  const [analogueData, setAnalogueData] = useState<CrossMarketAnalogueResponse | null>(null);
  const [loadingAnalogue, setLoadingAnalogue] = useState<boolean>(false);

  // Load coverage & recent runs on mount
  const loadInitialData = useCallback(async () => {
    try {
      const [cov, runs] = await Promise.all([
        fetchScannerCoverage().catch(() => null),
        fetchScannerRuns(5).catch(() => []),
      ]);
      if (cov) setCoverage(cov);
      setRecentRuns(runs);
      if (runs.length > 0) {
        setActiveRun(runs[0]);
      }
    } catch (err: any) {
      setError(err.message || "Failed to load scanner telemetry");
    }
  }, []);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  // Load results whenever activeRun or category filter changes
  const loadResults = useCallback(async (runId: string) => {
    setLoadingResults(true);
    try {
      const res = await fetchScannerResults({
        runId,
        condition: selectedCategory !== "ALL" ? selectedCategory : undefined,
        minScore: minScore > 0 ? minScore : undefined,
        page: 1,
        pageSize: 50,
      });
      setResultsData(res);
    } catch (err: any) {
      console.error("Failed to fetch scanner results:", err);
    } finally {
      setLoadingResults(false);
    }
  }, [selectedCategory, minScore]);

  useEffect(() => {
    if (activeRun?.id) {
      loadResults(activeRun.id);
    }
  }, [activeRun?.id, loadResults]);

  // Polling for in-progress scan
  useEffect(() => {
    if (!activeRun || activeRun.status === "COMPLETED" || activeRun.status === "CANCELLED" || activeRun.status === "FAILED") {
      return;
    }

    const interval = setInterval(async () => {
      try {
        const updated = await fetchScannerRun(activeRun.id);
        setActiveRun(updated);
        if (updated.status === "COMPLETED" || updated.status === "CANCELLED") {
          loadResults(updated.id);
          const runs = await fetchScannerRuns(5);
          setRecentRuns(runs);
        }
      } catch (err) {
        console.error("Failed to poll scan status:", err);
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [activeRun, loadResults]);

  // Launch a new market scan
  const handleLaunchScan = async () => {
    setIsLaunching(true);
    setError(null);

    const conditionsPayload: ScannerConditionsPayload = {
      trend: {
        above_sma20: condAboveSma20,
        above_sma50: condAboveSma50,
        above_sma200: condAboveSma200,
        bullish_alignment: condBullishAlignment,
        golden_cross: condGoldenCross,
      },
      momentum: {
        rsi_oversold: condRsiOversold ? 30.0 : null,
        rsi_overbought: condRsiOverbought ? 70.0 : null,
        rsi_bullish_cross_50: condRsiBullishCross,
        macd_bullish_cross: condMacdBullishCross,
      },
      volume: {
        min_relative_volume: condElevatedVolume ? 1.5 : null,
        volume_spike_threshold: condVolumeSpike ? 2.0 : null,
      },
      breakout: {
        breakout_20d_high: condBreakout20dHigh,
        breakdown_20d_low: condBreakdown20dLow,
      },
      volatility: {
        volatility_expansion: condVolatilityExpansion,
      },
      analogue: {
        require_analogues: condRequireAnalogues,
        min_similarity: 0.65,
        min_matches: 3,
      },
    };

    try {
      const newRun = await createScannerRun({
        exchange,
        timeframe: "1d",
        batch_size: batchSize,
        max_instruments: maxInstruments > 0 ? maxInstruments : null,
        conditions: conditionsPayload,
        provider: selectedProvider,
      });
      setActiveRun(newRun);
      setRecentRuns((prev) => [newRun, ...prev.slice(0, 4)]);
    } catch (err: any) {
      setError(err.message || "Failed to trigger market scan");
    } finally {
      setIsLaunching(false);
    }
  };

  // Cancel in-progress scan
  const handleCancelScan = async () => {
    if (!activeRun) return;
    try {
      const cancelled = await cancelScannerRun(activeRun.id);
      setActiveRun(cancelled);
    } catch (err: any) {
      setError(err.message || "Failed to cancel run");
    }
  };

  // Open Cross-Market Analogue Drawer
  const handleOpenCrossMarket = async (result: ScannerResultRead) => {
    setAnalogueTarget(result);
    setLoadingAnalogue(true);
    setAnalogueData(null);
    try {
      const data = await fetchCrossMarketAnalogues(result.instrument_id, {
        timeframe: "1d",
        minSimilarity: 0.55,
        topK: 15,
      });
      setAnalogueData(data);
    } catch (err: any) {
      console.error("Failed to load cross-market analogues:", err);
    } finally {
      setLoadingAnalogue(false);
    }
  };

  // Filtered results list (search query)
  const displayedResults = (resultsData?.results || []).filter((r) => {
    if (!searchQuery) return true;
    const q = searchQuery.toLowerCase();
    return (
      r.symbol.toLowerCase().includes(q) ||
      r.exchange_code.toLowerCase().includes(q) ||
      r.matched_conditions.some((c) => c.toLowerCase().includes(q))
    );
  });

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-border pb-4">
        <div>
          <div className="flex items-center space-x-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-teal-500/10 text-teal border border-teal/20">
              <SlidersHorizontal className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
                Market Scanner & Cross-Market Analogues
              </h1>
              <p className="text-xs text-slate-400 mt-0.5">
                Multi-factor universe condition scanning, breakout detection, and scale-invariant analogue confluence.
              </p>
            </div>
          </div>
        </div>

        {/* Operational Status Badges */}
        <div className="flex items-center space-x-3">
          <DataProvenanceBadge
            providerName={activeProvider?.name || "Yahoo Finance"}
            feedStatus={feedStatus}
            label="Feed"
          />
        </div>
      </div>

      {/* Universe Coverage & Capabilities Strip */}
      {coverage && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
          <div className="rounded-lg border border-border bg-surface p-3 space-y-1">
            <span className="text-[10px] uppercase text-slate-500">INDEXED UNIVERSE</span>
            <div className="text-base font-bold text-white tabular-nums">
              {coverage.total_universe} Instruments
            </div>
            <div className="text-[10px] text-slate-400">
              NSE: {coverage.exchanges["NSE"] || 0} • BSE: {coverage.exchanges["BSE"] || 0}
            </div>
          </div>

          <div className="rounded-lg border border-border bg-surface p-3 space-y-1">
            <span className="text-[10px] uppercase text-slate-500">DAILY ELIGIBILITY</span>
            <div className="text-base font-bold text-teal tabular-nums">
              {coverage.eligible_daily} Verified
            </div>
            <div className="text-[10px] text-slate-400">50+ Bar Clean History Gate</div>
          </div>

          <div className="rounded-lg border border-border bg-surface p-3 space-y-1">
            <span className="text-[10px] uppercase text-slate-500">INTRADAY SCANNING</span>
            <div className="text-base font-bold text-slate-400">
              {feedStatus === "REAL_TIME" ? "Enabled (NSE/BSE)" : "Offline (Requires WSS)"}
            </div>
            <div className="text-[10px] text-slate-500">
              {feedStatus === "REAL_TIME" ? "Live tick aggregation" : "Delayed historical daily mode"}
            </div>
          </div>

          <div className="rounded-lg border border-border bg-surface p-3 space-y-1">
            <span className="text-[10px] uppercase text-slate-500">LAST SCAN AUDIT</span>
            <div className="text-base font-bold text-white tabular-nums truncate">
              {coverage.last_scanned_at
                ? new Date(coverage.last_scanned_at).toLocaleTimeString()
                : "None Executed"}
            </div>
            <div className="text-[10px] text-slate-400 truncate">
              {coverage.last_scanned_at ? new Date(coverage.last_scanned_at).toLocaleDateString() : "Standby"}
            </div>
          </div>
        </div>
      )}

      {/* Error Banner */}
      {error && (
        <div className="rounded-lg border border-red-900/50 bg-red-950/20 p-4 text-xs font-mono text-red-300 flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <ShieldAlert className="h-4 w-4 text-red-400 shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="text-slate-400 hover:text-white">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Scanner Controls & Configuration Drawer */}
      <div className="rounded-xl border border-border bg-surface p-5 shadow-xl space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border pb-4">
          <div className="flex items-center space-x-2">
            <Filter className="h-4 w-4 text-primary" />
            <h2 className="text-sm font-bold text-white uppercase tracking-wider font-mono">
              Scan Condition Criteria & Parameters
            </h2>
          </div>

          {/* Target Exchange & Cap Controls */}
          <div className="flex flex-wrap items-center gap-3 text-xs font-mono">
            <div className="flex items-center space-x-1.5">
              <span className="text-slate-400">EXCHANGE:</span>
              <select
                value={exchange}
                onChange={(e) => setExchange(e.target.value)}
                className="rounded border border-border bg-surface-elevated px-2.5 py-1 text-white font-mono focus:border-primary focus:outline-none"
              >
                <option value="ALL">ALL EXCHANGES</option>
                <option value="NSE">NSE (India)</option>
                <option value="BSE">BSE (India)</option>
                <option value="NASDAQ">NASDAQ (US)</option>
                <option value="NYSE">NYSE (US)</option>
              </select>
            </div>

            <div className="flex items-center space-x-1.5">
              <span className="text-slate-400">MAX INSTRUMENTS:</span>
              <select
                value={maxInstruments}
                onChange={(e) => setMaxInstruments(Number(e.target.value))}
                className="rounded border border-border bg-surface-elevated px-2.5 py-1 text-white font-mono focus:border-primary focus:outline-none"
              >
                <option value={25}>25 (Fast Sample)</option>
                <option value={50}>50 (Standard)</option>
                <option value={100}>100 (Deep Scan)</option>
                <option value={500}>500 (Full Universe)</option>
              </select>
            </div>
          </div>
        </div>

        {/* Condition Checkboxes Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs font-mono">
          {/* Trend Group */}
          <div className="rounded-lg border border-border/80 bg-surface-elevated/30 p-3.5 space-y-2">
            <span className="text-[10px] text-teal font-bold uppercase tracking-wider block">
              1. Trend Structure
            </span>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condAboveSma20}
                onChange={(e) => setCondAboveSma20(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>Price &gt; SMA 20</span>
            </label>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condAboveSma50}
                onChange={(e) => setCondAboveSma50(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>Price &gt; SMA 50</span>
            </label>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condBullishAlignment}
                onChange={(e) => setCondBullishAlignment(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>Bullish Alignment (20 &gt; 50 &gt; 200)</span>
            </label>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condGoldenCross}
                onChange={(e) => setCondGoldenCross(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>Golden Cross (50 x 200)</span>
            </label>
          </div>

          {/* Momentum Group */}
          <div className="rounded-lg border border-border/80 bg-surface-elevated/30 p-3.5 space-y-2">
            <span className="text-[10px] text-sky-400 font-bold uppercase tracking-wider block">
              2. Momentum Shifts
            </span>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condRsiOversold}
                onChange={(e) => setCondRsiOversold(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>RSI (14) Oversold (&le; 30)</span>
            </label>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condRsiOverbought}
                onChange={(e) => setCondRsiOverbought(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>RSI (14) Overbought (&ge; 70)</span>
            </label>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condRsiBullishCross}
                onChange={(e) => setCondRsiBullishCross(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>RSI Cross Above 50.0</span>
            </label>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condMacdBullishCross}
                onChange={(e) => setCondMacdBullishCross(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>MACD Bullish Signal Cross</span>
            </label>
          </div>

          {/* Volume & Breakout Group */}
          <div className="rounded-lg border border-border/80 bg-surface-elevated/30 p-3.5 space-y-2">
            <span className="text-[10px] text-amber-400 font-bold uppercase tracking-wider block">
              3. Volume & Breakout
            </span>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condElevatedVolume}
                onChange={(e) => setCondElevatedVolume(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>Elevated Volume (&ge; 1.5x 20d)</span>
            </label>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condVolumeSpike}
                onChange={(e) => setCondVolumeSpike(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>Volume Spike (&ge; 2.0x 20d)</span>
            </label>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condBreakout20dHigh}
                onChange={(e) => setCondBreakout20dHigh(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>Breakout 20-Day High</span>
            </label>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condBreakdown20dLow}
                onChange={(e) => setCondBreakdown20dLow(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>Breakdown 20-Day Low</span>
            </label>
          </div>

          {/* Volatility & Analogue Group */}
          <div className="rounded-lg border border-border/80 bg-surface-elevated/30 p-3.5 space-y-2">
            <span className="text-[10px] text-emerald-400 font-bold uppercase tracking-wider block">
              4. Volatility & Analogue
            </span>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condVolatilityExpansion}
                onChange={(e) => setCondVolatilityExpansion(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>Volatility Expansion (ATR 14 &gt; 1.25x)</span>
            </label>
            <label className="flex items-center space-x-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={condRequireAnalogues}
                onChange={(e) => setCondRequireAnalogues(e.target.checked)}
                className="rounded border-border bg-surface text-teal focus:ring-0"
              />
              <span>Confirmed Analogues (&ge; 3, Sim &ge; 0.65)</span>
            </label>
            <p className="text-[11px] text-slate-500 pt-1 font-sans">
              Analogue checks compute multi-factor pattern similarity against historical episodes.
            </p>
          </div>
        </div>

        {/* Action Button */}
        <div className="flex items-center justify-between pt-2 border-t border-border">
          <div className="text-xs font-mono text-slate-400">
            <span>Provider: </span>
            <strong className="text-white">{selectedProvider.toUpperCase()}</strong>
            <span className="ml-2 text-slate-500">• Daily completed bar analysis</span>
          </div>

          <div className="flex items-center space-x-3">
            {activeRun && activeRun.status === "IN_PROGRESS" && (
              <button
                onClick={handleCancelScan}
                className="flex items-center space-x-1.5 rounded-lg border border-red-800 bg-red-950/60 px-3.5 py-2 text-xs font-mono font-bold text-red-400 hover:bg-red-900/60 transition-colors"
              >
                <StopCircle className="h-4 w-4" />
                <span>Cancel Scan</span>
              </button>
            )}

            <button
              onClick={handleLaunchScan}
              disabled={isLaunching || activeRun?.status === "IN_PROGRESS"}
              className="flex items-center space-x-2 rounded-lg bg-teal hover:bg-teal-dark px-4 py-2 text-xs font-mono font-bold text-slate-950 shadow transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isLaunching || activeRun?.status === "IN_PROGRESS" ? (
                <Loader2 className="h-4 w-4 animate-spin text-slate-950" />
              ) : (
                <Play className="h-4 w-4 fill-current" />
              )}
              <span>{activeRun?.status === "IN_PROGRESS" ? "Scan In Progress..." : "Execute Market Scan"}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Active Run Telemetry & Progress Strip */}
      {activeRun && (
        <div className="rounded-xl border border-border bg-surface p-4 shadow-lg space-y-3 font-mono text-xs">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-border pb-2.5">
            <div className="flex items-center space-x-3">
              <span className="text-slate-500">RUN ID:</span>
              <span className="font-bold text-white">{activeRun.id.slice(0, 8)}...</span>
              <span
                className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
                  activeRun.status === "COMPLETED"
                    ? "bg-emerald-950/60 text-emerald-400 border-emerald-800/60"
                    : activeRun.status === "IN_PROGRESS"
                    ? "bg-teal-950/60 text-teal border-teal/60 animate-pulse"
                    : activeRun.status === "CANCELLED"
                    ? "bg-amber-950/60 text-amber-400 border-amber-800/60"
                    : "bg-slate-800 text-slate-400 border-slate-700"
                }`}
              >
                {activeRun.status}
              </span>
              <span className="text-slate-400">[{activeRun.exchange} • {activeRun.timeframe}]</span>
            </div>

            <div className="flex items-center space-x-4 text-[11px] text-slate-400">
              <span>Scanned: <strong className="text-white tabular-nums">{activeRun.scanned_instruments}</strong> / {activeRun.total_instruments}</span>
              <span>•</span>
              <span>Matches: <strong className="text-teal tabular-nums">{activeRun.matched_instruments}</strong></span>
              {activeRun.error_count > 0 && (
                <>
                  <span>•</span>
                  <span className="text-amber-400">Skipped/Errors: {activeRun.error_count}</span>
                </>
              )}
            </div>
          </div>

          {/* Progress Bar */}
          {activeRun.status === "IN_PROGRESS" && (
            <div className="w-full bg-surface-elevated rounded-full h-1.5 overflow-hidden">
              <div
                className="bg-teal h-1.5 rounded-full transition-all duration-300"
                style={{
                  width: `${activeRun.total_instruments > 0 ? (activeRun.scanned_instruments / activeRun.total_instruments) * 100 : 0}%`,
                }}
              />
            </div>
          )}
        </div>
      )}

      {/* Results Header & Tag Filters */}
      <div className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center space-x-3">
            <h2 className="text-base font-bold text-white">Qualifying Scan Candidates</h2>
            <span className="rounded bg-surface-elevated px-2 py-0.5 font-mono text-xs text-primary border border-border">
              {displayedResults.length} Qualified
            </span>
          </div>

          {/* Search & Min Score Filter */}
          <div className="flex flex-wrap items-center gap-3 text-xs font-mono">
            <div className="relative">
              <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
              <input
                type="text"
                placeholder="Filter symbol or tag..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="rounded border border-border bg-surface pl-8 pr-3 py-1.5 text-xs text-white placeholder-slate-500 focus:border-primary focus:outline-none"
              />
            </div>

            <div className="flex items-center space-x-1.5">
              <span className="text-slate-400">MIN SCORE:</span>
              <select
                value={minScore}
                onChange={(e) => setMinScore(Number(e.target.value))}
                className="rounded border border-border bg-surface px-2 py-1 text-white font-mono focus:border-primary focus:outline-none"
              >
                <option value={0}>All Scores (&gt; 0)</option>
                <option value={20}>&ge; 20</option>
                <option value={40}>&ge; 40</option>
                <option value={60}>&ge; 60 (High Conviction)</option>
              </select>
            </div>
          </div>
        </div>

        {/* Results Table */}
        <div className="overflow-x-auto rounded-xl border border-border bg-surface shadow-xl">
          {loadingResults ? (
            <div className="flex h-64 flex-col items-center justify-center space-y-2 text-slate-400 font-mono text-xs">
              <Loader2 className="h-6 w-6 animate-spin text-teal" />
              <span>Compiling deterministic condition matches and ranking vectors...</span>
            </div>
          ) : displayedResults.length === 0 ? (
            <div className="flex h-64 flex-col items-center justify-center text-slate-500 font-mono text-xs p-6 text-center">
              <SlidersHorizontal className="h-8 w-8 text-slate-600 mb-2" />
              <span>No instruments met the selected scan criteria for this run.</span>
              <span className="text-[11px] text-slate-600 mt-1">
                Try relaxing the condition filters or running a scan across ALL exchanges.
              </span>
            </div>
          ) : (
            <table className="w-full text-left text-xs font-mono">
              <thead className="border-b border-border bg-surface-elevated/60 text-slate-400 uppercase text-[11px]">
                <tr>
                  <th className="px-3.5 py-3">Rank</th>
                  <th className="px-3.5 py-3">Symbol</th>
                  <th className="px-3.5 py-3">Price</th>
                  <th className="px-3.5 py-3">Change %</th>
                  <th className="px-3.5 py-3">Matched Conditions</th>
                  <th className="px-3.5 py-3">Key Indicators</th>
                  <th className="px-3.5 py-3">Score</th>
                  <th className="px-3.5 py-3">Feed</th>
                  <th className="px-3.5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border text-slate-300">
                {displayedResults.map((res) => (
                  <tr key={res.id} className="hover:bg-surface-elevated/40 transition-colors">
                    {/* Rank */}
                    <td className="px-3.5 py-3 font-bold text-slate-400">
                      #{res.rank || "-"}
                    </td>

                    {/* Symbol */}
                    <td className="px-3.5 py-3">
                      <div className="font-bold text-white text-sm">{res.symbol}</div>
                      <div className="text-[10px] text-slate-500">{res.exchange_code}</div>
                    </td>

                    {/* Price */}
                    <td className="px-3.5 py-3 font-bold text-white tabular-nums">
                      ₹{res.close_price.toFixed(2)}
                    </td>

                    {/* Change % */}
                    <td className="px-3.5 py-3">
                      <MovementBadge
                        change={res.change_percent ? (res.close_price * res.change_percent) / 100 : 0}
                        percentChange={res.change_percent ?? 0}
                        size="sm"
                      />
                    </td>

                    {/* Matched Conditions Badges */}
                    <td className="px-3.5 py-3">
                      <div className="flex flex-wrap gap-1 max-w-xs">
                        {res.matched_conditions.slice(0, 3).map((tag) => (
                          <span
                            key={tag}
                            className="rounded bg-teal-950/60 px-1.5 py-0.5 text-[10px] font-bold text-teal border border-teal/40"
                          >
                            {tag}
                          </span>
                        ))}
                        {res.matched_conditions.length > 3 && (
                          <span className="text-[10px] text-slate-500 self-center">
                            +{res.matched_conditions.length - 3}
                          </span>
                        )}
                      </div>
                    </td>

                    {/* Indicators */}
                    <td className="px-3.5 py-3 text-[11px] text-slate-400">
                      <div>
                        RSI: <strong className="text-white">{res.indicator_values.rsi_14?.toFixed(1) || "---"}</strong>
                        {" • "}
                        Vol: <strong className="text-white">{res.indicator_values.relative_volume_20?.toFixed(1) || "1.0"}x</strong>
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5">
                        SMA20: ₹{res.indicator_values.sma_20?.toFixed(1) || "---"}
                      </div>
                    </td>

                    {/* Composite Score */}
                    <td className="px-3.5 py-3">
                      <div className="flex items-center space-x-2">
                        <span className="font-bold text-white tabular-nums text-sm">
                          {res.composite_score.toFixed(0)}
                        </span>
                        <div className="w-12 bg-surface-elevated rounded-full h-1.5 overflow-hidden">
                          <div
                            className="bg-teal h-1.5 rounded-full"
                            style={{ width: `${Math.min(100, res.composite_score)}%` }}
                          />
                        </div>
                      </div>
                    </td>

                    {/* Feed Mode */}
                    <td className="px-3.5 py-3">
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-slate-400 border border-slate-700">
                        {res.feed_mode}
                      </span>
                    </td>

                    {/* Actions */}
                    <td className="px-3.5 py-3 text-right">
                      <div className="flex items-center justify-end space-x-2">
                        <button
                          onClick={() => handleOpenCrossMarket(res)}
                          className="flex items-center space-x-1 rounded border border-teal/40 bg-teal-950/40 px-2.5 py-1 text-[11px] text-teal hover:bg-teal-900/60 transition-colors"
                        >
                          <Search className="h-3 w-3" />
                          <span>Analogues</span>
                        </button>
                        <Link
                          href={`/instruments/${res.instrument_id}`}
                          className="rounded border border-border bg-surface-elevated px-2 py-1 text-[11px] text-slate-300 hover:text-white transition-colors"
                        >
                          Chart &rarr;
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Cross-Market Analogue Discovery Drawer / Modal */}
      {analogueTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <div className="w-full max-w-4xl max-h-[85vh] flex flex-col rounded-xl border border-border bg-surface shadow-2xl overflow-hidden animate-in fade-in-0 zoom-in-95 duration-150">
            {/* Modal Header */}
            <div className="flex items-center justify-between border-b border-border p-4 bg-surface-elevated/40">
              <div className="flex items-center space-x-3">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal/10 text-teal">
                  <Search className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-white">
                    Cross-Market Historical Analogues: {analogueTarget.symbol} ({analogueTarget.exchange_code})
                  </h3>
                  <p className="text-xs text-slate-400 font-mono">
                    Scale-invariant multi-factor pattern matching across peer instruments
                  </p>
                </div>
              </div>
              <button
                onClick={() => setAnalogueTarget(null)}
                className="text-slate-400 hover:text-white p-1 rounded-lg hover:bg-surface-elevated"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-5 overflow-y-auto space-y-5 font-mono text-xs">
              {loadingAnalogue ? (
                <div className="flex h-64 flex-col items-center justify-center space-y-2 text-slate-400">
                  <Loader2 className="h-6 w-6 animate-spin text-teal" />
                  <span>Searching historical episodes across eligible universe...</span>
                </div>
              ) : !analogueData || analogueData.matches.length === 0 ? (
                <div className="flex h-48 flex-col items-center justify-center text-slate-500">
                  <Info className="h-6 w-6 text-slate-600 mb-2" />
                  <span>No sufficiently similar cross-market episodes met the 0.55 similarity threshold.</span>
                  <span className="text-[11px] text-slate-600 mt-1">
                    Reporting neutral/insufficient evidence rather than fabricating a match.
                  </span>
                </div>
              ) : (
                <>
                  {/* Summary Metric Ribbon */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="rounded border border-border bg-surface-elevated/40 p-3 space-y-1">
                      <span className="text-[10px] text-slate-500 uppercase">CANDIDATES EVALUATED</span>
                      <div className="text-sm font-bold text-white tabular-nums">
                        {analogueData.total_candidates_evaluated.toLocaleString()} Bars
                      </div>
                    </div>
                    <div className="rounded border border-border bg-surface-elevated/40 p-3 space-y-1">
                      <span className="text-[10px] text-slate-500 uppercase">INDEPENDENT MATCHES</span>
                      <div className="text-sm font-bold text-teal tabular-nums">
                        {analogueData.independent_matches_count} Episodes
                      </div>
                    </div>
                    <div className="rounded border border-border bg-surface-elevated/40 p-3 space-y-1">
                      <span className="text-[10px] text-slate-500 uppercase">TOP SIMILARITY</span>
                      <div className="text-sm font-bold text-white tabular-nums">
                        {analogueData.matches[0]
                          ? `${(analogueData.matches[0].similarity_score * 100).toFixed(1)}%`
                          : "---"}
                      </div>
                    </div>
                    <div className="rounded border border-border bg-surface-elevated/40 p-3 space-y-1">
                      <span className="text-[10px] text-slate-500 uppercase">PROVENANCE</span>
                      <div className="text-sm font-bold text-slate-300 truncate">
                        {analogueData.provider_source}
                      </div>
                    </div>
                  </div>

                  {/* Matches Table */}
                  <div className="space-y-2">
                    <h4 className="text-xs font-bold text-white uppercase tracking-wider">
                      Ranked Independent Historical Matches
                    </h4>
                    <div className="overflow-x-auto rounded border border-border bg-surface-elevated/20">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-border bg-surface-elevated/50 text-slate-400 uppercase text-[10px]">
                          <tr>
                            <th className="px-3 py-2.5">Source Instrument</th>
                            <th className="px-3 py-2.5">Candidate Date</th>
                            <th className="px-3 py-2.5">Similarity</th>
                            <th className="px-3 py-2.5">+1d Return</th>
                            <th className="px-3 py-2.5">+5d Return</th>
                            <th className="px-3 py-2.5">+10d Return</th>
                            <th className="px-3 py-2.5">+20d Return</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-border text-slate-300">
                          {analogueData.matches.map((m) => {
                            const ret1 = m.subsequent_outcomes["1"];
                            const ret5 = m.subsequent_outcomes["5"];
                            const ret10 = m.subsequent_outcomes["10"];
                            const ret20 = m.subsequent_outcomes["20"];

                            return (
                              <tr key={m.candidate_id} className="hover:bg-surface-elevated/40">
                                <td className="px-3 py-2.5 font-bold text-white">
                                  {m.source_symbol} <span className="text-[10px] text-slate-500 font-normal">({m.source_exchange})</span>
                                </td>
                                <td className="px-3 py-2.5 text-slate-400">
                                  {new Date(m.candidate_timestamp).toISOString().split("T")[0]}
                                </td>
                                <td className="px-3 py-2.5 text-teal font-bold tabular-nums">
                                  {(m.similarity_score * 100).toFixed(1)}%
                                </td>
                                <td className={`px-3 py-2.5 tabular-nums ${ret1 !== undefined && ret1 >= 0 ? "text-emerald-400" : "text-coral"}`}>
                                  {ret1 !== undefined ? `${ret1 >= 0 ? "+" : ""}${(ret1 * 100).toFixed(2)}%` : "---"}
                                </td>
                                <td className={`px-3 py-2.5 tabular-nums ${ret5 !== undefined && ret5 >= 0 ? "text-emerald-400" : "text-coral"}`}>
                                  {ret5 !== undefined ? `${ret5 >= 0 ? "+" : ""}${(ret5 * 100).toFixed(2)}%` : "---"}
                                </td>
                                <td className={`px-3 py-2.5 tabular-nums ${ret10 !== undefined && ret10 >= 0 ? "text-emerald-400" : "text-coral"}`}>
                                  {ret10 !== undefined ? `${ret10 >= 0 ? "+" : ""}${(ret10 * 100).toFixed(2)}%` : "---"}
                                </td>
                                <td className={`px-3 py-2.5 tabular-nums ${ret20 !== undefined && ret20 >= 0 ? "text-emerald-400" : "text-coral"}`}>
                                  {ret20 !== undefined ? `${ret20 >= 0 ? "+" : ""}${(ret20 * 100).toFixed(2)}%` : "---"}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
