"use client";

import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import {
  ShieldCheck,
  CheckCircle2,
  XCircle,
  Clock,
  AlertTriangle,
  Play,
  RotateCcw,
  Search,
  ChevronRight,
  X,
  ExternalLink,
  Activity,
  Info,
  BarChart2,
  Layers,
  Hash,
  PlusCircle,
  HelpCircle,
  FileText,
  Percent,
} from "lucide-react";
import {
  fetchPredictions,
  fetchPredictionById,
  createProspectivePrediction,
  triggerEvaluation,
  fetchValidationMetrics,
  fetchEngineVersionComparisons,
  fetchEvaluatorHealth,
  PredictionRecordRead,
  ValidationMetricsSummary,
  EngineVersionComparison,
  EvaluatorHealthStatus,
  EvaluationRunResult,
} from "@/lib/api";
import { useProvider } from "@/context/ProviderContext";
import { DataProvenanceBadge } from "@/components/DataProvenanceBadge";

export default function PredictionsValidationPage() {
  const { selectedProvider, activeProvider, feedStatus } = useProvider();

  // Metrics and Telemetry
  const [metrics, setMetrics] = useState<ValidationMetricsSummary | null>(null);
  const [engineVersions, setEngineVersions] = useState<EngineVersionComparison[]>([]);
  const [health, setHealth] = useState<EvaluatorHealthStatus | null>(null);

  // Predictions List
  const [predictions, setPredictions] = useState<PredictionRecordRead[]>([]);
  const [totalCount, setTotalCount] = useState<number>(0);
  const [loadingList, setLoadingList] = useState<boolean>(true);
  const [loadingMetrics, setLoadingMetrics] = useState<boolean>(true);

  // Filter & Pagination States
  const [selectedHorizon, setSelectedHorizon] = useState<string>("ALL");
  const [selectedStatus, setSelectedStatus] = useState<string>("ALL");
  const [searchSymbol, setSearchSymbol] = useState<string>("");
  const [page, setPage] = useState<number>(1);
  const pageSize = 20;

  // Selected item for Audit Drawer
  const [selectedAuditRecord, setSelectedAuditRecord] = useState<PredictionRecordRead | null>(null);
  const [loadingAudit, setLoadingAudit] = useState<boolean>(false);

  // Prospective Forecast Creation Modal
  const [showCreateModal, setShowCreateModal] = useState<boolean>(false);
  const [newSymbol, setNewSymbol] = useState<string>("RELIANCE");
  const [newExchange, setNewExchange] = useState<string>("NSE");
  const [newHorizon, setNewHorizon] = useState<string>("1d");
  const [newEngineVersion, setNewEngineVersion] = useState<string>("echo-signal-v1.0.0");
  const [isCreating, setIsCreating] = useState<boolean>(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [createSuccess, setCreateSuccess] = useState<string | null>(null);

  // Evaluation Run Trigger State
  const [isEvaluating, setIsEvaluating] = useState<boolean>(false);
  const [evalResult, setEvalResult] = useState<EvaluationRunResult | null>(null);
  const [evalError, setEvalError] = useState<string | null>(null);

  // Load Metrics & Health
  const loadMetricsAndHealth = useCallback(async () => {
    setLoadingMetrics(true);
    try {
      const [m, ev, h] = await Promise.all([
        fetchValidationMetrics({
          horizon: selectedHorizon !== "ALL" ? selectedHorizon : undefined,
        }).catch(() => null),
        fetchEngineVersionComparisons().catch(() => []),
        fetchEvaluatorHealth().catch(() => null),
      ]);
      if (m) setMetrics(m);
      setEngineVersions(ev);
      if (h) setHealth(h);
    } finally {
      setLoadingMetrics(false);
    }
  }, [selectedHorizon]);

  // Load Predictions Ledger
  const loadPredictions = useCallback(async () => {
    setLoadingList(true);
    try {
      const res = await fetchPredictions({
        symbol: searchSymbol.trim() ? searchSymbol.trim().toUpperCase() : undefined,
        horizon: selectedHorizon !== "ALL" ? selectedHorizon : undefined,
        status: selectedStatus !== "ALL" ? selectedStatus : undefined,
        page,
        page_size: pageSize,
      });
      setPredictions(res.items);
      setTotalCount(res.total);
    } catch (err: any) {
      console.error("Error loading predictions:", err);
    } finally {
      setLoadingList(false);
    }
  }, [selectedHorizon, selectedStatus, searchSymbol, page]);

  useEffect(() => {
    loadMetricsAndHealth();
  }, [loadMetricsAndHealth]);

  useEffect(() => {
    loadPredictions();
  }, [loadPredictions]);

  // Handle Evaluator Run
  const handleRunEvaluator = async () => {
    setIsEvaluating(true);
    setEvalError(null);
    setEvalResult(null);
    try {
      const res = await triggerEvaluation({ batch_size: 100, timeout_days: 7 });
      setEvalResult(res);
      // Reload both ledger and metrics
      await Promise.all([loadPredictions(), loadMetricsAndHealth()]);
    } catch (err: any) {
      setEvalError(err.message || "Failed to execute evaluation pass");
    } finally {
      setIsEvaluating(false);
    }
  };

  // Handle Create Prospective Prediction
  const handleCreateProspective = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsCreating(true);
    setCreateError(null);
    setCreateSuccess(null);
    try {
      const created = await createProspectivePrediction({
        symbol: newSymbol.trim().toUpperCase(),
        exchange: newExchange.trim().toUpperCase(),
        horizon: newHorizon,
        engine_version: newEngineVersion.trim(),
      });
      setCreateSuccess(`Prospective prediction created! ID: ${created.id.slice(0, 8)}... (Status: ${created.status})`);
      setShowCreateModal(false);
      // Refresh list
      loadPredictions();
      loadMetricsAndHealth();
    } catch (err: any) {
      setCreateError(err.message || "Failed to record prospective prediction");
    } finally {
      setIsCreating(false);
    }
  };

  // Open Audit Drawer
  const handleOpenAudit = async (pred: PredictionRecordRead) => {
    setSelectedAuditRecord(pred);
    setLoadingAudit(true);
    try {
      const fresh = await fetchPredictionById(pred.id);
      setSelectedAuditRecord(fresh);
    } catch {
      // Keep existing record if fetch fails
    } finally {
      setLoadingAudit(false);
    }
  };

  // Helper formatting functions
  const formatPct = (val?: number | null) => {
    if (val === undefined || val === null) return "—";
    const sign = val > 0 ? "+" : "";
    return `${sign}${(val * 100).toFixed(2)}%`;
  };

  const formatPrice = (val?: number | null) => {
    if (val === undefined || val === null) return "—";
    return val.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  };

  const getDirectionBadge = (dir: string) => {
    switch (dir.toLowerCase()) {
      case "bullish":
      case "up":
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">BULLISH</span>;
      case "bearish":
      case "down":
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/20">BEARISH</span>;
      case "neutral":
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/20">NEUTRAL</span>;
      default:
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-slate-700/50 text-slate-400 border border-slate-600">INSUFFICIENT EV.</span>;
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "PENDING":
        return <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-xs font-medium bg-amber-500/10 text-amber-400 border border-amber-500/20"><Clock className="w-3 h-3" /><span>PENDING</span></span>;
      case "EVALUATED":
        return <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-xs font-medium bg-teal-500/10 text-teal-400 border border-teal-500/20"><CheckCircle2 className="w-3 h-3" /><span>EVALUATED</span></span>;
      case "EXPIRED":
        return <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-xs font-medium bg-slate-700/50 text-slate-400 border border-slate-600"><AlertTriangle className="w-3 h-3" /><span>EXPIRED</span></span>;
      case "FAILED":
        return <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-xs font-medium bg-rose-500/10 text-rose-400 border border-rose-500/20"><XCircle className="w-3 h-3" /><span>FAILED</span></span>;
      default:
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-slate-800 text-slate-400">{status}</span>;
    }
  };

  const getAccuracyIndicator = (pred: PredictionRecordRead) => {
    if (pred.status !== "EVALUATED") {
      return <span className="text-slate-500 font-mono text-xs">Waiting</span>;
    }
    if (pred.is_direction_correct === true) {
      return (
        <span className="inline-flex items-center space-x-1 text-emerald-400 font-medium text-xs">
          <CheckCircle2 className="w-3.5 h-3.5" />
          <span>Correct</span>
        </span>
      );
    }
    if (pred.is_direction_correct === false) {
      return (
        <span className="inline-flex items-center space-x-1 text-rose-400 font-medium text-xs">
          <XCircle className="w-3.5 h-3.5" />
          <span>Incorrect</span>
        </span>
      );
    }
    return <span className="text-slate-500 font-mono text-xs">N/A</span>;
  };

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between border-b border-border pb-5">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono uppercase tracking-wider text-slate-400">
            <span>Research Verification</span>
            <span>•</span>
            <span className="text-primary font-semibold">Phase 8 Continuous Validation</span>
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Continuous Prediction Validation Ledger
          </h1>
          <p className="mt-1 text-xs text-slate-400 max-w-3xl">
            Paper-only, prospective forecast tracking system. Evaluates deterministic ECHO forecasts idempotently
            after outcome windows finalize. Zero lookahead leakage, SHA-256 audited inputs, and Wilson score 95% confidence intervals.
          </p>
        </div>

        {/* Action Controls */}
        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center space-x-2 rounded-lg bg-primary px-4 py-2 text-xs font-medium text-white shadow transition-all hover:bg-primary-hover focus:outline-none"
          >
            <PlusCircle className="h-4 w-4" />
            <span>Record Prospective Forecast</span>
          </button>

          <button
            onClick={handleRunEvaluator}
            disabled={isEvaluating}
            className="inline-flex items-center space-x-2 rounded-lg border border-border bg-surface-elevated px-4 py-2 text-xs font-medium text-slate-200 transition-all hover:bg-surface hover:text-white disabled:opacity-50"
          >
            <Play className={`h-3.5 w-3.5 ${isEvaluating ? "animate-spin text-primary" : "text-emerald-400"}`} />
            <span>{isEvaluating ? "Evaluating Ledger..." : "Run Outcome Evaluator"}</span>
          </button>
        </div>
      </div>

      {/* Evaluator Run Feedback Banner */}
      {evalResult && (
        <div className="flex items-center justify-between rounded-lg border border-emerald-500/30 bg-emerald-950/20 p-4 text-xs text-emerald-300">
          <div className="flex items-center space-x-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
            <span>
              <strong>Evaluator Run Complete:</strong> Processed {evalResult.total_evaluated_in_run} pending records.{" "}
              {evalResult.newly_evaluated_count} newly evaluated, {evalResult.newly_expired_count} expired after timeout,{" "}
              {evalResult.still_pending_count} still waiting for finalized candle data.
            </span>
          </div>
          <button onClick={() => setEvalResult(null)} className="text-emerald-400 hover:text-white">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {evalError && (
        <div className="flex items-center justify-between rounded-lg border border-rose-500/30 bg-rose-950/20 p-4 text-xs text-rose-300">
          <div className="flex items-center space-x-2">
            <AlertTriangle className="h-4 w-4 text-rose-400" />
            <span>{evalError}</span>
          </div>
          <button onClick={() => setEvalError(null)} className="text-rose-400 hover:text-white">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Key Validation Metrics Banner */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {/* Metric 1: Directional Accuracy */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow">
          <div className="flex items-center justify-between text-xs font-mono text-slate-400">
            <span>DIRECTIONAL ACCURACY</span>
            <BarChart2 className="h-4 w-4 text-primary" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">
            {metrics?.directional_accuracy !== null && metrics?.directional_accuracy !== undefined
              ? `${(metrics.directional_accuracy * 100).toFixed(1)}%`
              : "—"}
          </div>
          <div className="mt-1 flex items-center justify-between text-[11px] font-mono text-slate-400">
            <span>
              95% CI:{" "}
              {metrics?.wilson_ci_lower !== null && metrics?.wilson_ci_upper !== null && metrics?.wilson_ci_lower !== undefined && metrics?.wilson_ci_upper !== undefined
                ? `[${(metrics.wilson_ci_lower * 100).toFixed(1)}%, ${(metrics.wilson_ci_upper * 100).toFixed(1)}%]`
                : "—"}
            </span>
          </div>
        </div>

        {/* Metric 2: Sample Size & Pilot Flag */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow">
          <div className="flex items-center justify-between text-xs font-mono text-slate-400">
            <span>EVALUATED SAMPLE (N)</span>
            <Layers className="h-4 w-4 text-teal" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">
            {metrics?.evaluated_count ?? 0}{" "}
            <span className="text-xs font-normal text-slate-500">/ {metrics?.total_predictions ?? 0} total</span>
          </div>
          <div className="mt-1">
            {metrics?.sample_size_flag?.includes("PILOT") || (metrics?.evaluated_count ?? 0) < 30 ? (
              <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/30">
                PILOT (N &lt; 30)
              </span>
            ) : (
              <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                CONFIRMED (N ≥ 30)
              </span>
            )}
          </div>
        </div>

        {/* Metric 3: Return Forecast Errors */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow">
          <div className="flex items-center justify-between text-xs font-mono text-slate-400">
            <span>MAE / RMSE</span>
            <Activity className="h-4 w-4 text-primary" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">
            {metrics?.mean_absolute_error !== null && metrics?.mean_absolute_error !== undefined
              ? `${(metrics.mean_absolute_error * 100).toFixed(2)}%`
              : "—"}
          </div>
          <div className="mt-1 text-[11px] font-mono text-slate-400">
            RMSE:{" "}
            {metrics?.root_mean_squared_error !== null && metrics?.root_mean_squared_error !== undefined
              ? `${(metrics.root_mean_squared_error * 100).toFixed(2)}%`
              : "—"}
          </div>
        </div>

        {/* Metric 4: Empirical Baselines */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow">
          <div className="flex items-center justify-between text-xs font-mono text-slate-400">
            <span>BENCHMARK BASELINES</span>
            <Percent className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-sm font-semibold text-white">
            Random Walk: <span className="font-mono text-slate-300">50.0%</span>
          </div>
          <div className="mt-1 text-[11px] font-mono text-slate-400">
            Majority ({metrics?.majority_class_name || "N/A"}):{" "}
            <span className="text-slate-300">
              {metrics?.majority_class_baseline_accuracy !== null && metrics?.majority_class_baseline_accuracy !== undefined
                ? `${(metrics.majority_class_baseline_accuracy * 100).toFixed(1)}%`
                : "—"}
            </span>
          </div>
        </div>

        {/* Metric 5: Evaluator Pipeline Health */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow">
          <div className="flex items-center justify-between text-xs font-mono text-slate-400">
            <span>EVALUATOR BACKLOG</span>
            <ShieldCheck className="h-4 w-4 text-teal" />
          </div>
          <div className="mt-2 text-sm font-semibold text-white flex items-center space-x-2">
            <span className="h-2 w-2 rounded-full bg-emerald-400"></span>
            <span>{health?.service_status || "IDLE"}</span>
          </div>
          <div className="mt-1 text-[11px] font-mono text-slate-400">
            Ready: <span className="text-teal font-bold">{health?.ready_for_evaluation ?? 0}</span> | Overdue:{" "}
            <span className={health?.overdue_unfinalized ? "text-amber-400 font-bold" : "text-slate-400"}>
              {health?.overdue_unfinalized ?? 0}
            </span>
          </div>
        </div>
      </div>

      {/* Institutional Prediction Metrics Taxonomy & Governance Banner */}
      <div className="rounded-lg border border-border bg-[#070b14] p-4 text-xs font-mono space-y-3">
        <div className="flex items-center space-x-2 text-primary font-bold tracking-wider text-[11px] uppercase">
          <Info className="w-4 h-4 text-primary" />
          <span>ECHO Quantitative Metrics Taxonomy (Strict Boundary Definitions)</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3 text-[11px] leading-relaxed">
          <div className="rounded border border-border bg-surface p-2.5">
            <span className="text-primary font-bold block mb-1">1. MODEL PROBABILITY</span>
            <span className="text-slate-400">Continuous internal probability score $P \in [0, 1]$. Represents mathematical likelihood of directional advance, distinct from empirical profit.</span>
          </div>
          <div className="rounded border border-border bg-surface p-2.5">
            <span className="text-amber-400 font-bold block mb-1">2. MODEL CONFIDENCE</span>
            <span className="text-slate-400">Evidence provenance and source reliability index $C \in [0, 1]$. Never presented as prediction accuracy or profit guarantee.</span>
          </div>
          <div className="rounded border border-border bg-surface p-2.5">
            <span className="text-emerald-400 font-bold block mb-1">3. HISTORICAL ACCURACY</span>
            <span className="text-slate-400">Out-of-sample directional hit rate realized strictly upon finalized candle evaluations. Zero lookahead leakage.</span>
          </div>
          <div className="rounded border border-border bg-surface p-2.5">
            <span className="text-teal font-bold block mb-1">4. STATISTICAL SIGNIFICANCE</span>
            <span className="text-slate-400">Wilson score 95% confidence intervals derived from evaluated sample size $N$. $N &lt; 30$ flagged as PILOT.</span>
          </div>
          <div className="rounded border border-border bg-surface p-2.5">
            <span className="text-purple-400 font-bold block mb-1">5. EXPECTED RETURN</span>
            <span className="text-slate-400">Expected return distribution derived from empirically matched historical analogues over the active horizon.</span>
          </div>
        </div>
      </div>

      {/* Score Bucket Calibration & Engine Version Breakdowns */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Score Bucket Accuracy Table */}
        <div className="rounded-xl border border-border bg-surface p-5 shadow">
          <div className="flex items-center justify-between border-b border-border pb-3">
            <h2 className="text-sm font-semibold text-white flex items-center space-x-2">
              <BarChart2 className="w-4 h-4 text-primary" />
              <span>Score Bucket Calibration Breakdown</span>
            </h2>
            <span className="text-[11px] font-mono text-slate-400">Directional Accuracy by Score Tier</span>
          </div>

          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-surface-elevated text-slate-400 font-mono text-[11px]">
                <tr>
                  <th className="px-3 py-2">Score Bucket</th>
                  <th className="px-3 py-2 text-right">Count (N)</th>
                  <th className="px-3 py-2 text-right">Evaluated</th>
                  <th className="px-3 py-2 text-right">Dir. Accuracy</th>
                  <th className="px-3 py-2 text-right">95% CI</th>
                  <th className="px-3 py-2 text-right">MAE</th>
                  <th className="px-3 py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border text-slate-300 font-mono">
                {metrics?.score_bucket_breakdown?.map((b) => (
                  <tr key={b.bucket_range} className="hover:bg-surface-elevated/40">
                    <td className="px-3 py-2.5 font-semibold text-white">{b.bucket_range}</td>
                    <td className="px-3 py-2.5 text-right">{b.total_predictions}</td>
                    <td className="px-3 py-2.5 text-right">{b.evaluated_count}</td>
                    <td className="px-3 py-2.5 text-right font-semibold text-primary">
                      {b.directional_accuracy !== null && b.directional_accuracy !== undefined
                        ? `${(b.directional_accuracy * 100).toFixed(1)}%`
                        : "—"}
                    </td>
                    <td className="px-3 py-2.5 text-right text-[11px] text-slate-400">
                      {b.wilson_ci_lower !== null && b.wilson_ci_upper !== null && b.wilson_ci_lower !== undefined && b.wilson_ci_upper !== undefined
                        ? `[${(b.wilson_ci_lower * 100).toFixed(0)}%, ${(b.wilson_ci_upper * 100).toFixed(0)}%]`
                        : "—"}
                    </td>
                    <td className="px-3 py-2.5 text-right text-slate-400">
                      {b.mean_absolute_error !== null && b.mean_absolute_error !== undefined
                        ? `${(b.mean_absolute_error * 100).toFixed(2)}%`
                        : "—"}
                    </td>
                    <td className="px-3 py-2.5 text-[10px]">
                      {b.status_label.includes("PILOT") ? (
                        <span className="text-amber-400 bg-amber-500/10 px-1 py-0.5 rounded">PILOT</span>
                      ) : (
                        <span className="text-emerald-400 bg-emerald-500/10 px-1 py-0.5 rounded">ADEQUATE</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Engine Version Comparison Table */}
        <div className="rounded-xl border border-border bg-surface p-5 shadow">
          <div className="flex items-center justify-between border-b border-border pb-3">
            <h2 className="text-sm font-semibold text-white flex items-center space-x-2">
              <Layers className="w-4 h-4 text-teal" />
              <span>Engine Version Benchmark Comparison</span>
            </h2>
            <span className="text-[11px] font-mono text-slate-400">Empirical Performance by Version</span>
          </div>

          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-surface-elevated text-slate-400 font-mono text-[11px]">
                <tr>
                  <th className="px-3 py-2">Engine Version</th>
                  <th className="px-3 py-2 text-right">Total</th>
                  <th className="px-3 py-2 text-right">Evaluated</th>
                  <th className="px-3 py-2 text-right">Accuracy</th>
                  <th className="px-3 py-2 text-right">95% CI</th>
                  <th className="px-3 py-2 text-right">MAE</th>
                  <th className="px-3 py-2">Flag</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border text-slate-300 font-mono">
                {engineVersions.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-3 py-6 text-center text-slate-500 font-sans">
                      No engine version data recorded yet. Record prospective forecasts to track versions.
                    </td>
                  </tr>
                ) : (
                  engineVersions.map((ev) => (
                    <tr key={ev.engine_version} className="hover:bg-surface-elevated/40">
                      <td className="px-3 py-2.5 font-semibold text-white">{ev.engine_version}</td>
                      <td className="px-3 py-2.5 text-right">{ev.total_predictions}</td>
                      <td className="px-3 py-2.5 text-right">{ev.evaluated_count}</td>
                      <td className="px-3 py-2.5 text-right font-semibold text-emerald-400">
                        {ev.directional_accuracy !== null && ev.directional_accuracy !== undefined
                          ? `${(ev.directional_accuracy * 100).toFixed(1)}%`
                          : "—"}
                      </td>
                      <td className="px-3 py-2.5 text-right text-[11px] text-slate-400">
                        {ev.wilson_ci_lower !== null && ev.wilson_ci_upper !== null && ev.wilson_ci_lower !== undefined && ev.wilson_ci_upper !== undefined
                          ? `[${(ev.wilson_ci_lower * 100).toFixed(0)}%, ${(ev.wilson_ci_upper * 100).toFixed(0)}%]`
                          : "—"}
                      </td>
                      <td className="px-3 py-2.5 text-right text-slate-400">
                        {ev.mean_absolute_error !== null && ev.mean_absolute_error !== undefined
                          ? `${(ev.mean_absolute_error * 100).toFixed(2)}%`
                          : "—"}
                      </td>
                      <td className="px-3 py-2.5 text-[10px]">
                        {ev.sample_size_flag.includes("PILOT") ? (
                          <span className="text-amber-400 bg-amber-500/10 px-1 py-0.5 rounded">PILOT</span>
                        ) : (
                          <span className="text-emerald-400 bg-emerald-500/10 px-1 py-0.5 rounded">CONFIRMED</span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Predictions Ledger Section */}
      <div className="rounded-xl border border-border bg-surface p-5 shadow">
        {/* Controls Bar */}
        <div className="flex flex-col gap-4 border-b border-border pb-4 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-base font-bold text-white flex items-center space-x-2">
              <Hash className="w-4 h-4 text-primary" />
              <span>Immutable Forecast Ledger</span>
              <span className="text-xs font-normal text-slate-400">({totalCount} records)</span>
            </h2>
            <p className="text-xs text-slate-400">
              Prospective forecasts recorded with cryptographic audit hash. Evaluation fields updated asynchronously upon candle finalization.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* Horizon Filter Tabs */}
            <div className="inline-flex rounded-lg border border-border bg-surface-elevated p-0.5 text-xs font-mono">
              {["ALL", "1d", "1h", "15m"].map((hz) => (
                <button
                  key={hz}
                  onClick={() => {
                    setSelectedHorizon(hz);
                    setPage(1);
                  }}
                  className={`px-3 py-1 rounded-md font-medium transition-colors ${
                    selectedHorizon === hz
                      ? "bg-primary text-white shadow-sm"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  {hz}
                </button>
              ))}
            </div>

            {/* Status Filter */}
            <select
              value={selectedStatus}
              onChange={(e) => {
                setSelectedStatus(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-border bg-surface-elevated px-3 py-1.5 text-xs text-slate-300 focus:outline-none font-mono"
            >
              <option value="ALL">All Statuses</option>
              <option value="PENDING">PENDING</option>
              <option value="EVALUATED">EVALUATED</option>
              <option value="EXPIRED">EXPIRED</option>
              <option value="FAILED">FAILED</option>
            </select>

            {/* Search Input */}
            <div className="relative">
              <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search Symbol..."
                value={searchSymbol}
                onChange={(e) => setSearchSymbol(e.target.value)}
                className="w-36 rounded-lg border border-border bg-surface-elevated pl-8 pr-3 py-1.5 text-xs text-white placeholder-slate-500 focus:outline-none uppercase font-mono"
              />
            </div>

            {/* Refresh Button */}
            <button
              onClick={() => {
                loadPredictions();
                loadMetricsAndHealth();
              }}
              className="p-1.5 text-slate-400 hover:text-white border border-border rounded-lg bg-surface-elevated"
              title="Refresh ledger"
            >
              <RotateCcw className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Ledger Table */}
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-surface-elevated text-slate-400 font-mono text-[11px] uppercase">
              <tr>
                <th className="px-3 py-2.5">Symbol</th>
                <th className="px-3 py-2.5">Horizon</th>
                <th className="px-3 py-2.5">Forecast</th>
                <th className="px-3 py-2.5 text-right">Score</th>
                <th className="px-3 py-2.5 text-right">Ref. Price</th>
                <th className="px-3 py-2.5 text-right">Outcome Price</th>
                <th className="px-3 py-2.5 text-right">Realized Return</th>
                <th className="px-3 py-2.5 text-center">Accuracy</th>
                <th className="px-3 py-2.5">Status</th>
                <th className="px-3 py-2.5">Earliest Eval</th>
                <th className="px-3 py-2.5 text-right">Audit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border text-slate-300">
              {loadingList ? (
                <tr>
                  <td colSpan={11} className="px-3 py-8 text-center text-slate-400 font-sans">
                    <div className="flex items-center justify-center space-x-2">
                      <RotateCcw className="h-4 w-4 animate-spin text-primary" />
                      <span>Loading immutable prediction ledger...</span>
                    </div>
                  </td>
                </tr>
              ) : predictions.length === 0 ? (
                <tr>
                  <td colSpan={11} className="px-3 py-8 text-center text-slate-500 font-sans">
                    No predictions found matching current filters. Click &quot;Record Prospective Forecast&quot; to begin.
                  </td>
                </tr>
              ) : (
                predictions.map((p) => (
                  <tr key={p.id} className="hover:bg-surface-elevated/40 transition-colors">
                    <td className="px-3 py-3">
                      <div className="font-bold text-white flex items-center space-x-1.5 font-mono">
                        <span>{p.symbol}</span>
                        <span className="text-[10px] text-slate-500">{p.exchange_code}</span>
                      </div>
                      <div className="text-[10px] text-slate-500 font-mono mt-0.5">
                        {p.id.slice(0, 8)}...
                      </div>
                    </td>

                    <td className="px-3 py-3 font-mono font-semibold text-slate-300">
                      <span className="bg-surface-elevated px-1.5 py-0.5 rounded border border-border">
                        {p.forecast_horizon}
                      </span>
                    </td>

                    <td className="px-3 py-3">
                      {getDirectionBadge(p.directional_forecast)}
                      {p.forecasted_return !== null && p.forecasted_return !== undefined && (
                        <div className="text-[10px] text-slate-400 font-mono mt-1">
                          Exp: {formatPct(p.forecasted_return)}
                        </div>
                      )}
                    </td>

                    <td className="px-3 py-3 text-right font-mono">
                      {p.composite_score !== null && p.composite_score !== undefined ? (
                        <div>
                          <span className="font-semibold text-slate-200">{p.composite_score.toFixed(1)}</span>
                          <span className="text-[10px] text-slate-500">/100</span>
                        </div>
                      ) : (
                        <span className="text-slate-500">—</span>
                      )}
                    </td>

                    <td className="px-3 py-3 text-right font-mono text-slate-300">
                      ₹{formatPrice(p.reference_price)}
                    </td>

                    <td className="px-3 py-3 text-right font-mono text-slate-300">
                      {p.outcome_price !== null && p.outcome_price !== undefined ? (
                        `₹${formatPrice(p.outcome_price)}`
                      ) : (
                        <span className="text-slate-500">—</span>
                      )}
                    </td>

                    <td className="px-3 py-3 text-right font-mono">
                      {p.realized_return !== null && p.realized_return !== undefined ? (
                        <span
                          className={`font-semibold ${
                            p.realized_return > 0
                              ? "text-emerald-400"
                              : p.realized_return < 0
                              ? "text-rose-400"
                              : "text-slate-400"
                          }`}
                        >
                          {formatPct(p.realized_return)}
                        </span>
                      ) : (
                        <span className="text-slate-500">—</span>
                      )}
                    </td>

                    <td className="px-3 py-3 text-center">
                      {getAccuracyIndicator(p)}
                    </td>

                    <td className="px-3 py-3">
                      {getStatusBadge(p.status)}
                    </td>

                    <td className="px-3 py-3 text-[11px] font-mono text-slate-400">
                      <div>{new Date(p.earliest_evaluation_time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</div>
                      <div className="text-[10px] text-slate-500">{new Date(p.earliest_evaluation_time).toLocaleDateString([], { month: "short", day: "numeric" })}</div>
                    </td>

                    <td className="px-3 py-3 text-right">
                      <button
                        onClick={() => handleOpenAudit(p)}
                        className="inline-flex items-center space-x-1 text-xs text-primary hover:text-primary-hover font-medium"
                      >
                        <FileText className="w-3.5 h-3.5" />
                        <span>Audit</span>
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar */}
        <div className="mt-4 flex items-center justify-between border-t border-border pt-4 text-xs text-slate-400">
          <div>
            Showing {predictions.length} of {totalCount} records
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={() => setPage((prev) => Math.max(1, prev - 1))}
              disabled={page <= 1}
              className="rounded border border-border px-3 py-1 font-mono disabled:opacity-40 hover:bg-surface-elevated"
            >
              Previous
            </button>
            <span className="font-mono text-white">Page {page}</span>
            <button
              onClick={() => setPage((prev) => prev + 1)}
              disabled={page * pageSize >= totalCount}
              className="rounded border border-border px-3 py-1 font-mono disabled:opacity-40 hover:bg-surface-elevated"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* Audit Detail Modal / Drawer */}
      {selectedAuditRecord && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="relative max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-xl border border-border bg-surface p-6 shadow-2xl">
            {/* Modal Header */}
            <div className="flex items-start justify-between border-b border-border pb-4">
              <div>
                <div className="flex items-center space-x-2 text-xs font-mono text-slate-400 uppercase">
                  <span>Audit Trail</span>
                  <span>•</span>
                  <span>{selectedAuditRecord.exchange_code}</span>
                  <span>•</span>
                  <span className="text-primary font-semibold">{selectedAuditRecord.forecast_horizon} Horizon</span>
                </div>
                <h3 className="mt-1 text-xl font-bold text-white flex items-center space-x-2">
                  <span>{selectedAuditRecord.symbol} Prediction Audit</span>
                  {getStatusBadge(selectedAuditRecord.status)}
                </h3>
                <div className="mt-1 text-xs font-mono text-slate-500">
                  ID: {selectedAuditRecord.id}
                </div>
              </div>
              <button
                onClick={() => setSelectedAuditRecord(null)}
                className="text-slate-400 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Audit Body */}
            <div className="mt-5 space-y-5 text-xs text-slate-300">
              {/* Provenance and Temporal Integrity */}
              <div className="rounded-lg border border-border bg-surface-elevated p-4 space-y-2">
                <div className="font-semibold text-white uppercase text-[11px] font-mono flex items-center space-x-1.5">
                  <Hash className="w-3.5 h-3.5 text-primary" />
                  <span>Input Cryptographic Integrity</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-slate-400 font-mono text-[11px]">
                  <div>
                    <span className="text-slate-500">SHA-256 Input Data Hash:</span>
                    <div className="text-slate-200 truncate" title={selectedAuditRecord.input_data_hash}>
                      {selectedAuditRecord.input_data_hash}
                    </div>
                  </div>
                  <div>
                    <span className="text-slate-500">Engine / Rule Version:</span>
                    <div className="text-slate-200">{selectedAuditRecord.engine_version}</div>
                  </div>
                  <div>
                    <span className="text-slate-500">Input Candle Finalized Ts:</span>
                    <div className="text-slate-200">
                      {selectedAuditRecord.input_candle_timestamp
                        ? new Date(selectedAuditRecord.input_candle_timestamp).toISOString()
                        : "N/A"}
                    </div>
                  </div>
                  <div>
                    <span className="text-slate-500">Reference Price:</span>
                    <div className="text-slate-200">₹{formatPrice(selectedAuditRecord.reference_price)}</div>
                  </div>
                </div>
              </div>

              {/* Time Window Timing */}
              <div className="rounded-lg border border-border bg-surface-elevated p-4 space-y-2">
                <div className="font-semibold text-white uppercase text-[11px] font-mono flex items-center space-x-1.5">
                  <Clock className="w-3.5 h-3.5 text-teal" />
                  <span>Window Timing & Evaluation Schedule</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-slate-400 font-mono text-[11px]">
                  <div>
                    <span className="text-slate-500">Forecast Created At:</span>
                    <div className="text-slate-200">{new Date(selectedAuditRecord.created_at).toISOString()}</div>
                    <div className="text-[10px] text-slate-500">{selectedAuditRecord.created_at_market_tz}</div>
                  </div>
                  <div>
                    <span className="text-slate-500">Forecast Window End:</span>
                    <div className="text-slate-200">{new Date(selectedAuditRecord.forecast_window_end).toISOString()}</div>
                  </div>
                  <div>
                    <span className="text-slate-500">Earliest Eval Eligible:</span>
                    <div className="text-teal font-semibold">{new Date(selectedAuditRecord.earliest_evaluation_time).toISOString()}</div>
                  </div>
                </div>
              </div>

              {/* Forecast Rationale & Evidence Snapshot */}
              <div className="space-y-2">
                <div className="font-semibold text-white uppercase text-[11px] font-mono flex items-center space-x-1.5">
                  <FileText className="w-3.5 h-3.5 text-primary" />
                  <span>Forecast Rationale & Multi-Factor Evidence</span>
                </div>
                <div className="rounded-lg border border-border bg-surface-elevated p-3 text-slate-300 leading-relaxed font-sans text-xs">
                  {selectedAuditRecord.rationale || "No qualitative rationale recorded."}
                </div>
                {selectedAuditRecord.evidence_snapshot && (
                  <div className="mt-2">
                    <span className="text-[11px] font-mono text-slate-400">Recorded Evidence Snapshot:</span>
                    <pre className="mt-1 max-h-48 overflow-y-auto rounded-lg border border-border bg-black/50 p-3 font-mono text-[11px] text-slate-300">
                      {JSON.stringify(selectedAuditRecord.evidence_snapshot, null, 2)}
                    </pre>
                  </div>
                )}
              </div>

              {/* Evaluation Outcome (if evaluated) */}
              {selectedAuditRecord.status === "EVALUATED" && (
                <div className="rounded-lg border border-teal/40 bg-teal-950/10 p-4 space-y-2">
                  <div className="font-semibold text-teal uppercase text-[11px] font-mono flex items-center space-x-1.5">
                    <CheckCircle2 className="w-3.5 h-3.5 text-teal" />
                    <span>Realized Evaluation Outcome</span>
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-slate-400 font-mono text-[11px]">
                    <div>
                      <span className="text-slate-500">Evaluated At:</span>
                      <div className="text-slate-200">
                        {selectedAuditRecord.evaluated_at ? new Date(selectedAuditRecord.evaluated_at).toISOString() : "—"}
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-500">Outcome Price:</span>
                      <div className="text-slate-200 font-semibold">₹{formatPrice(selectedAuditRecord.outcome_price)}</div>
                    </div>
                    <div>
                      <span className="text-slate-500">Realized Return:</span>
                      <div className="text-slate-200 font-semibold">{formatPct(selectedAuditRecord.realized_return)}</div>
                    </div>
                    <div>
                      <span className="text-slate-500">Directional Accuracy:</span>
                      <div>{getAccuracyIndicator(selectedAuditRecord)}</div>
                    </div>
                  </div>
                  {selectedAuditRecord.evaluation_reason && (
                    <div className="mt-2 text-[11px] text-slate-400">
                      <span className="text-slate-500 font-mono">Evaluation Note: </span>
                      {selectedAuditRecord.evaluation_reason}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="mt-6 flex justify-end border-t border-border pt-4">
              <button
                onClick={() => setSelectedAuditRecord(null)}
                className="rounded-lg border border-border bg-surface-elevated px-4 py-2 text-xs font-medium text-white hover:bg-surface"
              >
                Close Audit View
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Record Prospective Forecast Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-xl border border-border bg-surface p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-border pb-3">
              <h3 className="text-base font-bold text-white flex items-center space-x-2">
                <PlusCircle className="w-4 h-4 text-primary" />
                <span>Record Prospective Forecast</span>
              </h3>
              <button onClick={() => setShowCreateModal(false)} className="text-slate-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreateProspective} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-mono uppercase text-slate-400">Symbol</label>
                <input
                  type="text"
                  required
                  value={newSymbol}
                  onChange={(e) => setNewSymbol(e.target.value)}
                  placeholder="e.g. RELIANCE, TCS, INFY"
                  className="mt-1 w-full rounded-lg border border-border bg-surface-elevated px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none uppercase font-mono"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-mono uppercase text-slate-400">Exchange</label>
                  <select
                    value={newExchange}
                    onChange={(e) => setNewExchange(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-border bg-surface-elevated px-3 py-2 text-xs text-white focus:outline-none font-mono"
                  >
                    <option value="NSE">NSE</option>
                    <option value="BSE">BSE</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-mono uppercase text-slate-400">Horizon</label>
                  <select
                    value={newHorizon}
                    onChange={(e) => setNewHorizon(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-border bg-surface-elevated px-3 py-2 text-xs text-white focus:outline-none font-mono"
                  >
                    <option value="1d">1d (Daily Close)</option>
                    <option value="1h">1h (60-min window)</option>
                    <option value="15m">15m (15-min window)</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-mono uppercase text-slate-400">Engine Version</label>
                <input
                  type="text"
                  required
                  value={newEngineVersion}
                  onChange={(e) => setNewEngineVersion(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-border bg-surface-elevated px-3 py-2 text-xs text-white focus:outline-none font-mono"
                />
              </div>

              <div className="rounded-lg border border-border bg-surface-elevated/60 p-3 text-[11px] text-slate-400">
                <span className="font-semibold text-slate-300">Temporal Guardrail:</span> A SHA-256 hash of the latest finalized candle series will be computed immediately. The forecast will remain immutable and will only evaluate after the window elapses and finalized outcome data is available.
              </div>

              {createError && (
                <div className="rounded border border-rose-500/30 bg-rose-950/20 p-2 text-xs text-rose-300">
                  {createError}
                </div>
              )}

              <div className="flex justify-end space-x-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="rounded-lg border border-border px-4 py-2 text-xs font-medium text-slate-400 hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isCreating}
                  className="inline-flex items-center space-x-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-primary-hover disabled:opacity-50"
                >
                  {isCreating ? (
                    <>
                      <RotateCcw className="h-3.5 w-3.5 animate-spin" />
                      <span>Recording...</span>
                    </>
                  ) : (
                    <span>Record Prospective Forecast</span>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
