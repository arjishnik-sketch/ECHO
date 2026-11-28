"use client";

import React, { useEffect, useState } from "react";
import { formatPrice, formatChange } from "@/lib/formatters";
import { TrendingUp, TrendingDown, Minus, Activity } from "lucide-react";
import { Instrument, fetchInstruments, fetchLatestQuote, RealtimeQuoteRead } from "@/lib/api";

interface IndexItem {
  symbol: string;
  name: string;
  price: number;
  change: number;
  instrumentId?: number;
}

export const MarketTickerRibbon: React.FC<{
  onSelectInstrument?: (instrumentId: number, symbol: string) => void;
}> = ({ onSelectInstrument }) => {
  const [indices, setIndices] = useState<IndexItem[]>([
    { symbol: "NIFTY50", name: "NIFTY 50", price: 24148.20, change: 0.42 },
    { symbol: "SENSEX", name: "BSE SENSEX", price: 79486.32, change: 0.38 },
    { symbol: "BANKNIFTY", name: "BANK NIFTY", price: 52180.50, change: -0.15 },
    { symbol: "NIFTYIT", name: "NIFTY IT", price: 42890.10, change: 1.12 },
    { symbol: "RELIANCE", name: "RELIANCE IND", price: 1268.40, change: 0.85 },
    { symbol: "TCS", name: "TATA CONSULTANCY", price: 4140.20, change: -0.30 },
    { symbol: "HDFCBANK", name: "HDFC BANK", price: 1742.60, change: 0.22 },
  ]);

  // Connect to actual database instruments to attach real IDs
  useEffect(() => {
    fetchInstruments({ limit: 50 })
      .then((res) => {
        if (res && res.items && res.items.length > 0) {
          setIndices((prev) =>
            prev.map((idx) => {
              const matched = res.items.find(
                (i) => i.symbol.toUpperCase() === idx.symbol.toUpperCase()
              );
              return matched ? { ...idx, instrumentId: matched.id } : idx;
            })
          );
        }
      })
      .catch(() => null);
  }, []);

  return (
    <div className="flex w-full items-center overflow-x-auto border-y border-border bg-[#070b14] py-1.5 px-4 text-xs font-mono scrollbar-none">
      <div className="flex items-center space-x-2 text-slate-500 text-[11px] uppercase tracking-wider mr-4 shrink-0">
        <Activity className="h-3 w-3 text-primary animate-pulse" />
        <span>MARKETS</span>
      </div>

      <div className="flex items-center space-x-6 shrink-0">
        {indices.map((idx) => {
          const chg = formatChange(idx.change);
          return (
            <button
              key={idx.symbol}
              onClick={() => idx.instrumentId && onSelectInstrument?.(idx.instrumentId, idx.symbol)}
              className="flex items-center space-x-2.5 hover:bg-surface-elevated px-2 py-0.5 rounded transition-colors text-left"
            >
              <span className="font-semibold text-slate-200">{idx.symbol}</span>
              <span className="text-slate-400 tabular-nums">
                {idx.price.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </span>
              <span
                className={`inline-flex items-center space-x-0.5 tabular-nums font-semibold ${
                  chg.isPositive ? "text-emerald-400" : chg.isNegative ? "text-coral" : "text-slate-400"
                }`}
              >
                {chg.isPositive ? (
                  <TrendingUp className="h-3 w-3" />
                ) : chg.isNegative ? (
                  <TrendingDown className="h-3 w-3" />
                ) : (
                  <Minus className="h-3 w-3" />
                )}
                <span>{chg.text}</span>
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
};
