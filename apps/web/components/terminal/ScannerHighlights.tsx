"use client";

import React, { useEffect, useState } from "react";
import { SlidersHorizontal, ArrowUpRight, TrendingUp, Sparkles } from "lucide-react";
import { fetchScannerResults, ScannerResultRead } from "@/lib/api";
import { formatPrice, formatChange, formatVolume } from "@/lib/formatters";

interface ScannerHighlightsProps {
  onSelectSymbol?: (symbol: string) => void;
  className?: string;
}

export const ScannerHighlights: React.FC<ScannerHighlightsProps> = ({
  onSelectSymbol,
  className = "",
}) => {
  const [results, setResults] = useState<ScannerResultRead[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchScannerResults({ pageSize: 6 })
      .then((res) => {
        if (res && res.results) {
          setResults(res.results);
        }
      })
      .catch((err) => console.error("Scanner highlights fetch error:", err))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className={`flex flex-col border border-border bg-surface rounded-lg overflow-hidden ${className}`}>
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border px-3 py-2 bg-surface-elevated">
        <div className="flex items-center space-x-2">
          <SlidersHorizontal className="h-4 w-4 text-emerald-400" />
          <span className="text-xs font-mono font-bold tracking-wider text-white uppercase">
            Market Scanner Breakouts
          </span>
        </div>
        <span className="text-[10px] text-slate-500 font-mono">HIGH-MOMENTUM & VOLUME PROFILE</span>
      </div>

      {/* Highlights Table */}
      <div className="flex-1 overflow-x-auto">
        <table className="w-full text-left text-xs font-mono">
          <thead className="bg-[#070b14] text-slate-400 border-b border-border text-[10px] uppercase">
            <tr>
              <th className="py-1.5 px-3">Symbol</th>
              <th className="py-1.5 px-3">Exchange</th>
              <th className="py-1.5 px-3 text-right">Close Price</th>
              <th className="py-1.5 px-3 text-right">Analogue Match</th>
              <th className="py-1.5 px-3 text-right">Expected Return</th>
              <th className="py-1.5 px-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#111827]">
            {loading ? (
              <tr>
                <td colSpan={6} className="p-4 text-center text-slate-500 text-xs animate-pulse">
                  Querying cross-market scanner index...
                </td>
              </tr>
            ) : results.length === 0 ? (
              <tr>
                <td colSpan={6} className="p-4 text-center text-slate-500 text-xs">
                  No active scanner alerts currently triggered
                </td>
              </tr>
            ) : (
              results.map((r, idx) => {
                const expChg = formatChange(r.analogue_forward_expectation);
                return (
                  <tr
                    key={r.id || idx}
                    onClick={() => onSelectSymbol?.(r.symbol)}
                    className="hover:bg-surface-elevated/70 transition-colors cursor-pointer group"
                  >
                    <td className="py-2 px-3 font-bold text-white group-hover:text-primary transition-colors">
                      {r.symbol}
                    </td>
                    <td className="py-2 px-3 text-slate-400">{r.exchange_code}</td>
                    <td className="py-2 px-3 text-right tabular-nums text-slate-200">
                      {formatPrice(r.close_price)}
                    </td>
                    <td className="py-2 px-3 text-right tabular-nums text-slate-300">
                      {r.analogue_matches_count ? `${r.analogue_matches_count} matches` : "—"}
                    </td>
                    <td className={`py-2 px-3 text-right tabular-nums font-semibold ${
                      expChg.isPositive ? "text-emerald-400" : expChg.isNegative ? "text-coral" : "text-slate-400"
                    }`}>
                      {expChg.text}
                    </td>
                    <td className="py-2 px-3 text-right">
                      <span className="inline-flex items-center text-primary text-[10px] opacity-0 group-hover:opacity-100 transition-opacity">
                        View <ArrowUpRight className="h-3 w-3 ml-0.5" />
                      </span>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
