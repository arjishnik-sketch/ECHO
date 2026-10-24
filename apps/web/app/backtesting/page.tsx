"use client";

import React, { useEffect, useState } from "react";
import {
  History,
  Play,
  TrendingUp,
  Percent,
  Sliders,
  DollarSign,
  ShieldAlert,
  Loader2,
  BarChart2,
  Calendar,
  Layers,
  CheckCircle2,
  XCircle,
} from "lucide-react";
import {
  fetchInstruments,
  executeBacktest,
  fetchBacktestRuns,
  Instrument,
  BacktestResponse,
  BacktestSummary,
} from "@/lib/api";

export default function BacktestingPage() {
  const [instruments, setInstruments] = useState<Instrument[]>([]);
  const [selectedInstId, setSelectedInstId] = useState<number | null>(null);
  const [timeframe, setTimeframe] = useState<string>("1d");
  const [initialCapital, setInitialCapital] = useState<number>(100000);
  const [feeBps, setFeeBps] = useState<number>(10);
  const [slippageBps, setSlippageBps] = useState<number>(5);
  const [holdingBars, setHoldingBars] = useState<number>(5);

  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [currentBacktest, setCurrentBacktest] = useState<BacktestResponse | null>(null);
  const [pastRuns, setPastRuns] = useState<BacktestSummary[]>([]);

  useEffect(() => {
    fetchInstruments({ limit: 50 })
      .then((res) => {
        setInstruments(res.items);
        if (res.items.length > 0) {
          setSelectedInstId((prev) => prev || res.items[0].id);
        }
      })
      .catch((err) => setError(`Failed to load instruments: ${err.message}`));

    fetchBacktestRuns()
      .then((res) => setPastRuns(res.items))
      .catch((err) => console.error("Failed to load past backtest runs:", err));
  }, []);

  const handleRunBacktest = async () => {
    if (!selectedInstId) return;

    setLoading(true);
    setError(null);

    try {
      const res = await executeBacktest({
        instrument_id: selectedInstId,
        timeframe,
        initial_capital: initialCapital,
        fee_bps: feeBps,
        slippage_bps: slippageBps,
        holding_bars: holdingBars,
      });
      setCurrentBacktest(res);
      // Refresh past runs list
      fetchBacktestRuns()
        .then((runsRes) => setPastRuns(runsRes.items))
        .catch(() => null);
    } catch (err: any) {
      console.error("Backtest failed:", err);
      setError(err.message || "Failed to execute historical backtest simulation.");
    } finally {
      setLoading(false);
    }
  };

  const selectedInst = instruments.find((i) => i.id === selectedInstId);

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <div className="inline-flex items-center space-x-2 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-medium text-primary font-mono mb-2">
          <span>SIMULATION PIPELINE ACTIVE</span>
          <span>•</span>
          <span>PROMPT 4/4 REPRODUCIBILITY</span>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          Historical Backtesting Studio
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Chronological walk-forward strategy simulation with explicit transaction costs, slippage
          deductions, benchmark comparisons, and zero future leakage.
        </p>
      </div>

      {/* Backtest Configuration Controls */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
        <h2 className="text-sm font-semibold text-white uppercase font-mono tracking-wider flex items-center space-x-2">
          <Sliders className="h-4 w-4 text-primary" />
          <span>Execution & Capital Parameters</span>
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4 text-xs font-mono">
          {/* Target Instrument */}
          <div className="xl:col-span-2">
            <label className="block text-slate-400 mb-1">TARGET ASSET</label>
            <select
              value={selectedInstId || ""}
              onChange={(e) => setSelectedInstId(Number(e.target.value))}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-white focus:outline-none focus:border-primary"
            >
              {instruments.map((inst) => (
                <option key={inst.id} value={inst.id}>
                  {inst.symbol} ({inst.exchange_code}) - {inst.name}
                </option>
              ))}
            </select>
          </div>

          {/* Timeframe */}
          <div>
            <label className="block text-slate-400 mb-1">TIMEFRAME</label>
            <select
              value={timeframe}
              onChange={(e) => setTimeframe(e.target.value)}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-white focus:outline-none focus:border-primary"
            >
              <option value="1d">1D (Daily)</option>
              <option value="1wk">1WK (Weekly)</option>
            </select>
          </div>

          {/* Initial Capital */}
          <div>
            <label className="block text-slate-400 mb-1">STARTING CAPITAL</label>
            <input
              type="number"
              value={initialCapital}
              onChange={(e) => setInitialCapital(Number(e.target.value))}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-white focus:outline-none focus:border-primary"
            />
          </div>

          {/* Fee BPS */}
          <div>
            <label className="block text-slate-400 mb-1">FEE (BPS / SIDE)</label>
            <input
              type="number"
              step="1"
              value={feeBps}
              onChange={(e) => setFeeBps(Number(e.target.value))}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-white focus:outline-none focus:border-primary"
            />
          </div>

          {/* Slippage BPS */}
          <div>
            <label className="block text-slate-400 mb-1">SLIPPAGE (BPS)</label>
            <input
              type="number"
              step="1"
              value={slippageBps}
              onChange={(e) => setSlippageBps(Number(e.target.value))}
              className="w-full rounded border border-border bg-surface-elevated px-3 py-2 text-white focus:outline-none focus:border-primary"
            />
          </div>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-border">
          <div className="text-xs text-slate-500 font-mono">
            {selectedInst ? `Simulating ${selectedInst.provider_ticker} • Holding: ${holdingBars} bars` : "Select asset"}
          </div>
          <button
            onClick={handleRunBacktest}
            disabled={loading || !selectedInstId}
            className="flex items-center space-x-2 rounded-lg bg-primary hover:bg-primary-hover px-5 py-2 text-xs font-mono font-bold text-slate-950 transition-colors disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            <span>{loading ? "Simulating Historical Decisions..." : "Execute Walk-Forward Backtest"}</span>
          </button>
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="rounded-lg border border-red-900/50 bg-red-950/20 p-4 text-xs font-mono text-red-300">
          <div className="flex items-center space-x-2">
            <ShieldAlert className="h-4 w-4 text-red-400" />
            <span>{error}</span>
          </div>
        </div>
      )}

      {/* Results Dashboard */}
      {currentBacktest && (
        <div className="space-y-6">
          {/* Header summary */}
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-border pb-3">
            <div>
              <div className="flex items-center space-x-3">
                <h2 className="text-xl font-bold text-white">
                  {currentBacktest.symbol} ({currentBacktest.exchange_code}) Simulation Results
                </h2>
                <span className="font-mono text-xs rounded bg-surface-elevated px-2 py-0.5 text-primary border border-border">
                  {currentBacktest.timeframe.toUpperCase()}
                </span>
              </div>
              <p className="text-xs text-slate-400 font-mono mt-1">
                Run ID: {currentBacktest.run_id} • Strategy: {currentBacktest.strategy_version}
              </p>
            </div>
            <div className="text-xs font-mono text-slate-400">
              Coverage: {currentBacktest.sample_coverage.active_simulation_bars || 0} bars simulated
            </div>
          </div>

          {/* Performance KPIs Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 font-mono">
            <div className="rounded border border-border bg-surface p-4">
              <span className="text-[11px] text-slate-500">TOTAL RETURN</span>
              <div
                className={`text-lg font-bold mt-1 ${
                  currentBacktest.metrics.total_return >= 0 ? "text-emerald-400" : "text-red-400"
                }`}
              >
                {(currentBacktest.metrics.total_return * 100).toFixed(2)}%
              </div>
            </div>

            <div className="rounded border border-border bg-surface p-4">
              <span className="text-[11px] text-slate-500">CAGR</span>
              <div
                className={`text-lg font-bold mt-1 ${
                  currentBacktest.metrics.cagr >= 0 ? "text-emerald-400" : "text-red-400"
                }`}
              >
                {(currentBacktest.metrics.cagr * 100).toFixed(2)}%
              </div>
            </div>

            <div className="rounded border border-border bg-surface p-4">
              <span className="text-[11px] text-slate-500">SHARPE RATIO</span>
              <div className="text-lg font-bold text-white mt-1">
                {currentBacktest.metrics.sharpe_ratio.toFixed(2)}
              </div>
            </div>

            <div className="rounded border border-border bg-surface p-4">
              <span className="text-[11px] text-slate-500">MAX DRAWDOWN</span>
              <div className="text-lg font-bold text-red-400 mt-1">
                -{(currentBacktest.metrics.max_drawdown * 100).toFixed(2)}%
              </div>
            </div>

            <div className="rounded border border-border bg-surface p-4">
              <span className="text-[11px] text-slate-500">WIN RATE</span>
              <div className="text-lg font-bold text-white mt-1">
                {(currentBacktest.metrics.win_rate * 100).toFixed(1)}%
                <span className="text-xs text-slate-500 font-normal ml-1">
                  ({currentBacktest.metrics.winning_trades}/{currentBacktest.metrics.total_trades})
                </span>
              </div>
            </div>

            <div className="rounded border border-border bg-surface p-4">
              <span className="text-[11px] text-slate-500">PROFIT FACTOR</span>
              <div className="text-lg font-bold text-emerald-400 mt-1">
                {currentBacktest.metrics.profit_factor != null
                  ? currentBacktest.metrics.profit_factor.toFixed(2)
                  : "N/A"}
              </div>
            </div>
          </div>

          {/* Benchmark Comparison Pill */}
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border bg-surface-elevated/40 p-4 text-xs font-mono">
            <div className="flex items-center space-x-4">
              <span>
                Benchmark (Buy & Hold):{" "}
                <strong
                  className={
                    currentBacktest.metrics.benchmark_total_return >= 0
                      ? "text-emerald-400"
                      : "text-red-400"
                  }
                >
                  {(currentBacktest.metrics.benchmark_total_return * 100).toFixed(2)}%
                </strong>
              </span>
              <span>•</span>
              <span>
                Alpha:{" "}
                <strong
                  className={
                    currentBacktest.metrics.alpha >= 0 ? "text-emerald-400" : "text-red-400"
                  }
                >
                  {currentBacktest.metrics.alpha >= 0 ? "+" : ""}
                  {(currentBacktest.metrics.alpha * 100).toFixed(2)}%
                </strong>
              </span>
            </div>
            <div className="text-slate-500">
              Annualized Volatility: {(currentBacktest.metrics.annualized_volatility * 100).toFixed(2)}%
            </div>
          </div>

          {/* Trade Log Table */}
          <div className="rounded-xl border border-border bg-surface shadow-xl p-6 space-y-4">
            <h3 className="text-base font-bold text-white">Execution Trade Log</h3>

            {currentBacktest.trades.length === 0 ? (
              <div className="py-8 text-center text-xs font-mono text-slate-500">
                No trades were triggered by signal conditions over the historical test window.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs font-mono">
                  <thead className="border-b border-border bg-surface-elevated uppercase text-slate-400">
                    <tr>
                      <th className="px-4 py-3">#</th>
                      <th className="px-4 py-3">Entry Date & Price</th>
                      <th className="px-4 py-3">Exit Date & Price</th>
                      <th className="px-4 py-3">Gross Ret</th>
                      <th className="px-4 py-3">Fee + Slip</th>
                      <th className="px-4 py-3">Net Return</th>
                      <th className="px-4 py-3">Net PnL</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {currentBacktest.trades.map((tr) => (
                      <tr key={tr.trade_id} className="hover:bg-surface-elevated transition-colors">
                        <td className="px-4 py-3 text-slate-500">{tr.trade_id}</td>
                        <td className="px-4 py-3 text-slate-300">
                          {new Date(tr.entry_timestamp).toISOString().split("T")[0]} • ${tr.entry_price}
                        </td>
                        <td className="px-4 py-3 text-slate-300">
                          {new Date(tr.exit_timestamp).toISOString().split("T")[0]} • ${tr.exit_price}
                        </td>
                        <td className="px-4 py-3 text-slate-400">{(tr.gross_return * 100).toFixed(2)}%</td>
                        <td className="px-4 py-3 text-amber-400/80">
                          ${(tr.total_fees + tr.slippage_cost).toFixed(2)}
                        </td>
                        <td
                          className={`px-4 py-3 font-bold ${
                            tr.net_return >= 0 ? "text-emerald-400" : "text-red-400"
                          }`}
                        >
                          {(tr.net_return * 100).toFixed(2)}%
                        </td>
                        <td
                          className={`px-4 py-3 font-bold ${
                            tr.net_pnl >= 0 ? "text-emerald-400" : "text-red-400"
                          }`}
                        >
                          ${tr.net_pnl.toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Past Runs Drawer */}
      {pastRuns.length > 0 && (
        <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
          <h3 className="text-base font-bold text-white flex items-center space-x-2">
            <History className="h-4 w-4 text-primary" />
            <span>Past Simulation Runs</span>
          </h3>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="border-b border-border bg-surface-elevated uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-2.5">Date</th>
                  <th className="px-4 py-2.5">Asset</th>
                  <th className="px-4 py-2.5">Timeframe</th>
                  <th className="px-4 py-2.5">Trades</th>
                  <th className="px-4 py-2.5">Total Return</th>
                  <th className="px-4 py-2.5">Sharpe</th>
                  <th className="px-4 py-2.5">Max DD</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {pastRuns.map((r) => (
                  <tr key={r.id} className="hover:bg-surface-elevated transition-colors">
                    <td className="px-4 py-2.5 text-slate-400">
                      {new Date(r.created_at).toISOString().split("T")[0]}
                    </td>
                    <td className="px-4 py-2.5 font-bold text-white">{r.symbol}</td>
                    <td className="px-4 py-2.5 text-slate-400">{r.timeframe.toUpperCase()}</td>
                    <td className="px-4 py-2.5 text-slate-300">{r.total_trades}</td>
                    <td
                      className={`px-4 py-2.5 font-bold ${
                        r.total_return >= 0 ? "text-emerald-400" : "text-red-400"
                      }`}
                    >
                      {(r.total_return * 100).toFixed(2)}%
                    </td>
                    <td className="px-4 py-2.5 text-slate-300">{r.sharpe_ratio.toFixed(2)}</td>
                    <td className="px-4 py-2.5 text-red-400">-(r.max_drawdown * 100).toFixed(1)%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
