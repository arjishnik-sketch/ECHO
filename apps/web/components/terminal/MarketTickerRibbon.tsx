"use client";

import React, { useEffect, useState, useRef } from "react";
import { formatPrice, formatChange } from "@/lib/formatters";
import { TrendingUp, TrendingDown, Minus, Activity, AlertCircle, Clock } from "lucide-react";
import { fetchIndexQuotes, IndexQuoteItem } from "@/lib/api";

export const MarketTickerRibbon: React.FC<{
  onSelectInstrument?: (instrumentId: number, symbol: string) => void;
}> = ({ onSelectInstrument }) => {
  const [indices, setIndices] = useState<IndexQuoteItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [isStale, setIsStale] = useState<boolean>(false);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const isFetchingRef = useRef<boolean>(false);

  useEffect(() => {
    let isMounted = true;

    const loadQuotes = async () => {
      if (isFetchingRef.current) return;
      isFetchingRef.current = true;
      try {
        const data = await fetchIndexQuotes();
        if (!isMounted) return;
        setIndices(data);
        setError(null);
        setIsStale(false);
        setLastUpdated(new Date());
      } catch (err) {
        if (!isMounted) return;
        console.error("Index quotes fetch error:", err);
        // Do not fabricate fallback values; mark stale if we had previous data
        setIndices((prev) => {
          if (prev.length > 0) {
            setIsStale(true);
            return prev;
          }
          setError("Market quotes unavailable");
          return [];
        });
      } finally {
        if (isMounted) setLoading(false);
        isFetchingRef.current = false;
      }
    };

    // Initial load
    loadQuotes();

    // Poll every 30s for delayed quote updates
    const interval = setInterval(() => {
      loadQuotes();
    }, 30000);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  return (
    <div className="flex w-full items-center overflow-x-auto border-y border-border bg-[#070b14] py-1.5 px-4 text-xs font-mono scrollbar-none">
      <div className="flex items-center space-x-2 text-slate-500 text-[11px] uppercase tracking-wider mr-4 shrink-0">
        <Activity className={`h-3 w-3 ${isStale ? "text-amber-400" : "text-primary animate-pulse"}`} />
        <span>MARKETS</span>
        {isStale && (
          <span className="flex items-center space-x-1 text-[10px] text-amber-400 font-semibold bg-amber-950/40 px-1.5 py-0.2 rounded border border-amber-500/30">
            <Clock className="h-2.5 w-2.5" />
            <span>STALE QUOTES (RETRYING)</span>
            {lastUpdated && <span>[{lastUpdated.toLocaleTimeString()}]</span>}
          </span>
        )}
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
