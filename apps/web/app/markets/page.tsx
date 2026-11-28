"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  TrendingUp,
  Clock,
  Globe,
  Search,
  Filter,
  AlertCircle,
  Loader2,
  Calendar,
  ExternalLink,
} from "lucide-react";
import {
  fetchMarkets,
  fetchInstruments,
  fetchCandles,
  MarketSession,
  Instrument,
  CandlesResponse,
} from "@/lib/api";
import { TradingChart } from "@/components/TradingChart";
import { useProvider } from "@/context/ProviderContext";
import { DataProvenanceBadge } from "@/components/DataProvenanceBadge";
import { formatPrice, formatChange } from "@/lib/formatters";

export default function MarketsPage() {
  const { selectedProvider, providerChangeKey } = useProvider();
  const [markets, setMarkets] = useState<MarketSession[]>([]);
  const [instruments, setInstruments] = useState<Instrument[]>([]);
  const [selectedMarket, setSelectedMarket] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Selected instrument for chart inspection
  const [activeInstrument, setActiveInstrument] = useState<Instrument | null>(null);
  const [candlesData, setCandlesData] = useState<CandlesResponse | null>(null);
  const [loadingCandles, setLoadingCandles] = useState<boolean>(false);
  const [candlesError, setCandlesError] = useState<string | null>(null);
  const [timeframe, setTimeframe] = useState<string>("1d");

  // Load Markets
  useEffect(() => {
    fetchMarkets()
      .then((res) => setMarkets(res.items))
      .catch((err) => setError(`Failed to load market sessions: ${err.message}`));
  }, []);

  // Load Instruments when filter changes
  useEffect(() => {
    setLoading(true);
    fetchInstruments({
      market: selectedMarket || undefined,
      query: searchQuery || undefined,
      limit: 50,
    })
      .then((res) => {
        setInstruments(res.items);
        if (res.items.length > 0) {
          // Select first instrument by default if none active
          setActiveInstrument((curr) => curr || res.items[0]);
        }
      })
      .catch((err) => setError(`Failed to load instruments: ${err.message}`))
      .finally(() => setLoading(false));
  }, [selectedMarket, searchQuery]);

  // Load Candles when activeInstrument, timeframe, or provider changes
  useEffect(() => {
    if (!activeInstrument) return;

    setLoadingCandles(true);
    setCandlesError(null);

    fetchCandles(activeInstrument.id, timeframe, 200, selectedProvider)
      .then((data) => setCandlesData(data))
      .catch((err) => {
        console.error("Failed to fetch candles:", err);
        setCandlesError(`Failed to load candles for ${activeInstrument.symbol}: ${err.message}`);
        setCandlesData(null);
      })
      .finally(() => setLoadingCandles(false));
  }, [activeInstrument, timeframe, selectedProvider, providerChangeKey]);

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          Market Sessions & Instruments
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Operational session status across Indian (NSE, BSE) and Global (NASDAQ, NYSE) exchanges.
        </p>
      </div>

      {/* Market Sessions Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {markets.map((m) => (
          <div
            key={m.code}
            className={`rounded-lg border p-4 transition-all ${
              selectedMarket === m.code
                ? "border-primary bg-surface-elevated ring-1 ring-primary/50"
                : "border-border bg-surface hover:border-slate-700"
            }`}
            onClick={() => setSelectedMarket(selectedMarket === m.code ? "" : m.code)}
            role="button"
            tabIndex={0}
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-sm font-bold text-white">{m.code}</span>
              <span className="rounded bg-emerald-950/60 px-2 py-0.5 text-[10px] font-semibold text-emerald-400 border border-emerald-800/40">
                CONFIGURED
              </span>
            </div>
            <div className="mt-2 text-xs font-medium text-slate-300">{m.name}</div>
            <div className="mt-3 flex items-center justify-between text-[11px] text-slate-400 font-mono">
              <span className="flex items-center space-x-1">
                <Globe className="h-3 w-3 text-slate-500" />
                <span>{m.country}</span>
              </span>
              <span>{m.currency}</span>
            </div>
            <div className="mt-1 flex items-center space-x-1 text-[11px] text-slate-500 font-mono">
              <Clock className="h-3 w-3" />
              <span>
                {m.open_time} - {m.close_time} ({m.timezone.split("/")[1]})
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Main Interactive Chart Section */}
      {activeInstrument && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex items-center space-x-3">
                <h2 className="text-xl font-bold text-white">{activeInstrument.name}</h2>
                <span className="font-mono text-xs rounded bg-surface-elevated px-2 py-1 text-primary border border-border">
                  {activeInstrument.symbol} : {activeInstrument.exchange_code}
                </span>
                <span className="font-mono text-xs text-slate-400">
                  [{activeInstrument.provider_ticker}]
                </span>
                <Link
                  href={`/instruments/${activeInstrument.id}`}
                  className="flex items-center space-x-1.5 rounded-lg border border-primary/30 bg-primary/10 px-2.5 py-1 text-xs font-mono font-medium text-primary hover:bg-primary/20 transition-all"
                >
                  <span>Deep Dive & Signals</span>
                  <ExternalLink className="h-3 w-3" />
                </Link>
              </div>
            </div>

            {/* Timeframe Selector */}
            <div className="flex items-center space-x-2">
              <span className="text-xs text-slate-400 font-mono">TIMEFRAME:</span>
              {(["1d", "1wk", "1mo"] as const).map((tf) => (
                <button
                  key={tf}
                  onClick={() => setTimeframe(tf)}
                  className={`rounded px-3 py-1 text-xs font-mono font-medium transition-all ${
                    timeframe === tf
                      ? "bg-primary text-slate-950 font-bold"
                      : "bg-surface-elevated text-slate-400 hover:text-white"
                  }`}
                >
                  {tf.toUpperCase()}
                </button>
              ))}
            </div>
          </div>

          {/* Chart Container / Loading / Error */}
          {loadingCandles ? (
            <div className="flex h-96 w-full items-center justify-center rounded-lg border border-border bg-surface text-slate-400">
              <div className="flex flex-col items-center space-x-2">
                <Loader2 className="h-6 w-6 animate-spin text-primary mb-2" />
                <span className="text-xs font-mono">
                  Retrieving real market candles for {activeInstrument.provider_ticker}...
                </span>
              </div>
            </div>
          ) : candlesError ? (
            <div className="flex h-96 w-full items-center justify-center rounded-lg border border-red-900/50 bg-red-950/20 p-6 text-red-300">
              <div className="flex items-center space-x-3">
                <AlertCircle className="h-6 w-6 text-red-400 flex-shrink-0" />
                <span className="text-sm font-mono">{candlesError}</span>
              </div>
            </div>
          ) : candlesData && candlesData.candles.length > 0 ? (
            <div className="space-y-2">
              <TradingChart
                candles={candlesData.candles}
                symbol={activeInstrument.symbol}
                exchange={activeInstrument.exchange_code}
                timeframe={timeframe}
                onTimeframeChange={setTimeframe}
                currency={activeInstrument.currency}
                height={460}
                showIndicators={true}
                showVolume={true}
              />
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[11px] font-mono text-slate-400 px-3 py-1.5 bg-surface/60 rounded-lg border border-border/60">
                <DataProvenanceBadge
                  providerName={candlesData.metadata.provider_source}
                  feedStatus={candlesData.metadata.data_freshness.toUpperCase() as any}
                  label="Candle Stream"
                />
                <span className="text-slate-500">{candlesData.metadata.freshness_explanation}</span>
              </div>
            </div>
          ) : (
            <div className="flex h-96 w-full items-center justify-center rounded-lg border border-border bg-surface text-slate-400">
              <p className="text-sm font-mono">No candle records returned for {activeInstrument.symbol}.</p>
            </div>
          )}
        </div>
      )}

      {/* Instruments Table Section */}
      <div className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <h2 className="text-lg font-bold text-white">Registered Instruments</h2>

          {/* Search & Filter */}
          <div className="flex items-center space-x-3">
            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
              <input
                type="text"
                placeholder="Search symbol or name..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="rounded-lg border border-border bg-surface pl-9 pr-4 py-2 text-xs text-white placeholder-slate-500 focus:border-primary focus:outline-none font-mono"
              />
            </div>
            {selectedMarket && (
              <button
                onClick={() => setSelectedMarket("")}
                className="rounded-lg border border-border bg-surface-elevated px-3 py-2 text-xs text-primary font-mono hover:bg-slate-800"
              >
                Clear Filter ({selectedMarket})
              </button>
            )}
          </div>
        </div>

        {/* Instruments Table */}
        <div className="overflow-x-auto rounded-lg border border-border bg-surface shadow">
          {loading ? (
            <div className="flex h-48 items-center justify-center text-slate-400 font-mono text-xs">
              <Loader2 className="h-5 w-5 animate-spin mr-2 text-primary" />
              Loading instruments...
            </div>
          ) : instruments.length === 0 ? (
            <div className="flex h-48 items-center justify-center text-slate-500 font-mono text-xs">
              No instruments match your criteria.
            </div>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border bg-surface-elevated font-mono uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-3">Symbol</th>
                  <th className="px-4 py-3">Exchange</th>
                  <th className="px-4 py-3">Provider Ticker</th>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Currency</th>
                  <th className="px-4 py-3">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {instruments.map((inst) => {
                  const isSelected = activeInstrument?.id === inst.id;
                  return (
                    <tr
                      key={inst.id}
                      className={`transition-colors ${
                        isSelected ? "bg-primary/10" : "hover:bg-surface-elevated"
                      }`}
                    >
                      <td className="px-4 py-3 font-mono font-bold text-white">{inst.symbol}</td>
                      <td className="px-4 py-3 font-mono text-slate-300">{inst.exchange_code}</td>
                      <td className="px-4 py-3 font-mono text-slate-400">{inst.provider_ticker}</td>
                      <td className="px-4 py-3 text-slate-200">{inst.name}</td>
                      <td className="px-4 py-3 font-mono uppercase text-slate-400">{inst.asset_type}</td>
                      <td className="px-4 py-3 font-mono text-slate-400">{inst.currency}</td>
                      <td className="px-4 py-3">
                        <div className="flex items-center space-x-2">
                          <button
                            onClick={() => setActiveInstrument(inst)}
                            className={`rounded px-2.5 py-1 text-[11px] font-mono transition-all ${
                              isSelected
                                ? "bg-primary text-slate-950 font-bold"
                                : "bg-surface-elevated text-slate-300 hover:text-white hover:bg-slate-700"
                            }`}
                          >
                            {isSelected ? "Active" : "Chart"}
                          </button>
                          <Link
                            href={`/instruments/${inst.id}`}
                            className="rounded border border-border bg-surface-elevated px-2 py-1 text-[11px] font-mono text-slate-300 hover:text-white hover:border-slate-600 transition-colors"
                          >
                            Deep Dive →
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
