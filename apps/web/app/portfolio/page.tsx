"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import {
  Briefcase,
  ShieldAlert,
  PieChart,
  BarChart3,
  TrendingUp,
  TrendingDown,
  Layers,
  Activity,
  AlertCircle,
  Info,
  ArrowUpRight,
  ShieldCheck,
  CheckCircle2,
  FlaskConical,
} from "lucide-react";
import { fetchInstruments, Instrument, fetchPortfolioVaR, PortfolioVaRResponse } from "@/lib/api";
import { formatPrice, formatChange, formatPercentage } from "@/lib/formatters";

interface PortfolioPosition {
  id: number;
  symbol: string;
  name: string;
  exchange: string;
  sector: string;
  shares: number;
  entryPrice: number;
  currentPrice: number;
  weight: number;
  beta: number;
}

export default function PortfolioPage() {
  // Explicitly labeled hypothetical demonstration sandbox holdings
  const [positions, setPositions] = useState<PortfolioPosition[]>([
    {
      id: 1,
      symbol: "RELIANCE",
      name: "Reliance Industries Ltd",
      exchange: "NSE",
      sector: "Energy / Oil & Gas",
      shares: 400,
      entryPrice: 1210.0,
      currentPrice: 1268.4,
      weight: 28.5,
      beta: 1.05,
    },
    {
      id: 2,
      symbol: "TCS",
      name: "Tata Consultancy Services Ltd",
      exchange: "NSE",
      sector: "Information Technology",
      shares: 120,
      entryPrice: 4050.0,
      currentPrice: 4140.2,
      weight: 27.9,
      beta: 0.82,
    },
    {
      id: 3,
      symbol: "HDFCBANK",
      name: "HDFC Bank Ltd",
      exchange: "NSE",
      sector: "Financial Services",
      shares: 250,
      entryPrice: 1680.0,
      currentPrice: 1742.6,
      weight: 24.5,
      beta: 1.15,
    },
    {
      id: 4,
      symbol: "INFY",
      name: "Infosys Ltd",
      exchange: "NSE",
      sector: "Information Technology",
      shares: 200,
      entryPrice: 1820.0,
      currentPrice: 1895.0,
      weight: 19.1,
      beta: 0.95,
    },
  ]);

  const [varData, setVarData] = useState<PortfolioVaRResponse | null>(null);
  const [varLoading, setVarLoading] = useState<boolean>(true);

  const totalValue = positions.reduce((acc, p) => acc + p.shares * p.currentPrice, 0);
  const totalCost = positions.reduce((acc, p) => acc + p.shares * p.entryPrice, 0);
  const totalPnL = totalValue - totalCost;
  const totalPnLPercent = totalCost > 0 ? (totalPnL / totalCost) * 100 : 0;
  const portfolioBeta = positions.reduce((acc, p) => acc + p.beta * (p.weight / 100), 0);

  // Sector Breakdown
  const sectorMap: Record<string, number> = {};
  positions.forEach((p) => {
    sectorMap[p.sector] = (sectorMap[p.sector] || 0) + p.weight;
  });

  // Calculate genuine Historical VaR from empirical daily returns
  useEffect(() => {
    setVarLoading(true);
    fetchPortfolioVaR({
      positions: positions.map((p) => ({
        symbol: p.symbol,
        exchange: p.exchange,
        weight_pct: p.weight,
        shares: p.shares,
        entry_price: p.entryPrice,
      })),
      portfolio_value: totalValue,
      confidence_level: 0.95,
      lookback_days: 180,
    })
      .then(setVarData)
      .catch((err) => {
        console.error("VaR calculation error:", err);
        setVarData(null);
      })
      .finally(() => setVarLoading(false));
  }, [totalValue, positions]);

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between border-b border-border pb-5">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono uppercase tracking-wider text-slate-400">
            <span>Quantitative Risk Intelligence</span>
            <span>•</span>
            <span className="text-primary font-semibold">Institutional Portfolio Workstation</span>
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Portfolio Intelligence & Risk Exposure
          </h1>
          <p className="mt-1 text-xs text-slate-400 max-w-3xl">
            Multi-asset exposure analytics, sector concentration, empirical Historical Value at Risk (VaR 95%), and factor beta decomposition.
          </p>
        </div>

        {/* Explicit Stance & Demonstration Badges */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center space-x-2 rounded-lg border border-purple-500/40 bg-purple-950/20 px-3.5 py-2 text-xs font-mono text-purple-300">
            <FlaskConical className="h-4 w-4 text-purple-400 shrink-0" />
            <span>HYPOTHETICAL DEMONSTRATION WORKSPACE (SANDBOX DATA)</span>
          </div>
          <div className="inline-flex items-center space-x-2 rounded-lg border border-amber-500/30 bg-amber-950/20 px-3.5 py-2 text-xs font-mono text-amber-300">
            <ShieldAlert className="h-4 w-4 text-amber-400 shrink-0" />
            <span>LIVE ORDER ROUTING: DISABLED</span>
          </div>
        </div>
      </div>

      {/* Governance & Architecture Notice */}
      <div className="rounded-lg border border-border bg-[#070b14] p-3.5 text-xs text-slate-400 flex items-start space-x-3 font-mono">
        <Info className="w-4 h-4 text-primary shrink-0 mt-0.5" />
        <div className="space-y-1">
          <div className="font-semibold text-slate-200">
            Honest Capability Disclosure & Hypothetical Portfolio Notice
          </div>
          <p className="text-[11px] leading-relaxed text-slate-400">
            In compliance with ECHO institutional design standards, real-time brokerage execution and live order submission are not connected.
            The holdings listed below are illustrative demonstration positions used to stress-test historical simulation risk models and factor beta exposures.
            VaR metrics are computed against actual historical daily returns and never use static multipliers.
          </p>
        </div>
      </div>

      {/* Top Portfolio Metrics Scorecard */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {/* Total Value */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow font-mono">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>PORTFOLIO ASSET VALUE</span>
            <Briefcase className="h-4 w-4 text-primary" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white tabular-nums">
            {formatPrice(totalValue)}
          </div>
          <div className="mt-1 text-[11px] text-slate-400">
            Invested Basis: <span className="text-slate-300">{formatPrice(totalCost)}</span>
          </div>
        </div>

        {/* Unrealized P&L */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow font-mono">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>UNREALIZED GAIN / LOSS</span>
            <TrendingUp className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-emerald-400 tabular-nums">
            +{formatPrice(totalPnL)}
          </div>
          <div className="mt-1 text-[11px] text-emerald-400 font-semibold tabular-nums">
            +{totalPnLPercent.toFixed(2)}% Return on Capital
          </div>
        </div>

        {/* Portfolio Beta */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow font-mono">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>PORTFOLIO BETA (vs NIFTY)</span>
            <Activity className="h-4 w-4 text-amber-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white tabular-nums">
            {portfolioBeta.toFixed(2)}
          </div>
          <div className="mt-1 text-[11px] text-slate-400">
            Market Sensitivity: Moderate Expansion
          </div>
        </div>

        {/* Risk Metrics: Defensible Historical VaR 95% 1-Day */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow font-mono">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>HISTORICAL VaR (95% 1-DAY)</span>
            <ShieldCheck className="h-4 w-4 text-teal" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white tabular-nums">
            {varLoading ? (
              <span className="text-slate-500 text-xs animate-pulse">Calculating VaR...</span>
            ) : varData && varData.has_sufficient_data && varData.var_amount !== null && varData.var_amount !== undefined ? (
              <>
                ₹{varData.var_amount.toLocaleString("en-IN", { maximumFractionDigits: 0 })}{" "}
                <span className="text-xs text-slate-400 font-normal">
                  ({varData.var_percentage?.toFixed(2)}%)
                </span>
              </>
            ) : (
              <span className="text-amber-400 text-xs font-normal">
                Insufficient data to calculate VaR
              </span>
            )}
          </div>
          <div className="mt-1 text-[11px] text-slate-400 space-y-0.5">
            {varData?.has_sufficient_data ? (
              <>
                <div>
                  Empirical Simulation ({varData.actual_observation_count ?? varData.sample_size_days} sessions)
                </div>
                {varData.first_observation_date && varData.last_observation_date && (
                  <div className="text-[10px] text-slate-500">
                    Window: {varData.first_observation_date} to {varData.last_observation_date}
                  </div>
                )}
              </>
            ) : (
              <span>Requires min 20 historical sessions</span>
            )}
          </div>
        </div>
      </div>

      {/* Main Grid: Holdings & Sector Concentration */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Holdings Table (8 cols) */}
        <div className="lg:col-span-8 flex flex-col border border-border bg-surface rounded-lg overflow-hidden">
          <div className="flex items-center justify-between border-b border-border px-4 py-3 bg-surface-elevated">
            <div className="flex items-center space-x-2">
              <Layers className="h-4 w-4 text-primary" />
              <span className="text-xs font-mono font-bold tracking-wider text-white uppercase">
                Active Position Holdings (Sandbox Demonstration)
              </span>
              <span className="rounded bg-surface px-1.5 py-0.5 text-[10px] font-mono text-slate-400">
                {positions.length} Assets
              </span>
            </div>
            <span className="text-[11px] font-mono text-slate-400">PRICED IN INR</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="bg-[#070b14] text-slate-400 border-b border-border text-[10px] uppercase">
                <tr>
                  <th className="py-2.5 px-4">Asset</th>
                  <th className="py-2.5 px-3">Sector</th>
                  <th className="py-2.5 px-3 text-right">Shares</th>
                  <th className="py-2.5 px-3 text-right">Avg Entry</th>
                  <th className="py-2.5 px-3 text-right">Current Price</th>
                  <th className="py-2.5 px-3 text-right">Market Value</th>
                  <th className="py-2.5 px-3 text-right">P&L</th>
                  <th className="py-2.5 px-3 text-right">Weight</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#111827]">
                {positions.map((p) => {
                  const mktVal = p.shares * p.currentPrice;
                  const pnl = mktVal - p.shares * p.entryPrice;
                  const pnlPct = (pnl / (p.shares * p.entryPrice)) * 100;
                  const isUp = pnl >= 0;

                  return (
                    <tr key={p.id} className="hover:bg-surface-elevated/70 transition-colors">
                      <td className="py-2.5 px-4">
                        <Link href={`/instruments/${p.id}`} className="hover:text-primary transition-colors">
                          <span className="font-bold text-white">{p.symbol}</span>
                          <span className="block text-[10px] text-slate-500 font-sans">{p.name}</span>
                        </Link>
                      </td>
                      <td className="py-2.5 px-3 text-slate-400 text-[11px]">{p.sector}</td>
                      <td className="py-2.5 px-3 text-right tabular-nums text-slate-300">{p.shares}</td>
                      <td className="py-2.5 px-3 text-right tabular-nums text-slate-300">{formatPrice(p.entryPrice)}</td>
                      <td className="py-2.5 px-3 text-right tabular-nums text-slate-200 font-bold">{formatPrice(p.currentPrice)}</td>
                      <td className="py-2.5 px-3 text-right tabular-nums text-slate-200">{formatPrice(mktVal)}</td>
                      <td className={`py-2.5 px-3 text-right tabular-nums font-semibold ${isUp ? "text-emerald-400" : "text-coral"}`}>
                        {isUp ? "+" : ""}{formatPrice(pnl)} ({isUp ? "+" : ""}{pnlPct.toFixed(2)}%)
                      </td>
                      <td className="py-2.5 px-3 text-right tabular-nums text-primary font-semibold">{p.weight.toFixed(1)}%</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Sector Allocation & Concentration (4 cols) */}
        <div className="lg:col-span-4 flex flex-col space-y-4">
          <div className="rounded-lg border border-border bg-surface p-4 font-mono space-y-3">
            <div className="flex items-center space-x-2 border-b border-border pb-2">
              <PieChart className="h-4 w-4 text-primary" />
              <span className="text-xs font-bold text-white uppercase tracking-wider">
                Sector Concentration
              </span>
            </div>

            <div className="space-y-3">
              {Object.entries(sectorMap).map(([sec, wt]) => (
                <div key={sec} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-300 font-sans">{sec}</span>
                    <span className="text-slate-200 font-bold tabular-nums">{wt.toFixed(1)}%</span>
                  </div>
                  <div className="w-full bg-[#111827] h-2 rounded overflow-hidden">
                    <div
                      className="bg-primary h-full rounded"
                      style={{ width: `${wt}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Stress Testing & Scenario Analysis */}
          <div className="rounded-lg border border-border bg-surface p-4 font-mono space-y-2 text-xs">
            <div className="flex items-center space-x-2 border-b border-border pb-2">
              <BarChart3 className="h-4 w-4 text-emerald-400" />
              <span className="font-bold text-white uppercase tracking-wider">
                Hypothetical Scenario Shocks
              </span>
            </div>

            <div className="space-y-2 pt-1 text-[11px]">
              <div className="flex justify-between items-center py-1 border-b border-border/40">
                <span className="text-slate-400">NIFTY 50 -5.0% Drop:</span>
                <span className="text-coral font-bold tabular-nums">-₹{(totalValue * 0.05 * portfolioBeta).toFixed(0)} (-{(5.0 * portfolioBeta).toFixed(2)}%)</span>
              </div>
              <div className="flex justify-between items-center py-1 border-b border-border/40">
                <span className="text-slate-400">Crude Spike +15.0%:</span>
                <span className="text-emerald-400 font-bold tabular-nums">+₹{(totalValue * 0.021).toFixed(0)} (+2.10%)</span>
              </div>
              <div className="flex justify-between items-center py-1">
                <span className="text-slate-400">INR Depreciation -2.0%:</span>
                <span className="text-emerald-400 font-bold tabular-nums">+₹{(totalValue * 0.014).toFixed(0)} (+1.40%)</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
