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
  Activity,
  Radio,
  BarChart2,
  CheckCircle2,
  AlertTriangle,
  Info,
} from "lucide-react";
import {
  fetchCandles,
  fetchInstruments,
  fetchInstrumentSignal,
  fetchInstrumentAnalysis,
  fetchLatestQuote,
  fetchLiveIndicators,
  fetchInstrumentResearchEnvelopes,
  subscribeInstruments,
  unsubscribeInstruments,
  Instrument,
  CandlesResponse,
  SignalPayload,
  FeatureAnalysisResponse,
  RealtimeQuoteRead,
  LiveIndicatorRead,
  MultiHorizonEnvelopesResponse,
} from "@/lib/api";
import { TradingChart } from "@/components/TradingChart";
import { useProvider } from "@/context/ProviderContext";
import { MovementBadge } from "@/components/MovementBadge";
import { DataProvenanceBadge } from "@/components/DataProvenanceBadge";
import { ResearchEnvelopesCard } from "@/components/ResearchEnvelopesCard";
import { DeepIntelligenceView } from "@/components/DeepIntelligenceView";

export default function InstrumentDetailPage() {
  const params = useParams();
  const instrumentId = Number(params.id);
  const { selectedProvider, providerChangeKey } = useProvider();

  const [instrument, setInstrument] = useState<Instrument | null>(null);
  const [candlesData, setCandlesData] = useState<CandlesResponse | null>(null);
  const [signal, setSignal] = useState<SignalPayload | null>(null);
  const [analysis, setAnalysis] = useState<FeatureAnalysisResponse | null>(null);
  const [liveQuote, setLiveQuote] = useState<RealtimeQuoteRead | null>(null);
  const [indicators, setIndicators] = useState<LiveIndicatorRead | null>(null);
  const [envelopes, setEnvelopes] = useState<MultiHorizonEnvelopesResponse | null>(null);

  const [timeframe, setTimeframe] = useState<string>("1d");
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [subscribing, setSubscribing] = useState<boolean>(false);
  const [isSubscribed, setIsSubscribed] = useState<boolean>(false);

  useEffect(() => {
    if (!instrumentId) return;

    setLoading(true);
    setError(null);

    Promise.all([
      fetchInstruments({ limit: 100 }).then((res) => {
        const inst = res.items.find((i) => i.id === instrumentId);
        if (inst) setInstrument(inst);
        return inst;
      }),
      fetchCandles(instrumentId, timeframe, 200, selectedProvider).then(setCandlesData),
      fetchInstrumentSignal(instrumentId, timeframe).then(setSignal).catch(() => null),
      fetchInstrumentAnalysis(instrumentId, timeframe).then(setAnalysis).catch(() => null),
      fetchLatestQuote(instrumentId).then(setLiveQuote).catch(() => null),
      fetchLiveIndicators(instrumentId, timeframe, selectedProvider).then(setIndicators).catch(() => null),
      fetchInstrumentResearchEnvelopes(instrumentId, { timeframe }).then(setEnvelopes).catch(() => null),
    ])
      .catch((err) => {
        console.error("Failed to load instrument detail:", err);
        setError(err.message || "Failed to load instrument records.");
      })
      .finally(() => setLoading(false));
  }, [instrumentId, timeframe, selectedProvider, providerChangeKey]);

  // Periodic polling fallback for quote & indicators (every 5 seconds)
  useEffect(() => {
    if (!instrumentId) return;
    const interval = setInterval(() => {
      fetchLatestQuote(instrumentId).then(setLiveQuote).catch(() => null);
      fetchLiveIndicators(instrumentId, timeframe, selectedProvider).then(setIndicators).catch(() => null);
    }, 5000);
    return () => clearInterval(interval);
  }, [instrumentId, timeframe, selectedProvider]);

  const handleToggleSubscribe = async () => {
    if (!instrumentId) return;
    setSubscribing(true);
    try {
      if (isSubscribed) {
        await unsubscribeInstruments([instrumentId]);
        setIsSubscribed(false);
      } else {
        await subscribeInstruments([instrumentId]);
        setIsSubscribed(true);
      }
    } catch (err) {
      console.error("Failed to toggle subscription:", err);
    } finally {
      setSubscribing(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-96 flex-col items-center justify-center space-y-3 font-mono text-xs text-slate-400">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
        <span>Loading instrument details, verified quotes, and live indicators...</span>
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
    <div className="space-y-6">
      {/* Instrument Header & Live Subscription Controls */}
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
            <span>Segment: {instrument.exchange_segment || "cash"}</span>
            <span>•</span>
            <span className="text-emerald-400">STATUS: ACTIVE</span>
          </div>
        </div>

        {/* Timeframe & Action Shortcuts */}
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-1.5 rounded-lg border border-border bg-surface p-1">
            {(["1m", "5m", "15m", "1h", "1d", "1wk"] as const).map((tf) => (
              <button
                key={tf}
                onClick={() => setTimeframe(tf)}
                className={`rounded px-2.5 py-1 text-xs font-mono font-medium transition-all ${
                  timeframe === tf
                    ? "bg-primary text-slate-950 font-bold"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                {tf.toUpperCase()}
              </button>
            ))}
          </div>

          <button
            onClick={handleToggleSubscribe}
            disabled={subscribing}
            className={`flex items-center space-x-1.5 rounded-lg border px-3 py-1.5 text-xs font-mono transition-colors ${
              isSubscribed
                ? "border-emerald-600 bg-emerald-950/60 text-emerald-400 hover:bg-emerald-900/60"
                : "border-border bg-surface-elevated text-slate-300 hover:bg-slate-800"
            }`}
          >
            <Radio className={`h-3.5 w-3.5 ${isSubscribed ? "animate-pulse text-emerald-400" : "text-slate-400"}`} />
            <span>{isSubscribed ? "Streaming Active" : "Stream Real-Time"}</span>
          </button>

          <Link
            href="/analogue"
            className="flex items-center space-x-1.5 rounded-lg border border-border bg-surface-elevated px-3 py-1.5 text-xs font-mono text-primary hover:bg-slate-800 transition-colors"
          >
            <Search className="h-3.5 w-3.5" />
            <span>Analogues</span>
          </Link>
        </div>
      </div>

      {/* Global Fallback Disclosure if Samco selected for non-NSE/BSE instruments */}
      {selectedProvider === "samco" && !["NSE", "BSE"].includes(instrument.exchange_code.toUpperCase()) && (
        <div className="flex items-center space-x-2.5 rounded-xl border border-sky-800/60 bg-sky-950/30 px-4 py-3 text-xs font-mono text-sky-200">
          <Info className="h-4 w-4 flex-shrink-0 text-sky-400" />
          <span>
            <strong>Global Instrument Routing:</strong> {instrument.symbol} is listed on {instrument.exchange_code}. Because Samco Trade API exclusively supports Indian cash equities (NSE/BSE), this instrument is routed to Yahoo Finance with delayed/historical provenance.
          </span>
        </div>
      )}

      {/* Verified Live Quote & Feed Timeliness Banner */}
      <div className="rounded-xl border border-border bg-surface p-4 shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center space-x-6">
          <div>
            <span className="text-[10px] font-mono uppercase text-slate-500">LATEST VERIFIED PRICE</span>
            <div className="flex items-baseline space-x-3 mt-0.5">
              <span className="text-2xl font-bold font-mono text-white tabular-nums">
                ₹{liveQuote ? liveQuote.price.toFixed(2) : (candlesData?.candles.slice(-1)[0]?.close.toFixed(2) || "---")}
              </span>
              {liveQuote?.change !== null && liveQuote?.change !== undefined && (
                <MovementBadge
                  value={liveQuote.change}
                  percent={liveQuote.percent_change ?? undefined}
                  size="sm"
                />
              )}
            </div>
          </div>

          {liveQuote?.volume && (
            <div className="border-l border-border pl-6">
              <span className="text-[10px] font-mono uppercase text-slate-500">VOLUME</span>
              <div className="text-sm font-mono font-semibold text-slate-200 mt-1 tabular-nums">
                {liveQuote.volume.toLocaleString()}
              </div>
            </div>
          )}

          {liveQuote?.high_price && liveQuote?.low_price && (
            <div className="border-l border-border pl-6 hidden sm:block">
              <span className="text-[10px] font-mono uppercase text-slate-500">DAY RANGE (H / L)</span>
              <div className="text-sm font-mono text-slate-300 mt-1 tabular-nums">
                ₹{liveQuote.high_price.toFixed(2)} / ₹{liveQuote.low_price.toFixed(2)}
              </div>
            </div>
          )}
        </div>

        {/* Timeliness & Provenance Badge */}
        <DataProvenanceBadge
          providerName={liveQuote?.provider ? (liveQuote.provider === "samco" ? "Samco Trade API" : "Yahoo Finance") : (selectedProvider === "samco" ? "Samco Trade API" : "Yahoo Finance")}
          feedStatus={liveQuote?.feed_status || (selectedProvider === "samco" ? "UNAVAILABLE" : "DELAYED")}
          sourceTime={liveQuote?.source_timestamp || undefined}
          latencyMs={liveQuote?.latency_ms ?? undefined}
          label="Quote Feed"
        />
      </div>

      {/* Candlestick Chart */}
      {candlesData && candlesData.candles.length > 0 && (
        <div className="space-y-2">
          <TradingChart
            candles={candlesData.candles}
            symbol={instrument.symbol}
            exchange={instrument.exchange_code}
            timeframe={timeframe}
            onTimeframeChange={setTimeframe}
            currency={instrument.currency}
            height={500}
            showIndicators={true}
            showVolume={true}
          />
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[11px] font-mono text-slate-400 px-2 py-1 bg-surface/50 rounded-lg border border-border/50">
            <div className="flex items-center space-x-2">
              <DataProvenanceBadge
                providerName={candlesData.metadata.provider_source}
                feedStatus={candlesData.metadata.data_freshness.toUpperCase() as any}
                label="Historical Candles"
              />
            </div>
            <span className="text-slate-500">{candlesData.metadata.freshness_explanation}</span>
          </div>
        </div>
      )}

      {/* Live Indicator Engine Grid */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
        <div className="flex items-center justify-between border-b border-border pb-3">
          <div className="flex items-center space-x-2">
            <BarChart2 className="h-4 w-4 text-primary" />
            <h2 className="text-base font-bold text-white">Live Technical Indicators ({timeframe.toUpperCase()})</h2>
          </div>
          <div className="flex items-center space-x-2 text-xs font-mono text-slate-400">
            <span>Warm-up Status:</span>
            {indicators?.notes ? (
              <span className="text-amber-400 flex items-center space-x-1">
                <AlertTriangle className="h-3.5 w-3.5" />
                <span>Partial ({indicators.notes})</span>
              </span>
            ) : (
              <span className="text-emerald-400 flex items-center space-x-1">
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Fully Calibrated</span>
              </span>
            )}
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs font-mono">
          {/* Moving Averages */}
          <div className="rounded border border-border bg-surface-elevated/40 p-3">
            <span className="text-[10px] text-slate-500 uppercase">SMA (20 / 50 / 200)</span>
            <div className="text-sm font-bold text-white mt-1">
              ₹{indicators?.sma_20?.toFixed(2) || "---"}
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              50: ₹{indicators?.sma_50?.toFixed(2) || "---"} • 200: ₹{indicators?.sma_200?.toFixed(2) || "---"}
            </div>
          </div>

          <div className="rounded border border-border bg-surface-elevated/40 p-3">
            <span className="text-[10px] text-slate-500 uppercase">EMA (12 / 26 / 50)</span>
            <div className="text-sm font-bold text-white mt-1">
              ₹{indicators?.ema_12?.toFixed(2) || "---"}
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              26: ₹{indicators?.ema_26?.toFixed(2) || "---"} • 50: ₹{indicators?.ema_50?.toFixed(2) || "---"}
            </div>
          </div>

          {/* RSI */}
          <div className="rounded border border-border bg-surface-elevated/40 p-3">
            <span className="text-[10px] text-slate-500 uppercase">RSI (14 Wilder)</span>
            <div
              className={`text-sm font-bold mt-1 ${
                (indicators?.rsi_14 || 50) > 70
                  ? "text-red-400"
                  : (indicators?.rsi_14 || 50) < 30
                  ? "text-emerald-400"
                  : "text-white"
              }`}
            >
              {indicators?.rsi_14 !== null && indicators?.rsi_14 !== undefined
                ? indicators.rsi_14.toFixed(2)
                : "---"}
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              {(indicators?.rsi_14 || 50) > 70
                ? "Overbought"
                : (indicators?.rsi_14 || 50) < 30
                ? "Oversold"
                : "Neutral Band"}
            </div>
          </div>

          {/* MACD */}
          <div className="rounded border border-border bg-surface-elevated/40 p-3">
            <span className="text-[10px] text-slate-500 uppercase">MACD (12, 26, 9)</span>
            <div className="text-sm font-bold text-white mt-1">
              {indicators?.macd_line !== null && indicators?.macd_line !== undefined
                ? indicators.macd_line.toFixed(2)
                : "---"}
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              Sig: {indicators?.macd_signal?.toFixed(2) || "---"} • Hist:{" "}
              <span
                className={
                  (indicators?.macd_hist || 0) >= 0 ? "text-emerald-400" : "text-red-400"
                }
              >
                {indicators?.macd_hist?.toFixed(2) || "---"}
              </span>
            </div>
          </div>

          {/* ATR & Rel Volume */}
          <div className="rounded border border-border bg-surface-elevated/40 p-3">
            <span className="text-[10px] text-slate-500 uppercase">ATR (14) & REL VOL</span>
            <div className="text-sm font-bold text-white mt-1">
              {indicators?.atr_14 ? `₹${indicators.atr_14.toFixed(2)}` : "---"}
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              Rel Vol: {indicators?.relative_volume_20 ? `${indicators.relative_volume_20.toFixed(2)}x` : "---"}
            </div>
          </div>

          {/* VWAP (Intraday) */}
          <div className="rounded border border-border bg-surface-elevated/40 p-3">
            <span className="text-[10px] text-slate-500 uppercase">SESSION VWAP</span>
            <div className="text-sm font-bold text-white mt-1">
              {indicators?.vwap ? `₹${indicators.vwap.toFixed(2)}` : "Daily (N/A)"}
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              {indicators?.vwap ? "Volume Weighted" : "Available on Intraday"}
            </div>
          </div>
        </div>
      </div>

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

      {/* Mode B: Deep Stock Intelligence Investigation */}
      <DeepIntelligenceView instrumentId={instrumentId} />

      {/* Multi-Horizon Research Envelopes Card (Phase 8.3 Integration) */}
      <ResearchEnvelopesCard envelopesData={envelopes} loading={loading} />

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
