"use client";

import React, { useEffect, useState, useCallback } from "react";
import {
  Database,
  Layers,
  RefreshCw,
  Play,
  Download,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Server,
  Loader2,
  ShieldCheck,
  ShieldAlert,
  ArrowRight,
  Filter,
} from "lucide-react";
import {
  fetchUniverseStatus,
  fetchUniverseJobs,
  importUniverseMaster,
  queueUniverseBackfill,
  UniverseStatusResponse,
  UniverseJobRead,
} from "@/lib/api";

export default function UniversePage() {
  const [statusData, setStatusData] = useState<UniverseStatusResponse | null>(null);
  const [jobs, setJobs] = useState<UniverseJobRead[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  // Import Modal State
  const [importModalOpen, setImportModalOpen] = useState<boolean>(false);
  const [importExchange, setImportExchange] = useState<string>("ALL");
  const [importSubmitting, setImportSubmitting] = useState<boolean>(false);

  // Backfill Modal State
  const [backfillModalOpen, setBackfillModalOpen] = useState<boolean>(false);
  const [backfillExchange, setBackfillExchange] = useState<string>("NSE");
  const [backfillProvider, setBackfillProvider] = useState<string>("samco");
  const [backfillBatchSize, setBackfillBatchSize] = useState<number>(50);
  const [backfillSubmitting, setBackfillSubmitting] = useState<boolean>(false);

  const loadData = useCallback(async () => {
    setRefreshing(true);
    setError(null);
    try {
      const [statusRes, jobsRes] = await Promise.all([
        fetchUniverseStatus(),
        fetchUniverseJobs(20),
      ]);
      setStatusData(statusRes);
      setJobs(jobsRes.items);
    } catch (err: any) {
      console.error("Failed to load universe data:", err);
      setError(err.message || "Failed to load universe data.");
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 10000); // Poll every 10s for active job progress
    return () => clearInterval(interval);
  }, [loadData]);

  const handleImportSubmit = async () => {
    setImportSubmitting(true);
    setError(null);
    setActionSuccess(null);
    try {
      const res = await importUniverseMaster({ exchange: importExchange });
      setActionSuccess(`Master import initiated: ${res.accepted_rows} accepted, ${res.skipped_rows} filtered.`);
      setImportModalOpen(false);
      loadData();
    } catch (err: any) {
      setError(err.message || "Failed to import instrument master.");
    } finally {
      setImportSubmitting(false);
    }
  };

  const handleBackfillSubmit = async () => {
    setBackfillSubmitting(true);
    setError(null);
    setActionSuccess(null);
    try {
      const res = await queueUniverseBackfill({
        exchange: backfillExchange,
        timeframe: "1d",
        provider: backfillProvider,
        batch_size: backfillBatchSize,
      });
      setActionSuccess(`Backfill job queued [${res.id}]: targeting ${res.total_instruments} ${res.exchange} instruments.`);
      setBackfillModalOpen(false);
      loadData();
    } catch (err: any) {
      setError(err.message || "Failed to queue backfill job.");
    } finally {
      setBackfillSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-96 flex-col items-center justify-center space-y-3 font-mono text-xs text-slate-400">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
        <span>Loading universe status and background jobs...</span>
      </div>
    );
  }

  const syncRate = statusData && statusData.total_instruments > 0
    ? Math.round((statusData.indexed_count / statusData.total_instruments) * 100)
    : 0;

  return (
    <div className="space-y-8 max-w-6xl">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-border pb-6">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-primary font-bold">
            <Database className="h-4 w-4" />
            <span>UNIVERSE INDEXING & HISTORICAL BACKFILL</span>
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-white sm:text-3xl">
            NSE & BSE Equity Ingestion Pipeline
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Resumable instrument-universe synchronization from official ScripMaster and bounded historical backfills.
          </p>
        </div>

        <div className="flex items-center space-x-3">
          <button
            onClick={() => setImportModalOpen(true)}
            className="flex items-center space-x-2 rounded-lg border border-border bg-surface-elevated px-3 py-2 text-xs font-mono text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
          >
            <Download className="h-3.5 w-3.5 text-primary" />
            <span>Import ScripMaster</span>
          </button>

          <button
            onClick={() => setBackfillModalOpen(true)}
            className="flex items-center space-x-2 rounded-lg bg-primary px-3.5 py-2 text-xs font-mono font-bold text-slate-950 hover:bg-primary-hover transition-colors shadow-lg shadow-primary/20"
          >
            <Play className="h-3.5 w-3.5 fill-current" />
            <span>Queue Backfill</span>
          </button>

          <button
            onClick={loadData}
            disabled={refreshing}
            className="rounded-lg border border-border bg-surface p-2 text-slate-400 hover:text-white hover:bg-surface-elevated transition-colors"
            title="Refresh Status"
          >
            <RefreshCw className={`h-4 w-4 ${refreshing ? "animate-spin text-primary" : ""}`} />
          </button>
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="rounded-lg border border-red-900/50 bg-red-950/30 p-4 text-xs font-mono text-red-300 flex items-center space-x-2">
          <ShieldAlert className="h-4 w-4 text-red-400 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {actionSuccess && (
        <div className="rounded-lg border border-emerald-900/50 bg-emerald-950/30 p-4 text-xs font-mono text-emerald-300 flex items-center space-x-2">
          <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
          <span>{actionSuccess}</span>
        </div>
      )}

      {/* Metrics Row */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4 font-mono text-xs">
        <div className="rounded-lg border border-border bg-surface p-4 space-y-1">
          <span className="text-slate-500">TOTAL UNIVERSE</span>
          <div className="text-xl font-bold text-white">{statusData?.total_instruments || 0}</div>
          <span className="text-[10px] text-slate-400">Indexed & Seed</span>
        </div>

        <div className="rounded-lg border border-border bg-surface p-4 space-y-1">
          <span className="text-slate-500">NSE EQUITIES</span>
          <div className="text-xl font-bold text-primary">{statusData?.nse_instruments || 0}</div>
          <span className="text-[10px] text-slate-400">Cash Equities (EQ)</span>
        </div>

        <div className="rounded-lg border border-border bg-surface p-4 space-y-1">
          <span className="text-slate-500">BSE EQUITIES</span>
          <div className="text-xl font-bold text-sky-400">{statusData?.bse_instruments || 0}</div>
          <span className="text-[10px] text-slate-400">Cash Equities (EQ)</span>
        </div>

        <div className="rounded-lg border border-border bg-surface p-4 space-y-1">
          <span className="text-slate-500">SYNCED CANDLES</span>
          <div className="text-xl font-bold text-emerald-400">{statusData?.indexed_count || 0}</div>
          <span className="text-[10px] text-emerald-500/80">{syncRate}% Coverage</span>
        </div>

        <div className="rounded-lg border border-border bg-surface p-4 space-y-1">
          <span className="text-slate-500">PENDING SYNC</span>
          <div className="text-xl font-bold text-amber-300">{statusData?.pending_count || 0}</div>
          <span className="text-[10px] text-slate-400">Awaiting Backfill</span>
        </div>

        <div className="rounded-lg border border-border bg-surface p-4 space-y-1">
          <span className="text-slate-500">FAILED / EMPTY</span>
          <div className="text-xl font-bold text-red-400">
            {(statusData?.failed_count || 0) + (statusData?.empty_count || 0)}
          </div>
          <span className="text-[10px] text-slate-400">
            {statusData?.failed_count || 0} Fail • {statusData?.empty_count || 0} Empty
          </span>
        </div>
      </div>

      {/* Progress & Provider Gate Card */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Coverage Progress */}
        <div className="md:col-span-2 rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
          <div className="flex items-center justify-between border-b border-border pb-3">
            <h2 className="text-sm font-bold text-white uppercase tracking-wider font-mono flex items-center space-x-2">
              <Layers className="h-4 w-4 text-primary" />
              <span>Historical Candle Coverage (Daily OHLCV)</span>
            </h2>
            <span className="text-xs font-mono text-emerald-400 font-bold">{syncRate}% Indexed</span>
          </div>

          <div className="space-y-2">
            <div className="h-3 w-full bg-surface-elevated rounded-full overflow-hidden border border-border">
              <div
                className="h-full bg-gradient-to-r from-primary to-emerald-400 transition-all duration-500 rounded-full"
                style={{ width: `${Math.max(syncRate, 2)}%` }}
              ></div>
            </div>
            <div className="flex items-center justify-between text-[11px] font-mono text-slate-400">
              <span>0 Instruments</span>
              <span>{statusData?.indexed_count} of {statusData?.total_instruments} instruments with verified EOD candles</span>
              <span>{statusData?.total_instruments} Max</span>
            </div>
          </div>

          {/* Last Run Info */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 text-xs font-mono">
            <div className="rounded border border-border bg-surface-elevated/40 p-3 space-y-1">
              <span className="text-slate-500">LAST SCRIPMASTER IMPORT</span>
              <div className="text-slate-200 font-bold truncate">
                {statusData?.latest_import_run
                  ? `${statusData.latest_import_run.accepted_rows} scrips (${statusData.latest_import_run.status})`
                  : "No imports executed yet"}
              </div>
              <div className="text-[10px] text-slate-500">
                {statusData?.latest_import_run?.started_at ? new Date(statusData.latest_import_run.started_at).toLocaleString() : "—"}
              </div>
            </div>

            <div className="rounded border border-border bg-surface-elevated/40 p-3 space-y-1">
              <span className="text-slate-500">LAST BACKFILL RUN</span>
              <div className="text-slate-200 font-bold truncate">
                {statusData?.latest_backfill_job
                  ? `${statusData.latest_backfill_job.exchange} • ${statusData.latest_backfill_job.processed_instruments}/${statusData.latest_backfill_job.total_instruments} (${statusData.latest_backfill_job.status})`
                  : "No backfills executed yet"}
              </div>
              <div className="text-[10px] text-slate-500">
                {statusData?.latest_backfill_job?.created_at ? new Date(statusData.latest_backfill_job.created_at).toLocaleString() : "—"}
              </div>
            </div>
          </div>
        </div>

        {/* Provider Readiness Gate */}
        <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
          <div className="border-b border-border pb-3">
            <h2 className="text-sm font-bold text-white uppercase tracking-wider font-mono flex items-center space-x-2">
              <Server className="h-4 w-4 text-primary" />
              <span>Provider Readiness Gate</span>
            </h2>
          </div>

          <div className="space-y-3 text-xs font-mono">
            <div>
              <span className="text-slate-500">ACTIVE PROVIDER:</span>
              <div className="text-sm font-bold text-white mt-0.5">
                {statusData?.active_provider.toUpperCase()}
              </div>
            </div>

            <div className="rounded border border-border bg-surface-elevated/40 p-3 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-slate-400">CREDENTIALS:</span>
                <span className={statusData?.provider_readiness.credentials_present ? "text-emerald-400 font-bold" : "text-amber-400 font-bold"}>
                  {statusData?.provider_readiness.credentials_present ? "CONFIGURED" : "ABSENT (LOCAL SAFE)"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-400">AUTH HANDSHAKE:</span>
                <span className={statusData?.provider_readiness.authenticated ? "text-emerald-400 font-bold" : "text-slate-500 font-bold"}>
                  {statusData?.provider_readiness.authenticated ? "VERIFIED" : "UNAUTHENTICATED"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-400">FEED MODE:</span>
                <span className="rounded bg-surface px-1.5 py-0.5 text-[10px] font-bold text-primary border border-border">
                  {statusData?.provider_readiness.feed_status}
                </span>
              </div>
            </div>

            <div className="text-[11px] text-slate-500 leading-relaxed font-sans">
              {statusData?.provider_readiness.rate_limits}
            </div>
          </div>
        </div>
      </div>

      {/* Background Jobs Table */}
      <div className="rounded-xl border border-border bg-surface p-6 shadow-xl space-y-4">
        <div className="flex items-center justify-between border-b border-border pb-4">
          <div>
            <h2 className="text-base font-bold text-white">Resumable Universe & Backfill Jobs</h2>
            <p className="text-xs text-slate-400">Checkpoint tracking, processed counters, and recoverable failures</p>
          </div>
        </div>

        <div className="overflow-x-auto rounded border border-border bg-surface-elevated/20">
          {jobs.length === 0 ? (
            <div className="flex h-36 items-center justify-center font-mono text-xs text-slate-500">
              No backfill or import jobs have been queued yet.
            </div>
          ) : (
            <table className="w-full text-left text-xs font-mono">
              <thead className="border-b border-border bg-surface-elevated/60 text-slate-400 uppercase">
                <tr>
                  <th className="px-4 py-2.5">Job ID</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Target</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Progress</th>
                  <th className="px-4 py-2.5">Checkpoint</th>
                  <th className="px-4 py-2.5">Created At</th>
                  <th className="px-4 py-2.5">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border text-slate-300">
                {jobs.map((j) => {
                  let statusBadge = "bg-slate-800 text-slate-400 border-slate-700";
                  if (j.status === "COMPLETED") statusBadge = "bg-emerald-950 text-emerald-400 border-emerald-800";
                  else if (j.status === "IN_PROGRESS") statusBadge = "bg-primary/20 text-primary border-primary/50 animate-pulse";
                  else if (j.status === "QUEUED") statusBadge = "bg-amber-950 text-amber-300 border-amber-800";
                  else if (j.status === "FAILED") statusBadge = "bg-red-950 text-red-400 border-red-800";

                  return (
                    <tr key={j.id} className="hover:bg-surface-elevated/40 transition-colors">
                      <td className="px-4 py-3 font-bold text-white">{j.id}</td>
                      <td className="px-4 py-3 uppercase text-slate-400">{j.job_type}</td>
                      <td className="px-4 py-3">
                        <span className="font-bold text-primary">{j.exchange}</span> • {j.timeframe} ({j.provider})
                      </td>
                      <td className="px-4 py-3">
                        <span className={`inline-block rounded px-2 py-0.5 text-[10px] font-bold border ${statusBadge}`}>
                          {j.status}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        {j.processed_instruments} / {j.total_instruments}
                        {j.failed_instruments > 0 && (
                          <span className="text-red-400 ml-1">({j.failed_instruments} fail)</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-slate-400">
                        {j.checkpoint_instrument_id ? `ID #${j.checkpoint_instrument_id}` : "Start"}
                      </td>
                      <td className="px-4 py-3 text-slate-500 text-[11px]">
                        {new Date(j.created_at).toLocaleTimeString()}
                      </td>
                      <td className="px-4 py-3 text-slate-400 text-[11px] max-w-xs truncate" title={j.error_message || ""}>
                        {j.error_message || "Healthy"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Import Modal */}
      {importModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4 font-mono text-xs">
          <div className="w-full max-w-md rounded-xl border border-border bg-surface p-6 shadow-2xl space-y-4">
            <h3 className="text-sm font-bold text-white uppercase flex items-center space-x-2">
              <Download className="h-4 w-4 text-primary" />
              <span>Import Official ScripMaster</span>
            </h3>
            <p className="text-slate-400 text-xs font-sans leading-relaxed">
              Downloads and ingests tradeable equity instruments from official Samco ScripMaster.
              Derivatives and non-equity instruments will be cleanly filtered. Existing instrument IDs are preserved.
            </p>

            <div className="space-y-2">
              <label className="text-slate-300 font-bold">TARGET EXCHANGE FILTER:</label>
              <select
                value={importExchange}
                onChange={(e) => setImportExchange(e.target.value)}
                className="w-full rounded border border-border bg-surface-elevated p-2 text-white font-mono focus:border-primary focus:outline-none"
              >
                <option value="ALL">ALL EXCHANGES (NSE & BSE)</option>
                <option value="NSE">NSE CASH EQUITIES ONLY</option>
                <option value="BSE">BSE CASH EQUITIES ONLY</option>
              </select>
            </div>

            <div className="flex justify-end space-x-2 pt-2">
              <button
                onClick={() => setImportModalOpen(false)}
                className="rounded px-4 py-2 border border-border bg-surface-elevated text-slate-300 hover:text-white"
              >
                Cancel
              </button>
              <button
                onClick={handleImportSubmit}
                disabled={importSubmitting}
                className="flex items-center space-x-2 rounded bg-primary px-4 py-2 font-bold text-slate-950 hover:bg-primary-hover"
              >
                {importSubmitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                <span>{importSubmitting ? "Importing..." : "Start Import"}</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Backfill Modal */}
      {backfillModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4 font-mono text-xs">
          <div className="w-full max-w-md rounded-xl border border-border bg-surface p-6 shadow-2xl space-y-4">
            <h3 className="text-sm font-bold text-white uppercase flex items-center space-x-2">
              <Play className="h-4 w-4 text-primary" />
              <span>Queue Bounded Historical Backfill</span>
            </h3>
            <p className="text-slate-400 text-xs font-sans leading-relaxed">
              Launches a checkpoint-resumable background worker to fetch and persist historical daily OHLCV candles
              into PostgreSQL with strict rate-limit throttling and OHLCV validation.
            </p>

            <div className="space-y-3">
              <div>
                <label className="text-slate-300 font-bold">TARGET EXCHANGE:</label>
                <select
                  value={backfillExchange}
                  onChange={(e) => setBackfillExchange(e.target.value)}
                  className="w-full rounded border border-border bg-surface-elevated p-2 text-white font-mono focus:border-primary focus:outline-none mt-1"
                >
                  <option value="NSE">NSE (National Stock Exchange of India)</option>
                  <option value="BSE">BSE (Bombay Stock Exchange)</option>
                  <option value="ALL">ALL EXCHANGES</option>
                </select>
              </div>

              <div>
                <label className="text-slate-300 font-bold">PROVIDER ENGINE:</label>
                <select
                  value={backfillProvider}
                  onChange={(e) => setBackfillProvider(e.target.value)}
                  className="w-full rounded border border-border bg-surface-elevated p-2 text-white font-mono focus:border-primary focus:outline-none mt-1"
                >
                  <option value="samco">Samco Trade API (Requires SAMCO_API_KEY)</option>
                  <option value="yfinance">Yahoo Finance (Delayed 15m Fallback)</option>
                </select>
              </div>

              <div>
                <label className="text-slate-300 font-bold">BATCH SIZE PER RUN:</label>
                <input
                  type="number"
                  min="5"
                  max="500"
                  value={backfillBatchSize}
                  onChange={(e) => setBackfillBatchSize(Number(e.target.value))}
                  className="w-full rounded border border-border bg-surface-elevated p-2 text-white font-mono focus:border-primary focus:outline-none mt-1"
                />
                <span className="text-[10px] text-slate-500">Instruments per chunk before checkpoint commit</span>
              </div>
            </div>

            <div className="flex justify-end space-x-2 pt-2">
              <button
                onClick={() => setBackfillModalOpen(false)}
                className="rounded px-4 py-2 border border-border bg-surface-elevated text-slate-300 hover:text-white"
              >
                Cancel
              </button>
              <button
                onClick={handleBackfillSubmit}
                disabled={backfillSubmitting}
                className="flex items-center space-x-2 rounded bg-primary px-4 py-2 font-bold text-slate-950 hover:bg-primary-hover"
              >
                {backfillSubmitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                <span>{backfillSubmitting ? "Queueing..." : "Confirm & Queue"}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
