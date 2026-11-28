"use client";

import React, { useState, useEffect } from "react";
import {
  fetchDeepStockIntelligence,
  fetchCustomTargetProbabilities,
  ModeBDeepIntelligenceReport,
  PriceTargetProbability,
} from "@/lib/api";
import {
  Brain,
  TrendingUp,
  TrendingDown,
  Activity,
  Layers,
  Newspaper,
  Building2,
  PieChart,
  ShieldAlert,
  Target,
  Calculator,
  ChevronRight,
  AlertTriangle,
  CheckCircle2,
  Info,
} from "lucide-react";

interface Props {
  instrumentId: number;
}

export const DeepIntelligenceView: React.FC<Props> = ({ instrumentId }) => {
  const [report, setReport] = useState<ModeBDeepIntelligenceReport | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [activeLayerTab, setActiveLayerTab] = useState<string>("fusion");

  // Custom Probability Calculator state
  const [customHorizon, setCustomHorizon] = useState<number>(30);
  const [customTargets, setCustomTargets] = useState<string>("");
  const [calculatedProbabilities, setCalculatedProbabilities] = useState<PriceTargetProbability[] | null>(null);
  const [calculating, setCalculating] = useState<boolean>(false);

  useEffect(() => {
    let isMounted = true;
    const loadReport = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await fetchDeepStockIntelligence(instrumentId);
        if (isMounted) setReport(data);
      } catch (err: any) {
        if (isMounted) setError(err?.message || "Failed to load deep intelligence");
      } finally {
        if (isMounted) setLoading(false);
      }
    };
    loadReport();
    return () => {
      isMounted = false;
    };
  }, [instrumentId]);

  const handleCalculateCustom = async () => {
    if (!customTargets.trim()) return;
    setCalculating(true);
    try {
      const res = await fetchCustomTargetProbabilities(instrumentId, customHorizon, customTargets);
      setCalculatedProbabilities(res);
    } catch (err: any) {
      console.error("Probability calculation error:", err);
    } finally {
      setCalculating(false);
    }
  };

  if (loading) {
    return (
      <div className="p-8 rounded-xl border border-border bg-surface animate-pulse space-y-4">
        <div className="h-6 w-1/3 bg-surface-elevated rounded" />
        <div className="h-32 bg-surface-elevated rounded" />
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="p-6 rounded-xl border border-border bg-surface text-muted-foreground text-sm flex items-center space-x-3">
        <Info className="h-5 w-5 text-amber-400 flex-shrink-0" />
        <span>Deep intelligence currently unavailable for this scrip ({error || "No data"}).</span>
      </div>
    );
  }

  const getStanceBadge = (bias: string) => {
    switch (bias.toLowerCase()) {
      case "bullish":
        return "text-emerald-400 bg-emerald-950/60 border-emerald-800";
      case "bearish":
        return "text-rose-400 bg-rose-950/60 border-rose-800";
      default:
        return "text-slate-300 bg-slate-900 border-slate-700";
    }
  };

  const default10dProbabilities = report.multi_horizon_forecasts?.["10d"]?.target_probabilities || [];
  const displayProbabilities = calculatedProbabilities || default10dProbabilities;

  return (
    <div className="space-y-6">
      {/* Header Panel: Overall Bias, Conviction & Fusion Rationale */}
      <div className="p-6 rounded-xl border border-border bg-surface space-y-4">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-border pb-4">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 rounded-lg bg-primary/10 border border-primary/20 text-primary">
              <Brain className="h-6 w-6" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h2 className="text-xl font-bold text-foreground tracking-tight">
                  Deep Stock Intelligence (Mode B)
                </h2>
                <span className="text-xs px-2 py-0.5 rounded font-mono border border-border text-muted-foreground">
                  {report.data_provenance}
                </span>
              </div>
              <p className="text-xs text-muted-foreground mt-0.5">
                Cross-layer evidence synthesis across Technical, News, Fundamentals, Sector, Macro, and Analogues.
              </p>
            </div>
          </div>

          <div className="flex items-center space-x-3 text-right">
            <div>
              <span className="text-xs text-muted-foreground block">Composite Conviction</span>
              <span className="text-xl font-bold font-mono text-primary">
                {report.composite_conviction.toFixed(1)}
                <span className="text-xs text-muted-foreground font-normal">/100</span>
              </span>
            </div>
            <div
              className={`px-3 py-1.5 rounded-lg border font-semibold text-xs uppercase ${getStanceBadge(
                report.overall_directional_bias
              )}`}
            >
              {report.overall_directional_bias.replace(/_/g, " ")}
            </div>
          </div>
        </div>

        {/* Fusion Rationale & Invalidation */}
        <div className="space-y-2 text-xs">
          <p className="text-sm font-medium text-slate-200 leading-relaxed">
            {report.fusion_rationale}
          </p>

          {/* Agreements & Contradictions Callout */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2">
            {report.agreements.length > 0 && (
              <div className="p-3 rounded-lg bg-emerald-950/20 border border-emerald-900/40 text-emerald-300">
                <span className="font-semibold block mb-1 flex items-center space-x-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                  <span>Confluent Layer Alignment:</span>
                </span>
                <ul className="list-disc list-inside space-y-0.5 text-[11px] text-slate-300">
                  {report.agreements.map((ag, i) => (
                    <li key={i}>{ag}</li>
                  ))}
                </ul>
              </div>
            )}

            {report.contradictions.length > 0 && (
              <div className="p-3 rounded-lg bg-rose-950/20 border border-rose-900/40 text-rose-300">
                <span className="font-semibold block mb-1 flex items-center space-x-1.5">
                  <AlertTriangle className="h-3.5 w-3.5 text-rose-400" />
                  <span>Cross-Layer Friction / Contradictions:</span>
                </span>
                <ul className="list-disc list-inside space-y-0.5 text-[11px] text-slate-300">
                  {report.contradictions.map((ct, i) => (
                    <li key={i}>{ct}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Probabilistic Price Targets: Touch vs Close */}
      <div className="p-6 rounded-xl border border-border bg-surface space-y-4">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
          <div>
            <div className="flex items-center space-x-2">
              <Target className="h-5 w-5 text-primary" />
              <h3 className="text-base font-bold text-foreground">
                Price-Target Probabilities (Touch vs. Close)
              </h3>
            </div>
            <p className="text-xs text-muted-foreground mt-0.5">
              Mathematically distinguishes probability of reaching a target price at ANY point during horizon (First Passage) versus closing at or beyond target at horizon maturity.
            </p>
          </div>

          {/* Interactive Calculator Drawer */}
          <div className="flex items-center space-x-2">
            <input
              type="text"
              placeholder="e.g. 1200, 1300, 1400"
              value={customTargets}
              onChange={(e) => setCustomTargets(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-border bg-surface-elevated text-xs font-mono text-foreground placeholder:text-muted-foreground w-48 focus:outline-none focus:border-primary"
            />
            <select
              value={customHorizon}
              onChange={(e) => setCustomHorizon(Number(e.target.value))}
              className="px-2.5 py-1.5 rounded-lg border border-border bg-surface-elevated text-xs font-mono text-foreground focus:outline-none"
            >
              <option value={10}>10 Days</option>
              <option value={30}>30 Days</option>
              <option value={60}>60 Days</option>
              <option value={90}>90 Days</option>
            </select>
            <button
              onClick={handleCalculateCustom}
              disabled={calculating || !customTargets.trim()}
              className="px-3 py-1.5 rounded-lg bg-primary text-primary-foreground font-semibold text-xs hover:bg-primary-hover transition-colors disabled:opacity-50 flex items-center space-x-1"
            >
              <Calculator className="h-3.5 w-3.5" />
              <span>{calculating ? "..." : "Calculate"}</span>
            </button>
          </div>
        </div>

        {/* Target Probabilities Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-border text-muted-foreground font-mono">
                <th className="py-2.5 px-3">Target Price</th>
                <th className="py-2.5 px-3">Expected Return</th>
                <th className="py-2.5 px-3">Touch Probability (First Passage)</th>
                <th className="py-2.5 px-3">Close Probability (Terminal)</th>
                <th className="py-2.5 px-3">Touch 95% CI</th>
                <th className="py-2.5 px-3">Event Type</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/60 font-mono">
              {displayProbabilities.map((tp, idx) => (
                <tr key={idx} className="hover:bg-surface-elevated/40 transition-colors">
                  <td className="py-2 px-3 font-bold text-foreground">
                    ₹{tp.target_price.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                  </td>
                  <td
                    className={`py-2 px-3 font-semibold ${
                      tp.target_return_pct >= 0 ? "text-emerald-400" : "text-rose-400"
                    }`}
                  >
                    {tp.target_return_pct >= 0 ? "+" : ""}
                    {tp.target_return_pct.toFixed(1)}%
                  </td>
                  <td className="py-2 px-3">
                    <div className="flex items-center space-x-2">
                      <span className="font-bold text-primary">
                        {(tp.touch_probability * 100).toFixed(1)}%
                      </span>
                      <div className="w-16 h-1.5 rounded-full bg-slate-800 overflow-hidden">
                        <div
                          className="h-full bg-primary rounded-full"
                          style={{ width: `${tp.touch_probability * 100}%` }}
                        />
                      </div>
                    </div>
                  </td>
                  <td className="py-2 px-3">
                    <span className="text-slate-300">
                      {(tp.close_probability * 100).toFixed(1)}%
                    </span>
                  </td>
                  <td className="py-2 px-3 text-muted-foreground text-[11px]">
                    [{(tp.touch_ci_95[0] * 100).toFixed(0)}%, {(tp.touch_ci_95[1] * 100).toFixed(0)}%]
                  </td>
                  <td className="py-2 px-3">
                    <span
                      className={`text-[10px] font-semibold px-2 py-0.5 rounded border ${
                        tp.event_type === "UPSIDE"
                          ? "text-emerald-400 bg-emerald-950/40 border-emerald-900"
                          : "text-rose-400 bg-rose-950/40 border-rose-900"
                      }`}
                    >
                      {tp.event_type}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 4 Conditional Scenarios */}
      <div className="p-6 rounded-xl border border-border bg-surface space-y-4">
        <h3 className="text-base font-bold text-foreground">
          Forward Scenario Analysis (Bull, Base, Bear, Tail-Risk)
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {report.scenarios.map((sc) => {
            const isBull = sc.scenario_name === "BULL_CASE";
            const isBear = sc.scenario_name === "BEAR_CASE";
            const isTail = sc.scenario_name === "TAIL_RISK";
            const borderColor = isBull
              ? "border-emerald-800/80 bg-emerald-950/20"
              : isBear
              ? "border-rose-800/80 bg-rose-950/20"
              : isTail
              ? "border-purple-800/80 bg-purple-950/20"
              : "border-border bg-surface-elevated/40";

            return (
              <div
                key={sc.scenario_name}
                className={`p-4 rounded-xl border ${borderColor} flex flex-col justify-between space-y-3`}
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold uppercase tracking-wider text-foreground">
                      {sc.scenario_name.replace(/_/g, " ")}
                    </span>
                    <span className="text-xs font-mono font-bold text-primary">
                      {(sc.probability * 100).toFixed(0)}% Prob
                    </span>
                  </div>

                  <div className="mt-3">
                    <span className="text-xs text-muted-foreground block">Target Range</span>
                    <span className="text-sm font-bold font-mono text-foreground">
                      ₹{sc.target_price_low.toLocaleString("en-IN")} – ₹{sc.target_price_high.toLocaleString("en-IN")}
                    </span>
                    <span
                      className={`text-[11px] font-mono block mt-0.5 ${
                        sc.expected_return_range_pct[0] >= 0 ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {sc.expected_return_range_pct[0] >= 0 ? "+" : ""}
                      {sc.expected_return_range_pct[0]}% to {sc.expected_return_range_pct[1]}%
                    </span>
                  </div>

                  <div className="mt-3 space-y-1 text-xs">
                    <span className="text-muted-foreground text-[11px] block font-medium">Catalysts:</span>
                    <p className="text-slate-300 text-[11px] leading-snug truncate">
                      {sc.key_catalysts[0]}
                    </p>
                  </div>
                </div>

                <div className="pt-2 border-t border-border/60 text-[10px] text-muted-foreground">
                  Invalidation: {sc.invalidation_criteria[0]}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Layer-by-Layer Subsystem Tabs */}
      <div className="p-6 rounded-xl border border-border bg-surface space-y-4">
        <div className="flex items-center space-x-2 border-b border-border pb-2 overflow-x-auto text-xs">
          {[
            { key: "fusion", label: "Layer Contributions", icon: Layers },
            { key: "news", label: "News Intelligence", icon: Newspaper },
            { key: "fundamentals", label: "Fundamental Health", icon: Building2 },
            { key: "sector_macro", label: "Sector & Macro", icon: PieChart },
          ].map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.key}
                onClick={() => setActiveLayerTab(tab.key)}
                className={`flex items-center space-x-2 px-3 py-1.5 rounded-lg font-medium transition-colors ${
                  activeLayerTab === tab.key
                    ? "bg-primary text-primary-foreground font-semibold"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {/* Tab 1: Layer Contributions */}
        {activeLayerTab === "fusion" && (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3 text-center text-xs">
            {Object.entries(report.layer_contributions).map(([layer, score]) => (
              <div key={layer} className="p-3 rounded-lg border border-border bg-surface-elevated">
                <span className="text-[11px] text-muted-foreground uppercase font-mono block">
                  {layer}
                </span>
                <span
                  className={`text-base font-mono font-bold mt-1 block ${
                    score >= 0.15
                      ? "text-emerald-400"
                      : score <= -0.15
                      ? "text-rose-400"
                      : "text-slate-300"
                  }`}
                >
                  {score >= 0 ? "+" : ""}
                  {score.toFixed(2)}
                </span>
              </div>
            ))}
          </div>
        )}

        {/* Tab 2: News Intelligence */}
        {activeLayerTab === "news" && (
          <div className="space-y-3">
            <div className="text-xs text-muted-foreground">
              {report.news_intelligence.evidence?.summary}
            </div>
            <div className="space-y-2">
              {report.news_intelligence.recent_articles.map((item) => (
                <div
                  key={item.id}
                  className="p-3 rounded-lg border border-border bg-surface-elevated/40 space-y-1.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-foreground">
                      {item.headline}
                    </span>
                    <span
                      className={`text-[10px] font-mono px-1.5 py-0.2 rounded border ${
                        item.sentiment === "POSITIVE"
                          ? "text-emerald-400 bg-emerald-950/40 border-emerald-900"
                          : item.sentiment === "NEGATIVE"
                          ? "text-rose-400 bg-rose-950/40 border-rose-900"
                          : "text-slate-400 bg-slate-900 border-slate-800"
                      }`}
                    >
                      {item.sentiment}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-300 leading-snug">
                    {item.summary}
                  </p>
                  <div className="flex items-center justify-between text-[10px] text-muted-foreground font-mono pt-1">
                    <span>Source: {item.source} (Rel: {(item.source_reliability * 100).toFixed(0)}%)</span>
                    <span>{new Date(item.published_at).toLocaleDateString()}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tab 3: Fundamental Intelligence */}
        {activeLayerTab === "fundamentals" && report.fundamental_intelligence && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-3 text-center">
              <div className="p-3 rounded-lg border border-border bg-surface-elevated">
                <span className="text-muted-foreground text-[11px] block">Health Score</span>
                <span className="text-lg font-bold font-mono text-primary">
                  {report.fundamental_intelligence.financial_health_score}/100
                </span>
              </div>
              <div className="p-3 rounded-lg border border-border bg-surface-elevated">
                <span className="text-muted-foreground text-[11px] block">Piotroski F-Score</span>
                <span className="text-lg font-bold font-mono text-emerald-400">
                  {report.fundamental_intelligence.piotroski_f_score !== undefined && report.fundamental_intelligence.piotroski_f_score !== null
                    ? `${report.fundamental_intelligence.piotroski_f_score}/9`
                    : "N/A"}
                </span>
                <span className="text-[10px] text-muted-foreground block">Accounting Quality</span>
              </div>
              <div className="p-3 rounded-lg border border-border bg-surface-elevated">
                <span className="text-muted-foreground text-[11px] block">Altman Z-Score</span>
                <span className="text-lg font-bold font-mono text-foreground">
                  {report.fundamental_intelligence.altman_z_score !== undefined && report.fundamental_intelligence.altman_z_score !== null
                    ? report.fundamental_intelligence.altman_z_score.toFixed(2)
                    : "N/A"}
                </span>
                <span className="text-[10px] text-primary block">
                  {report.fundamental_intelligence.altman_zone || "N/A"}
                </span>
              </div>
              <div className="p-3 rounded-lg border border-border bg-surface-elevated">
                <span className="text-muted-foreground text-[11px] block">P/E Ratio</span>
                <span className="text-lg font-bold font-mono text-foreground">
                  {report.fundamental_intelligence.pe_ratio || "N/A"}x
                </span>
                <span className="text-[10px] text-muted-foreground block">
                  Ind PE: {report.fundamental_intelligence.industry_pe || "N/A"}x
                </span>
              </div>
              <div className="p-3 rounded-lg border border-border bg-surface-elevated">
                <span className="text-muted-foreground text-[11px] block">ROCE</span>
                <span className="text-lg font-bold font-mono text-emerald-400">
                  {report.fundamental_intelligence.roce_pct?.toFixed(1) || "N/A"}%
                </span>
              </div>
              <div className="p-3 rounded-lg border border-border bg-surface-elevated">
                <span className="text-muted-foreground text-[11px] block">Debt to Equity</span>
                <span className="text-lg font-bold font-mono text-foreground">
                  {report.fundamental_intelligence.debt_to_equity?.toFixed(2) || "0.00"}
                </span>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-[11px]">
              <div className="p-3 rounded-lg border border-emerald-900/40 bg-emerald-950/20 text-slate-300">
                <span className="font-semibold text-emerald-400 block mb-1">Key Strengths:</span>
                <ul className="list-disc list-inside space-y-0.5">
                  {report.fundamental_intelligence.strengths.map((s, i) => (
                    <li key={i}>{s}</li>
                  ))}
                </ul>
              </div>
              <div className="p-3 rounded-lg border border-rose-900/40 bg-rose-950/20 text-slate-300">
                <span className="font-semibold text-rose-400 block mb-1">Red Flags / Risks:</span>
                <ul className="list-disc list-inside space-y-0.5">
                  {report.fundamental_intelligence.red_flags.length > 0 ? (
                    report.fundamental_intelligence.red_flags.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))
                  ) : (
                    <li>No major balance sheet red flags identified.</li>
                  )}
                </ul>
              </div>
            </div>
          </div>
        )}

        {/* Tab 4: Sector & Macro */}
        {activeLayerTab === "sector_macro" && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            {report.sector_intelligence && (
              <div className="p-4 rounded-lg border border-border bg-surface-elevated space-y-2">
                <span className="font-bold text-foreground block">
                  Sector: {report.sector_intelligence.sector_name}
                </span>
                <div className="flex items-center justify-between text-muted-foreground">
                  <span>Relative Strength vs Nifty:</span>
                  <span className="font-mono font-bold text-foreground">
                    {report.sector_intelligence.relative_strength_vs_nifty.toFixed(2)}x
                  </span>
                </div>
                <div className="flex items-center justify-between text-muted-foreground">
                  <span>Leadership Rank:</span>
                  <span className="font-mono font-bold text-primary">
                    #{report.sector_intelligence.sector_leadership_rank}
                  </span>
                </div>
                <p className="text-[11px] text-slate-300 pt-1 border-t border-border/60">
                  {report.sector_intelligence.stock_vs_sector_divergence}
                </p>
              </div>
            )}

            {report.macro_intelligence && (
              <div className="p-4 rounded-lg border border-border bg-surface-elevated space-y-2">
                <span className="font-bold text-foreground block">
                  Macro Climate & Volatility
                </span>
                <div className="flex items-center justify-between text-muted-foreground">
                  <span>India VIX:</span>
                  <span className="font-mono font-bold text-emerald-400">
                    {report.macro_intelligence.india_vix.toFixed(2)} ({report.macro_intelligence.vix_regime})
                  </span>
                </div>
                <div className="flex items-center justify-between text-muted-foreground">
                  <span>Advance / Decline Breadth:</span>
                  <span className="font-mono font-bold text-foreground">
                    {report.macro_intelligence.market_breadth_advance_decline.toFixed(2)}
                  </span>
                </div>
                <p className="text-[11px] text-slate-300 pt-1 border-t border-border/60">
                  Posture: {report.macro_intelligence.macro_risk_posture.replace(/_/g, " ")}
                </p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
