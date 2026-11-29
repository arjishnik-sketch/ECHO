"use client";

import React, { useEffect, useState } from "react";
import { formatPrice, formatChange } from "@/lib/formatters";
import { TrendingUp, TrendingDown, Minus, Activity, AlertCircle } from "lucide-react";
import { fetchIndexQuotes, IndexQuoteItem } from "@/lib/api";

export const MarketTickerRibbon: React.FC<{
  onSelectInstrument?: (instrumentId: number, symbol: string) => void;
}> = ({ onSelectInstrument }) => {
  const [indices, setIndices] = useState<IndexQuoteItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchIndexQuotes()
      .then((data) => {
        setIndices(data);
        setError(null);
      })
      .catch((err) => {
        console.error("Index quotes fetch error:", err);
        setError("Market quotes unavailable");
      })
      .finally(() => setLoading(false));

    // Poll every 30s for delayed quote updates
    const interval = setInterval(() => {
      fetchIndexQuotes()
        .then((data) => setIndices(data))
        .catch(() => null);
    }, 30000);

    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex w-full items-center overflow-x-auto border-y border-border bg-[#070b14] py-1.5 px-4 text-xs font-mono scrollbar-none">
      <div className="flex items-center space-x-2 text-slate-500 text-[11px] uppercase tracking-wider mr-4 shrink-0">
        <Activity className="h-3 w-3 text-primary animate-pulse" />
        <span>MARKETS</span>
      </div>

      {loading && indices.length === 0 ? (
        <div className="text-slate-500 text-[11px] animate-pulse">
          Connecting to market data feed...
        </div>
      ) : error && indices.length === 0 ? (
        <div className="flex items-center space-x-1.5 text-amber-400 text-[11px]">
          <AlertCircle className="h-3 w-3" />
          <span>{error}</span>
        </div>
      ) : (
        <div className="flex items-center space-x-6 shrink-0">
          {indices.map((idx) => {
            const hasPrice = idx.price !== null && idx.price !== undefined;
            const chg = idx.change !== null && idx.change !== undefined ? formatChange(idx.change) : null;
            return (
              <button
                key={idx.symbol}
                onClick={() => idx.instrument_id && onSelectInstrument?.(idx.instrument_id, idx.symbol)}
                className="flex items-center space-x-2.5 hover:bg-surface-elevated px-2 py-0.5 rounded transition-colors text-left"
              >
                <span className="font-semibold text-slate-200">{idx.symbol}</span>
                {hasPrice ? (
                  <>
                    <span className="text-slate-400 tabular-nums">
                      {idx.price!.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </span>
                    {chg && (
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
                    )}
                  </>
                ) : (
                  <span className="text-slate-500 text-[10px] italic">
                    Unavailable
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
};
