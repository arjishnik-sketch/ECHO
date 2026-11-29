"use client";

import React, { useState, useEffect } from "react";
import { Search, Filter, TrendingUp, TrendingDown, Layers, ArrowUpRight, AlertCircle } from "lucide-react";
import { Instrument, fetchInstruments, fetchBatchQuotes } from "@/lib/api";
import { formatPrice, formatChange } from "@/lib/formatters";

interface WatchlistPanelProps {
  activeInstrumentId: number;
  onSelectInstrument: (instrument: Instrument) => void;
  className?: string;
}

export const WatchlistPanel: React.FC<WatchlistPanelProps> = ({
  activeInstrumentId,
  onSelectInstrument,
  className = "",
}) => {
  const [instruments, setInstruments] = useState<Instrument[]>([]);
  const [quotes, setQuotes] = useState<Record<string, {
    price: number | null;
    change: number | null;
    percent_change: number | null;
    feed_status: string;
    provider: string;
  }>>({});
  const [search, setSearch] = useState("");
  const [exchangeFilter, setExchangeFilter] = useState<string>("ALL");
  const [loading, setLoading] = useState(true);

  // 1. Fetch Instruments Universe
  useEffect(() => {
    fetchInstruments({ limit: 100 })
      .then((res) => {
        if (res && res.items) {
          setInstruments(res.items);
          // Batch fetch quotes for initial symbols
          const topSymbols = res.items.slice(0, 30).map((i) => i.symbol);
          fetchBatchQuotes(topSymbols)
            .then(setQuotes)
            .catch(() => null);
        }
      })
      .catch((err) => console.error("Watchlist fetch failed:", err))
      .finally(() => setLoading(false));
  }, []);

  const filtered = instruments.filter((inst) => {
    const matchesSearch =
      inst.symbol.toLowerCase().includes(search.toLowerCase()) ||
      inst.name.toLowerCase().includes(search.toLowerCase());
    const matchesExchange =
      exchangeFilter === "ALL" || inst.exchange_code.toUpperCase() === exchangeFilter;
    return matchesSearch && matchesExchange;
  });

  return (
    <div className={`flex flex-col border border-border bg-surface rounded-lg overflow-hidden ${className}`}>
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border px-3 py-2 bg-surface-elevated">
        <div className="flex items-center space-x-2">
          <Layers className="h-4 w-4 text-primary" />
          <span className="text-xs font-mono font-bold tracking-wider text-white uppercase">
            Watchlist
          </span>
          <span className="rounded bg-surface px-1.5 py-0.2 text-[10px] font-mono text-slate-400">
            {filtered.length}
          </span>
        </div>

        {/* Exchange Filter Tabs */}
        <div className="inline-flex rounded border border-border bg-surface p-0.5 text-[10px] font-mono">
          {["ALL", "NSE", "BSE"].map((ex) => (
            <button
              key={ex}
              onClick={() => setExchangeFilter(ex)}
              className={`px-1.5 py-0.5 rounded transition-colors ${
                exchangeFilter === ex
                  ? "bg-primary text-black font-semibold"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              {ex}
            </button>
          ))}
        </div>
      </div>

      {/* Search Input */}
      <div className="p-2 border-b border-border bg-[#070b14]">
        <div className="relative flex items-center">
          <Search className="absolute left-2.5 h-3.5 w-3.5 text-slate-500" />
          <input
            type="text"
            placeholder="Filter symbols (e.g. RELIANCE, TCS)..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded border border-border bg-surface py-1 pl-8 pr-2 text-xs text-white placeholder-slate-500 focus:border-primary focus:outline-none font-mono"
          />
        </div>
      </div>

      {/* Instrument List */}
      <div className="flex-1 overflow-y-auto divide-y divide-[#111827] scrollbar-thin">
        {loading ? (
          <div className="p-6 text-center text-xs font-mono text-slate-500 animate-pulse">
            Loading market universe...
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-6 text-center text-xs font-mono text-slate-500">
            No instruments matched &quot;{search}&quot;
          </div>
        ) : (
          filtered.map((inst) => {
            const isActive = inst.id === activeInstrumentId;
            const quote = quotes[inst.symbol.toUpperCase()];
            const hasQuote = quote && quote.price !== null && quote.price !== undefined;
            const chg = hasQuote && quote.change !== null && quote.change !== undefined
              ? formatChange(quote.change)
              : null;

            return (
              <button
                key={inst.id}
                onClick={() => onSelectInstrument(inst)}
                className={`w-full flex items-center justify-between px-3 py-2 text-left transition-colors font-mono ${
                  isActive
                    ? "bg-primary/10 border-l-2 border-primary"
                    : "hover:bg-surface-elevated/70"
                }`}
              >
                <div className="flex flex-col min-w-0 pr-2">
                  <div className="flex items-center space-x-1.5">
                    <span className="font-bold text-xs text-white truncate">{inst.symbol}</span>
                    <span className="rounded bg-surface-elevated px-1 text-[9px] text-slate-400 border border-border">
                      {inst.exchange_code}
                    </span>
                  </div>
                  <span className="text-[10px] text-slate-500 truncate">{inst.name}</span>
                </div>

                <div className="flex flex-col items-end shrink-0">
                  {hasQuote ? (
                    <>
                      <span className="text-xs font-bold text-slate-200 tabular-nums">
                        {inst.currency === "USD" ? "$" : "₹"}
                        {quote.price!.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </span>
                      {chg ? (
                        <span className={`text-[10px] font-semibold tabular-nums ${chg.isPositive ? "text-emerald-400" : chg.isNegative ? "text-coral" : "text-slate-400"}`}>
                          {chg.text}
                        </span>
                      ) : null}
                    </>
                  ) : (
                    <div className="flex flex-col items-end">
                      <span className="text-[10px] text-slate-500 italic">
                        Unavailable
                      </span>
                      <span className="text-[9px] text-slate-600">
                        No valid quote
                      </span>
                    </div>
                  )}
                </div>
              </button>
            );
          })
        )}
      </div>
    </div>
  );
};
