"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import {
  fetchInstruments,
  fetchCandles,
  fetchInstrumentSignal,
  fetchLatestQuote,
  Instrument,
  CandleData,
  SignalPayload,
  RealtimeQuoteRead,
} from "@/lib/api";
import { useProvider } from "@/context/ProviderContext";
import { TradingChart } from "@/components/TradingChart";
import { MarketTickerRibbon } from "./MarketTickerRibbon";
import { WatchlistPanel } from "./WatchlistPanel";
import { SignalStreamPanel } from "./SignalStreamPanel";
import { ScannerHighlights } from "./ScannerHighlights";
import { MarketRegimeWidget } from "./MarketRegimeWidget";
import { formatPrice, formatChange } from "@/lib/formatters";
import { ArrowUpRight, Microscope, ShieldCheck, Activity, BarChart2 } from "lucide-react";

export const TerminalWorkspace: React.FC = () => {
  const { selectedProvider, providerChangeKey } = useProvider();

  const [activeInstrument, setActiveInstrument] = useState<Instrument | null>(null);
  const [candles, setCandles] = useState<CandleData[]>([]);
  const [timeframe, setTimeframe] = useState<string>("1d");
  const [activeSignal, setActiveSignal] = useState<SignalPayload | null>(null);
  const [quote, setQuote] = useState<RealtimeQuoteRead | null>(null);
  const [loadingChart, setLoadingChart] = useState<boolean>(true);

  // 1. Load initial instrument (default to RELIANCE or first instrument)
  useEffect(() => {
    fetchInstruments({ limit: 20 })
      .then((res) => {
        if (res && res.items && res.items.length > 0) {
          const defaultInst =
            res.items.find((i) => i.symbol.toUpperCase() === "RELIANCE") || res.items[0];
          setActiveInstrument(defaultInst);
        }
      })
      .catch((err) => console.error("Initial instruments fetch failed:", err));
  }, []);

  // 2. Fetch candles, signal, and quote when active instrument, timeframe, or provider changes
  useEffect(() => {
    if (!activeInstrument) return;

    setLoadingChart(true);
    Promise.all([
      fetchCandles(activeInstrument.id, timeframe, 200, selectedProvider)
        .then((res) => {
          if (res && res.candles) setCandles(res.candles);
        })
        .catch(() => setCandles([])),
      fetchInstrumentSignal(activeInstrument.id, timeframe)
        .then(setActiveSignal)
        .catch(() => setActiveSignal(null)),
      fetchLatestQuote(activeInstrument.id)
        .then(setQuote)
        .catch(() => setQuote(null)),
    ]).finally(() => setLoadingChart(false));
  }, [activeInstrument, timeframe, selectedProvider, providerChangeKey]);

  const handleSelectSymbol = (symbol: string) => {
    fetchInstruments({ limit: 100 }).then((res) => {
      const match = res.items.find((i) => i.symbol.toUpperCase() === symbol.toUpperCase());
      if (match) setActiveInstrument(match);
    });
  };

  const handleSelectById = (id: number, symbol: string) => {
    fetchInstruments({ limit: 100 }).then((res) => {
      const match = res.items.find((i) => i.id === id) || res.items.find((i) => i.symbol === symbol);
      if (match) setActiveInstrument(match);
    });
  };

  return (
    <div className="flex flex-col space-y-4">
      {/* 1. Top-Line Market Index & Ticker Ribbon */}
      <MarketTickerRibbon onSelectInstrument={handleSelectById} />

      {/* 2. Main Workstation Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Central / Left Area: Active Instrument Header & Interactive Chart (8 cols) */}
        <div className="lg:col-span-8 flex flex-col space-y-3">
          {/* Active Instrument Briefing Banner */}
          {activeInstrument && (
            <div className="flex flex-wrap items-center justify-between border border-border bg-surface px-4 py-2.5 rounded-lg">
              <div className="flex items-center space-x-3">
                <div>
                  <div className="flex items-center space-x-2">
                    <span className="text-base font-bold font-mono text-white">
                      {activeInstrument.symbol}
                    </span>
                    <span className="rounded bg-surface-elevated px-1.5 py-0.5 text-[10px] font-mono text-slate-400 border border-border">
                      {activeInstrument.exchange_code}
                    </span>
                    <span className="text-xs text-slate-400 font-sans hidden sm:inline">
                      {activeInstrument.name}
                    </span>
                  </div>
                </div>
              </div>

              {/* Action Links */}
              <div className="flex items-center space-x-2 text-xs font-mono">
                <Link
                  href={`/instruments/${activeInstrument.id}`}
                  className="flex items-center space-x-1 rounded border border-border bg-surface-elevated px-2.5 py-1 text-slate-300 hover:text-white hover:border-primary/50 transition-colors"
                >
                  <Microscope className="h-3.5 w-3.5 text-primary" />
                  <span>Deep Analysis</span>
                </Link>
                <Link
                  href={`/predictions?symbol=${activeInstrument.symbol}`}
                  className="flex items-center space-x-1 rounded border border-border bg-surface-elevated px-2.5 py-1 text-slate-300 hover:text-white hover:border-primary/50 transition-colors"
                >
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
                  <span>Prediction Lab</span>
                </Link>
              </div>
            </div>
          )}

          {/* Interactive Lightweight Chart */}
          <TradingChart
            candles={candles}
            symbol={activeInstrument?.symbol || "NIFTY50"}
            exchange={activeInstrument?.exchange_code || "NSE"}
            timeframe={timeframe}
            onTimeframeChange={setTimeframe}
            currency={activeInstrument?.currency || "INR"}
            height={480}
            showIndicators={true}
            showVolume={true}
          />

          {/* Market Scanner Highlights Table */}
          <ScannerHighlights onSelectSymbol={handleSelectSymbol} />
        </div>

        {/* Right Area: Watchlist and Real-Time Signal Stream (4 cols) */}
        <div className="lg:col-span-4 flex flex-col space-y-4">
          {/* Watchlist Panel */}
          <WatchlistPanel
            activeInstrumentId={activeInstrument?.id || 1}
            onSelectInstrument={setActiveInstrument}
            className="h-[340px]"
          />

          {/* Active Signal Stream */}
          <SignalStreamPanel
            onSelectSymbol={handleSelectSymbol}
            className="h-[360px]"
          />
        </div>
      </div>

      {/* 3. Bottom Context & Governance Matrix */}
      <MarketRegimeWidget />
    </div>
  );
};
