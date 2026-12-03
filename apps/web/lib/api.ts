/**
 * ECHO Intelligence API Client
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export interface HealthResponse {
  status: string;
  timestamp: string;
  environment: string;
  database_connected: boolean;
  active_provider: string;
  provider_available: boolean;
  version: string;
}

export type FeedStatus = "REAL_TIME" | "DELAYED" | "HISTORICAL" | "STALE" | "UNAVAILABLE";

export interface ProviderDiagnosticReport {
  provider_id: string;
  name: string;
  configured: boolean;
  credentials_present: boolean;
  authenticated: boolean;
  feed_status: FeedStatus;
  nse_coverage: string;
  bse_coverage: string;
  auth_prerequisites: string;
  rate_limits: string;
  details: string;
  sample_quote?: Record<string, any> | null;
  sample_candle?: Record<string, any> | null;
  latency_ms?: number | null;
  error_message?: string | null;
}

export interface ProviderQualificationSummary {
  active_provider: string;
  evaluated_at: string;
  providers: ProviderDiagnosticReport[];
  recommendation: string;
  blockers_for_indexing: string[];
}

export interface MarketSession {
  id: number;
  code: string;
  name: string;
  country: string;
  timezone: string;
  currency: string;
  open_time: string;
  close_time: string;
  is_active: boolean;
}

export interface MarketListResponse {
  total: number;
  items: MarketSession[];
}

export interface Instrument {
  id: number;
  symbol: string;
  exchange_code: string;
  provider_ticker: string;
  name: string;
  asset_type: string;
  currency: string;
  data_source_id: number | null;
  is_active: boolean;
  instrument_token?: string | null;
  trading_symbol?: string | null;
  lot_size?: number | null;
  tick_size?: number | null;
  exchange_segment?: string | null;
  listing_status?: string | null;
  created_at: string;
  updated_at: string;
}

export interface UniverseImportRunRead {
  id: string;
  source: string;
  exchange: string;
  total_rows: number;
  accepted_rows: number;
  skipped_rows: number;
  rejection_summary?: Record<string, number> | null;
  status: string;
  error_message?: string | null;
  started_at: string;
  completed_at?: string | null;
  created_by: string;
}

export interface UniverseJobRead {
  id: string;
  job_type: string;
  provider: string;
  exchange: string;
  timeframe: string;
  start_date?: string | null;
  end_date?: string | null;
  batch_size: number;
  status: string;
  total_instruments: number;
  processed_instruments: number;
  failed_instruments: number;
  checkpoint_instrument_id?: number | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
  created_by: string;
}

export interface UniverseJobListResponse {
  total: number;
  items: UniverseJobRead[];
}

export interface UniverseStatusResponse {
  total_instruments: number;
  nse_instruments: number;
  bse_instruments: number;
  global_instruments: number;
  active_instruments: number;
  indexed_count: number;
  pending_count: number;
  failed_count: number;
  empty_count: number;
  latest_import_run?: UniverseImportRunRead | null;
  latest_backfill_job?: UniverseJobRead | null;
  active_provider: string;
  provider_readiness: Record<string, any>;
}

export interface UniverseImportRequest {
  source?: string;
  exchange?: string;
  max_records?: number;
}

export interface UniverseBackfillRequest {
  exchange?: string;
  timeframe?: string;
  provider?: string;
  start_date?: string;
  end_date?: string;
  batch_size?: number;
}

export interface InstrumentListResponse {
  total: number;
  limit: number;
  offset: number;
  items: Instrument[];
}

export interface CandleData {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  adjusted_close?: number | null;
}

export interface CandleResponseMetadata {
  instrument_id: number;
  symbol: string;
  exchange: string;
  timeframe: string;
  total_candles: number;
  data_freshness: string;
  is_live_feed: boolean;
  freshness_explanation: string;
  provider_source: string;
  start_date?: string | null;
  end_date?: string | null;
}

export interface CandlesResponse {
  metadata: CandleResponseMetadata;
  candles: CandleData[];
}

export interface FeatureAnalysisResponse {
  instrument_id: number;
  symbol: string;
  exchange_code: string;
  timeframe: string;
  query_timestamp: string;
  close_price: number;
  features: Record<string, number | null>;
  feature_methodology: string;
}

export interface AnalogueMatch {
  match_id: string;
  instrument_id: number;
  symbol: string;
  exchange_code: string;
  window_end_timestamp: string;
  similarity_score: number;
  weighted_distance: number;
  is_independent: boolean;
  overlap_cluster_size: number;
  forward_returns: Record<string, number | null>;
  max_favourable_excursion: Record<string, number | null>;
  max_adverse_excursion: Record<string, number | null>;
}

export interface HorizonStatistics {
  horizon_bars: number;
  sample_size: number;
  mean_return?: number | null;
  median_return?: number | null;
  std_return?: number | null;
  iqr_return?: number | null;
  quantiles: Record<string, number | null>;
  positive_outcome_fraction?: number | null;
  positive_outcome_ci_95?: [number, number] | null;
  mean_return_ci_95?: [number, number] | null;
  mean_mfe?: number | null;
  mean_mae?: number | null;
}

export interface AnalogueSearchResponse {
  query_instrument_id: number;
  query_symbol: string;
  query_exchange: string;
  query_timestamp: string;
  timeframe: string;
  total_candidates_evaluated: number;
  raw_matches_count: number;
  independent_matches_count: number;
  deoverlap_window_bars: number;
  similarity_threshold: number;
  cross_instrument: boolean;
  matches: AnalogueMatch[];
  exclusions_summary: Record<string, number>;
}

export interface ForecastResponse {
  query_instrument_id: number;
  query_symbol: string;
  query_exchange: string;
  query_timestamp: string;
  timeframe: string;
  total_analogues_used: number;
  independent_samples: number;
  similarity_threshold: number;
  horizons: Record<string, HorizonStatistics>;
  data_coverage: Record<string, any>;
  regulatory_disclaimer: string;
}

export interface ResearchEnvelopeHorizon {
  horizon_bars: number;
  sample_size: number;
  p10: number | null;
  p50: number | null;
  p90: number | null;
  mean_return: number | null;
  interval_width: number | null;
  implied_price_low: number | null;
  implied_price_p50: number | null;
  implied_price_high: number | null;
  status: "VALID" | "INSUFFICIENT_SAMPLES" | "INSUFFICIENT_HISTORY";
  status_message: string;
  uncertainty_metadata: {
    empirical_holdout_coverage_rate?: number;
    nominal_expected_coverage?: number;
    cluster_robust_95_ci?: [number, number];
    width_efficiency_vs_vol_pct?: number;
    positive_outcome_fraction?: number | null;
    positive_outcome_ci_95?: [number, number] | null;
    mean_return_ci_95?: [number, number] | null;
    hansen_hodrick_overlap_adjusted?: boolean;
    sample_size?: number;
    threshold_required?: number;
    data_coverage_note?: string;
  };
}

export interface MultiHorizonEnvelopesResponse {
  instrument_id: number;
  symbol: string;
  exchange_code: string;
  query_timestamp: string;
  reference_close_price: number;
  timeframe: string;
  source_provenance: string;
  cross_instrument: boolean;
  similarity_threshold: number;
  research_label: string;
  methodology_summary: string;
  disclaimer: string;
  envelopes: Record<string, ResearchEnvelopeHorizon>;
}

export interface EvidenceComponent {
  category: string;
  score: number;
  assessment: string;
  details: Record<string, any>;
}

export interface SignalPayload {
  signal_id: string;
  instrument_id: number;
  symbol: string;
  exchange_code: string;
  timeframe: string;
  generation_timestamp: string;
  direction: "bullish" | "bearish" | "neutral" | "insufficient_evidence";
  rule_version: string;
  data_source: string;
  data_freshness: string;
  rationale: string;
  evidence_components: EvidenceComponent[];
  analogue_summary?: Record<string, any> | null;
  invalidation_conditions: string;
  expiry_bars: number;
  risk_assumptions: Record<string, any>;
}

export interface SignalListResponse {
  total: number;
  items: SignalPayload[];
}

export interface BacktestRequest {
  instrument_id: number;
  timeframe?: string;
  start_date?: string;
  end_date?: string;
  initial_capital?: number;
  fee_bps?: number;
  slippage_bps?: number;
  holding_bars?: number;
  min_similarity?: number;
}

export interface TradeRecord {
  trade_id: number;
  entry_bar_idx: number;
  entry_timestamp: string;
  entry_price: number;
  exit_bar_idx: number;
  exit_timestamp: string;
  exit_price: number;
  direction: string;
  gross_return: number;
  total_fees: number;
  slippage_cost: number;
  net_return: number;
  net_pnl: number;
  exit_reason: string;
}

export interface EquityPoint {
  timestamp: string;
  portfolio_equity: number;
  benchmark_equity: number;
  drawdown_pct: number;
}

export interface PerformanceMetrics {
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number;
  total_return: number;
  cagr: number;
  annualized_volatility: number;
  max_drawdown: number;
  sharpe_ratio: number;
  sortino_ratio: number;
  profit_factor?: number | null;
  expectancy_pct: number;
  benchmark_total_return: number;
  alpha: number;
}

export interface BacktestResponse {
  run_id: string;
  instrument_id: number;
  symbol: string;
  exchange_code: string;
  timeframe: string;
  execution_timestamp: string;
  parameters: Record<string, any>;
  metrics: PerformanceMetrics;
  equity_curve: EquityPoint[];
  trades: TradeRecord[];
  sample_coverage: Record<string, any>;
  strategy_version: string;
}

export interface BacktestSummary {
  id: string;
  instrument_id: number;
  symbol: string;
  timeframe: string;
  created_at: string;
  total_return: number;
  sharpe_ratio: number;
  max_drawdown: number;
  win_rate: number;
  total_trades: number;
}

export interface BacktestListResponse {
  total: number;
  items: BacktestSummary[];
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE_URL}/health`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch health status: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchReady(): Promise<{ status: string; database: string; provider: string }> {
  const res = await fetch(`${API_BASE_URL}/ready`, { cache: "no-store" });
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.status || `Readiness probe failed: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchProviderQualification(): Promise<ProviderQualificationSummary> {
  const res = await fetch(`${API_BASE_URL}/providers/qualification`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch provider qualification: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchMarkets(): Promise<MarketListResponse> {
  const res = await fetch(`${API_BASE_URL}/markets`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch markets: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchInstruments(params?: {
  market?: string;
  query?: string;
  limit?: number;
  offset?: number;
}): Promise<InstrumentListResponse> {
  const searchParams = new URLSearchParams();
  if (params?.market) searchParams.set("market", params.market);
  if (params?.query) searchParams.set("query", params.query);
  if (params?.limit) searchParams.set("limit", params.limit.toString());
  if (params?.offset) searchParams.set("offset", params.offset.toString());

  const url = `${API_BASE_URL}/instruments${searchParams.toString() ? `?${searchParams.toString()}` : ""}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch instruments: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchCandles(
  instrumentId: number,
  timeframe: string = "1d",
  limit: number = 300,
  provider?: string
): Promise<CandlesResponse> {
  let url = `${API_BASE_URL}/instruments/${instrumentId}/candles?timeframe=${timeframe}&limit=${limit}`;
  if (provider) url += `&provider=${encodeURIComponent(provider)}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch candles for instrument ${instrumentId}: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchInstrumentAnalysis(
  instrumentId: number,
  timeframe: string = "1d",
  asOf?: string
): Promise<FeatureAnalysisResponse> {
  let url = `${API_BASE_URL}/instruments/${instrumentId}/analysis?timeframe=${timeframe}`;
  if (asOf) url += `&as_of=${encodeURIComponent(asOf)}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.error?.message || `Failed to fetch analysis: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchInstrumentAnalogues(
  instrumentId: number,
  options?: {
    timeframe?: string;
    asOf?: string;
    crossInstrument?: boolean;
    minSimilarity?: number;
    topK?: number;
    horizons?: string;
    deoverlapWindow?: number;
  }
): Promise<AnalogueSearchResponse> {
  const params = new URLSearchParams();
  if (options?.timeframe) params.set("timeframe", options.timeframe);
  if (options?.asOf) params.set("as_of", options.asOf);
  if (options?.crossInstrument !== undefined) params.set("cross_instrument", options.crossInstrument.toString());
  if (options?.minSimilarity !== undefined) params.set("min_similarity", options.minSimilarity.toString());
  if (options?.topK !== undefined) params.set("top_k", options.topK.toString());
  if (options?.horizons) params.set("horizons", options.horizons);
  if (options?.deoverlapWindow !== undefined) params.set("deoverlap_window", options.deoverlapWindow.toString());

  const url = `${API_BASE_URL}/instruments/${instrumentId}/analogues?${params.toString()}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.error?.message || `Failed to search analogues: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchInstrumentForecast(
  instrumentId: number,
  options?: {
    timeframe?: string;
    asOf?: string;
    crossInstrument?: boolean;
    minSimilarity?: number;
    topK?: number;
    horizons?: string;
    deoverlapWindow?: number;
  }
): Promise<ForecastResponse> {
  const params = new URLSearchParams();
  if (options?.timeframe) params.set("timeframe", options.timeframe);
  if (options?.asOf) params.set("as_of", options.asOf);
  if (options?.crossInstrument !== undefined) params.set("cross_instrument", options.crossInstrument.toString());
  if (options?.minSimilarity !== undefined) params.set("min_similarity", options.minSimilarity.toString());
  if (options?.topK !== undefined) params.set("top_k", options.topK.toString());
  if (options?.horizons) params.set("horizons", options.horizons);
  if (options?.deoverlapWindow !== undefined) params.set("deoverlap_window", options.deoverlapWindow.toString());

  const url = `${API_BASE_URL}/instruments/${instrumentId}/forecast?${params.toString()}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.error?.message || `Failed to fetch forecast: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchInstrumentResearchEnvelopes(
  instrumentId: number,
  options?: {
    timeframe?: string;
    asOf?: string;
    crossInstrument?: boolean;
    minSimilarity?: number;
    topK?: number;
    deoverlapWindow?: number;
    horizons?: string;
  }
): Promise<MultiHorizonEnvelopesResponse> {
  const params = new URLSearchParams();
  if (options?.timeframe) params.set("timeframe", options.timeframe);
  if (options?.asOf) params.set("as_of", options.asOf);
  if (options?.crossInstrument !== undefined) params.set("cross_instrument", options.crossInstrument.toString());
  if (options?.minSimilarity !== undefined) params.set("min_similarity", options.minSimilarity.toString());
  if (options?.topK !== undefined) params.set("top_k", options.topK.toString());
  if (options?.deoverlapWindow !== undefined) params.set("deoverlap_window", options.deoverlapWindow.toString());
  if (options?.horizons) params.set("horizons", options.horizons);

  const url = `${API_BASE_URL}/instruments/${instrumentId}/research-envelopes?${params.toString()}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.error?.message || `Failed to fetch research envelopes: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchSignals(params?: {
  market?: string;
  direction?: string;
  timeframe?: string;
}): Promise<SignalListResponse> {
  const searchParams = new URLSearchParams();
  if (params?.market) searchParams.set("market", params.market);
  if (params?.direction) searchParams.set("direction", params.direction);
  if (params?.timeframe) searchParams.set("timeframe", params.timeframe);

  const url = `${API_BASE_URL}/signals${searchParams.toString() ? `?${searchParams.toString()}` : ""}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch signals: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchInstrumentSignal(
  instrumentId: number,
  timeframe: string = "1d"
): Promise<SignalPayload> {
  const url = `${API_BASE_URL}/instruments/${instrumentId}/signal?timeframe=${timeframe}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch signal: ${res.statusText}`);
  }
  return res.json();
}

export async function executeBacktest(request: BacktestRequest): Promise<BacktestResponse> {
  const url = `${API_BASE_URL}/backtesting/run`;
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.error?.message || errorData?.detail || `Failed to execute backtest: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchBacktestRuns(instrumentId?: number): Promise<BacktestListResponse> {
  const url = `${API_BASE_URL}/backtesting/runs${instrumentId ? `?instrument_id=${instrumentId}` : ""}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch backtest runs: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchBacktestDetails(runId: string): Promise<BacktestResponse> {
  const url = `${API_BASE_URL}/backtesting/runs/${runId}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch backtest details: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchUniverseStatus(): Promise<UniverseStatusResponse> {
  const res = await fetch(`${API_BASE_URL}/universe/status`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch universe status: ${res.statusText}`);
  }
  return res.json();
}

export async function importUniverseMaster(payload: UniverseImportRequest): Promise<UniverseImportRunRead> {
  const res = await fetch(`${API_BASE_URL}/universe/import`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.error?.message || errorData?.detail || `Universe import failed: ${res.statusText}`);
  }
  return res.json();
}

export async function queueUniverseBackfill(payload: UniverseBackfillRequest): Promise<UniverseJobRead> {
  const res = await fetch(`${API_BASE_URL}/universe/backfill`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.error?.message || errorData?.detail || `Queue backfill failed: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchUniverseJobs(limit: number = 20): Promise<UniverseJobListResponse> {
  const res = await fetch(`${API_BASE_URL}/universe/jobs?limit=${limit}`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch universe jobs: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchUniverseJobDetails(jobId: string): Promise<UniverseJobRead> {
  const res = await fetch(`${API_BASE_URL}/universe/jobs/${jobId}`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch job details: ${res.statusText}`);
  }
  return res.json();
}

// -----------------------------------------------------------------------------
// Real-Time Streaming & Live Indicators
// -----------------------------------------------------------------------------

export type StreamState = "CONNECTING" | "CONNECTED" | "DEGRADED" | "DISCONNECTED" | "UNAVAILABLE";

export interface StreamingStatusResponse {
  state: StreamState;
  provider: string;
  credentials_configured: boolean;
  active_subscriptions_count: number;
  max_subscriptions: number;
  last_heartbeat?: string | null;
  uptime_seconds: number;
  reconnect_attempts: number;
  message: string;
}

export interface SubscriptionItemRead {
  instrument_id: number;
  symbol: string;
  exchange_code: string;
  instrument_token?: string | null;
  status: string;
  subscribed_at: string;
  last_tick_at?: string | null;
}

export interface RealtimeQuoteRead {
  instrument_id: number;
  symbol: string;
  exchange_code: string;
  price: number;
  change?: number | null;
  percent_change?: number | null;
  volume?: number | null;
  open_price?: number | null;
  high_price?: number | null;
  low_price?: number | null;
  close_price?: number | null;
  source_timestamp?: string | null;
  receive_timestamp: string;
  provider: string;
  feed_status: "REAL_TIME" | "DELAYED" | "HISTORICAL" | "STALE" | "UNAVAILABLE";
  latency_ms?: number | null;
  updated_at: string;
}

export interface LiveIndicatorRead {
  instrument_id: number;
  symbol: string;
  exchange_code: string;
  timeframe: string;
  calculation_timestamp: string;
  source_timestamp?: string | null;
  provider: string;
  feed_status: "REAL_TIME" | "DELAYED" | "HISTORICAL" | "STALE" | "UNAVAILABLE";
  sma_20?: number | null;
  sma_50?: number | null;
  sma_200?: number | null;
  ema_12?: number | null;
  ema_26?: number | null;
  ema_50?: number | null;
  rsi_14?: number | null;
  macd_line?: number | null;
  macd_signal?: number | null;
  macd_hist?: number | null;
  atr_14?: number | null;
  relative_volume_20?: number | null;
  vwap?: number | null;
  warmup_status: Record<string, boolean>;
  notes?: string | null;
}

export async function fetchStreamingStatus(): Promise<StreamingStatusResponse> {
  const res = await fetch(`${API_BASE_URL}/streaming/status`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch streaming status: ${res.statusText}`);
  return res.json();
}

export async function fetchActiveSubscriptions(): Promise<SubscriptionItemRead[]> {
  const res = await fetch(`${API_BASE_URL}/streaming/subscriptions`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch streaming subscriptions: ${res.statusText}`);
  return res.json();
}

export async function subscribeInstruments(instrumentIds: number[]): Promise<{ subscribed: number[]; failed: any[]; total_active: number }> {
  const res = await fetch(`${API_BASE_URL}/streaming/subscribe`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ instrument_ids: instrumentIds }),
  });
  if (!res.ok) throw new Error(`Subscribe failed: ${res.statusText}`);
  return res.json();
}

export async function unsubscribeInstruments(instrumentIds: number[]): Promise<{ unsubscribed_count: number; total_active: number }> {
  const res = await fetch(`${API_BASE_URL}/streaming/unsubscribe`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ instrument_ids: instrumentIds }),
  });
  if (!res.ok) throw new Error(`Unsubscribe failed: ${res.statusText}`);
  return res.json();
}

export async function fetchLatestQuote(instrumentId: number): Promise<RealtimeQuoteRead | null> {
  const res = await fetch(`${API_BASE_URL}/streaming/quotes/${instrumentId}`, { cache: "no-store" });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`Failed to fetch quote: ${res.statusText}`);
  return res.json();
}

export async function fetchLiveIndicators(
  instrumentId: number,
  timeframe: string = "1d",
  provider?: string
): Promise<LiveIndicatorRead> {
  let url = `${API_BASE_URL}/streaming/indicators/${instrumentId}?timeframe=${timeframe}`;
  if (provider) url += `&provider=${encodeURIComponent(provider)}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch live indicators: ${res.statusText}`);
  return res.json();
}

export async function fetchInstrumentQuote(
  instrumentId: number,
  provider?: string
): Promise<RealtimeQuoteRead> {
  let url = `${API_BASE_URL}/instruments/${instrumentId}/quote`;
  if (provider) url += `?provider=${encodeURIComponent(provider)}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch quote: ${res.statusText}`);
  return res.json();
}

export interface ActiveProviderStatus {
  active_provider: string;
  selected_provider: string;
  name: string;
  feed_status: "REAL_TIME" | "DELAYED" | "HISTORICAL" | "STALE" | "UNAVAILABLE";
  credentials_present: boolean;
  authenticated: boolean;
  is_live_capable: boolean;
  message: string;
  last_evaluated_at: string;
}

export async function fetchActiveProviderStatus(): Promise<ActiveProviderStatus> {
  const res = await fetch(`${API_BASE_URL}/providers/active`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch active provider status: ${res.statusText}`);
  return res.json();
}

export async function selectActiveProvider(provider: string): Promise<ActiveProviderStatus> {
  const res = await fetch(`${API_BASE_URL}/providers/select`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ provider }),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.detail || `Failed to switch provider: ${res.statusText}`);
  }
  return res.json();
}

// --- Market Scanner & Cross-Market Analogues (Phase 6) ---

export interface ScannerConditionsPayload {
  trend?: {
    above_sma20?: boolean;
    above_sma50?: boolean;
    above_sma200?: boolean;
    golden_cross?: boolean;
    death_cross?: boolean;
    bullish_alignment?: boolean;
    bearish_alignment?: boolean;
  };
  momentum?: {
    rsi_oversold?: number | null;
    rsi_overbought?: number | null;
    rsi_bullish_cross_50?: boolean;
    rsi_bearish_cross_50?: boolean;
    macd_bullish_cross?: boolean;
    macd_bearish_cross?: boolean;
    macd_hist_expanding?: boolean;
  };
  volume?: {
    min_relative_volume?: number | null;
    max_relative_volume?: number | null;
    volume_spike_threshold?: number | null;
  };
  volatility?: {
    volatility_expansion?: boolean;
    volatility_compression?: boolean;
  };
  breakout?: {
    breakout_20d_high?: boolean;
    breakdown_20d_low?: boolean;
    breakout_50d_high?: boolean;
    breakdown_50d_low?: boolean;
  };
  analogue?: {
    require_analogues?: boolean;
    min_similarity?: number;
    min_matches?: number;
    confluence_direction?: string | null;
  };
}

export interface ScannerRunCreateRequest {
  exchange?: string;
  timeframe?: string;
  batch_size?: number;
  max_instruments?: number | null;
  conditions?: ScannerConditionsPayload;
  provider?: string | null;
}

export interface ScannerRunRead {
  id: string;
  exchange: string;
  timeframe: string;
  status: "QUEUED" | "IN_PROGRESS" | "COMPLETED" | "CANCELLED" | "FAILED" | string;
  conditions: Record<string, any>;
  total_instruments: number;
  scanned_instruments: number;
  matched_instruments: number;
  error_count: number;
  checkpoint_instrument_id?: number | null;
  cancel_requested: boolean;
  provider_source: string;
  feed_mode: string;
  started_at: string;
  completed_at?: string | null;
  created_by: string;
  created_at: string;
}

export interface ScannerResultRead {
  id: number;
  run_id: string;
  instrument_id: number;
  symbol: string;
  exchange_code: string;
  timeframe: string;
  observation_timestamp: string;
  close_price: number;
  change_percent?: number | null;
  matched_conditions: string[];
  indicator_values: Record<string, any>;
  composite_score: number;
  rank?: number | null;
  analogue_matches_count: number;
  analogue_top_similarity?: number | null;
  analogue_forward_expectation?: number | null;
  provider_source: string;
  feed_mode: string;
  created_at: string;
}

export interface ScannerResultsListResponse {
  total: number;
  page: number;
  page_size: number;
  run_id: string;
  results: ScannerResultRead[];
  ranking_breakdown: Record<string, number>;
}

export interface ScannerCoverageReport {
  total_universe: number;
  exchanges: Record<string, number>;
  eligible_daily: number;
  eligible_intraday: number;
  insufficient_history_count: number;
  active_provider: string;
  feed_status: string;
  last_scanned_at?: string | null;
}

export interface CrossMarketMatch {
  candidate_id: string;
  source_instrument_id: number;
  source_symbol: string;
  source_exchange: string;
  candidate_timestamp: string;
  similarity_score: number;
  is_independent: boolean;
  subsequent_outcomes: Record<string, number>;
}

export interface CrossMarketAnalogueResponse {
  target_instrument_id: number;
  target_symbol: string;
  target_exchange: string;
  query_timestamp: string;
  timeframe: string;
  total_candidates_evaluated: number;
  qualifying_matches_count: number;
  independent_matches_count: number;
  matches: CrossMarketMatch[];
  forecast_summary?: Record<string, any> | null;
  provider_source: string;
  feed_mode: string;
}

export async function fetchScannerCoverage(): Promise<ScannerCoverageReport> {
  const res = await fetch(`${API_BASE_URL}/scanner/coverage`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch scanner coverage: ${res.statusText}`);
  return res.json();
}

export async function createScannerRun(payload: ScannerRunCreateRequest): Promise<ScannerRunRead> {
  const res = await fetch(`${API_BASE_URL}/scanner/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.detail || `Failed to create scanner run: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchScannerRuns(limit: number = 10): Promise<ScannerRunRead[]> {
  const res = await fetch(`${API_BASE_URL}/scanner/runs?limit=${limit}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch scanner runs: ${res.statusText}`);
  return res.json();
}

export async function fetchScannerRun(runId: string): Promise<ScannerRunRead> {
  const res = await fetch(`${API_BASE_URL}/scanner/runs/${runId}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch scanner run details: ${res.statusText}`);
  return res.json();
}

export async function cancelScannerRun(runId: string): Promise<ScannerRunRead> {
  const res = await fetch(`${API_BASE_URL}/scanner/runs/${runId}/cancel`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`Failed to cancel scanner run: ${res.statusText}`);
  return res.json();
}

export async function fetchScannerResults(params?: {
  runId?: string;
  condition?: string;
  minScore?: number;
  exchange?: string;
  page?: number;
  pageSize?: number;
}): Promise<ScannerResultsListResponse> {
  const query = new URLSearchParams();
  if (params?.runId) query.set("run_id", params.runId);
  if (params?.condition) query.set("condition", params.condition);
  if (params?.minScore !== undefined) query.set("min_score", params.minScore.toString());
  if (params?.exchange) query.set("exchange", params.exchange);
  if (params?.page) query.set("page", params.page.toString());
  if (params?.pageSize) query.set("page_size", params.pageSize.toString());

  const res = await fetch(`${API_BASE_URL}/scanner/results?${query.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch scanner results: ${res.statusText}`);
  return res.json();
}

export async function fetchCrossMarketAnalogues(
  instrumentId: number,
  params?: {
    timeframe?: string;
    targetMarkets?: string[];
    minSimilarity?: number;
    topK?: number;
  }
): Promise<CrossMarketAnalogueResponse> {
  const query = new URLSearchParams();
  query.set("instrument_id", instrumentId.toString());
  if (params?.timeframe) query.set("timeframe", params.timeframe);
  if (params?.targetMarkets) {
    params.targetMarkets.forEach((m) => query.append("target_markets", m));
  }
  if (params?.minSimilarity !== undefined) query.set("min_similarity", params.minSimilarity.toString());
  if (params?.topK !== undefined) query.set("top_k", params.topK.toString());

  const res = await fetch(`${API_BASE_URL}/analogues/cross-market?${query.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch cross-market analogues: ${res.statusText}`);
  return res.json();
}

// ---------------------------------------------------------------------------
// Phase 8: Continuous Prediction Validation Engine Interfaces & API Functions
// ---------------------------------------------------------------------------

export interface PredictionRecordRead {
  id: string;
  instrument_id: number;
  symbol: string;
  exchange_code: string;
  market: string;
  timeframe: string;
  created_at: string;
  market_timezone: string;
  created_at_market_tz: string;
  forecast_horizon: string;
  forecast_window_start: string;
  forecast_window_end: string;
  earliest_evaluation_time: string;
  directional_forecast: "bullish" | "bearish" | "neutral" | "insufficient_evidence";
  forecasted_return?: number | null;
  forecasted_range_low?: number | null;
  forecasted_range_high?: number | null;
  composite_score?: number | null;
  is_calibrated_probability: boolean;
  rationale?: string | null;
  evidence_snapshot?: Record<string, any> | null;
  input_candle_timestamp?: string | null;
  input_data_hash: string;
  data_available_at?: string | null;
  reference_price: number;
  status: "PENDING" | "EVALUATED" | "EXPIRED" | "FAILED" | "CANCELLED";
  evaluation_status: "PENDING" | "EVALUATED" | "EXPIRED" | "FAILED" | "CANCELLED";
  evaluated_at?: string | null;
  outcome_price?: number | null;
  realized_return?: number | null;
  realized_direction?: "UP" | "DOWN" | "FLAT" | null;
  is_direction_correct?: boolean | null;
  absolute_error?: number | null;
  squared_error?: number | null;
  outcome_candle_id?: number | null;
  outcome_candle_timestamp?: string | null;
  evaluation_reason?: string | null;
  retry_count: number;
  data_source: string;
  engine_version: string;
  created_by: string;
}

export interface PredictionListResponse {
  total: number;
  items: PredictionRecordRead[];
}

export interface ScoreBucketMetrics {
  bucket_range: string;
  total_predictions: number;
  evaluated_count: number;
  directional_accuracy?: number | null;
  wilson_ci_lower?: number | null;
  wilson_ci_upper?: number | null;
  mean_absolute_error?: number | null;
  status_label: string;
}

export interface ValidationMetricsSummary {
  total_predictions: number;
  pending_count: number;
  evaluated_count: number;
  expired_count: number;
  failed_count: number;
  directional_accuracy?: number | null;
  wilson_ci_lower?: number | null;
  wilson_ci_upper?: number | null;
  sample_size_flag: string;
  mean_absolute_error?: number | null;
  root_mean_squared_error?: number | null;
  random_walk_baseline_accuracy: number;
  majority_class_baseline_accuracy?: number | null;
  majority_class_name?: string | null;
  accuracy_by_horizon: Record<string, { total: number; evaluated: number; accuracy?: number | null; wilson_ci?: [number, number] }>;
  score_bucket_breakdown: ScoreBucketMetrics[];
  market_breakdown: Record<string, any>;
  engine_version: string;
  is_calibrated_probability: boolean;
  disclaimer: string;
}

export interface EngineVersionComparison {
  engine_version: string;
  total_predictions: number;
  evaluated_count: number;
  directional_accuracy?: number | null;
  wilson_ci_lower?: number | null;
  wilson_ci_upper?: number | null;
  mean_absolute_error?: number | null;
  root_mean_squared_error?: number | null;
  sample_size_flag: string;
}

export interface EvaluatorHealthStatus {
  service_status: string;
  total_pending: number;
  ready_for_evaluation: number;
  waiting_window_elapse: number;
  overdue_unfinalized: number;
  total_expired: number;
  last_run_timestamp?: string | null;
  active_provider: string;
  notes: string;
}

export interface EvaluationRunResult {
  total_evaluated_in_run: number;
  newly_evaluated_count: number;
  still_pending_count: number;
  newly_expired_count: number;
  failed_count: number;
  run_timestamp: string;
}

export async function fetchPredictions(params?: {
  symbol?: string;
  exchange?: string;
  horizon?: string;
  status?: string;
  engine_version?: string;
  page?: number;
  page_size?: number;
}): Promise<PredictionListResponse> {
  const query = new URLSearchParams();
  if (params?.symbol) query.set("symbol", params.symbol);
  if (params?.exchange) query.set("exchange", params.exchange);
  if (params?.horizon) query.set("horizon", params.horizon);
  if (params?.status) query.set("status", params.status);
  if (params?.engine_version) query.set("engine_version", params.engine_version);
  if (params?.page) query.set("page", params.page.toString());
  if (params?.page_size) query.set("page_size", params.page_size.toString());

  const res = await fetch(`${API_BASE_URL}/predictions?${query.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch predictions: ${res.statusText}`);
  return res.json();
}

export async function fetchPredictionById(id: string): Promise<PredictionRecordRead> {
  const res = await fetch(`${API_BASE_URL}/predictions/${id}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch prediction ${id}: ${res.statusText}`);
  return res.json();
}

export async function createProspectivePrediction(data: {
  symbol?: string;
  instrument_id?: number;
  exchange?: string;
  horizon: string;
  engine_version?: string;
}): Promise<PredictionRecordRead> {
  const res = await fetch(`${API_BASE_URL}/predictions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => null);
    throw new Error(err?.detail || `Failed to create prospective prediction: ${res.statusText}`);
  }
  return res.json();
}

export async function batchCreatePredictions(data: {
  symbols?: string[];
  exchange?: string;
  horizon: string;
  engine_version?: string;
}): Promise<{ created_count: number; items: PredictionRecordRead[] }> {
  const res = await fetch(`${API_BASE_URL}/predictions/batch`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => null);
    throw new Error(err?.detail || `Failed to batch create predictions: ${res.statusText}`);
  }
  return res.json();
}

export async function triggerEvaluation(params?: {
  batch_size?: number;
  timeout_days?: number;
}): Promise<EvaluationRunResult> {
  const res = await fetch(`${API_BASE_URL}/predictions/evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params || {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => null);
    throw new Error(err?.detail || `Failed to run evaluator: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchValidationMetrics(params?: {
  engine_version?: string;
  horizon?: string;
  exchange?: string;
}): Promise<ValidationMetricsSummary> {
  const query = new URLSearchParams();
  if (params?.engine_version) query.set("engine_version", params.engine_version);
  if (params?.horizon) query.set("horizon", params.horizon);
  if (params?.exchange) query.set("exchange", params.exchange);

  const res = await fetch(`${API_BASE_URL}/predictions/metrics/summary?${query.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch validation metrics: ${res.statusText}`);
  return res.json();
}

export async function fetchEngineVersionComparisons(): Promise<EngineVersionComparison[]> {
  const res = await fetch(`${API_BASE_URL}/predictions/metrics/versions`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch engine version comparisons: ${res.statusText}`);
  return res.json();
}

export async function fetchEvaluatorHealth(): Promise<EvaluatorHealthStatus> {
  const res = await fetch(`${API_BASE_URL}/predictions/evaluator/health`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch evaluator health: ${res.statusText}`);
  return res.json();
}

// -------------------------------------------------------------
// Unified Intelligence Architecture Types & Client Functions (Mission 10)
// -------------------------------------------------------------

export interface PriceTargetProbability {
  target_price: number;
  target_return_pct: number;
  touch_probability: number;
  close_probability: number;
  touch_ci_95: [number, number];
  close_ci_95: [number, number];
  event_type: "UPSIDE" | "DOWNSIDE";
}

export interface MultiHorizonTargetProbabilities {
  horizon: string;
  horizon_days: number;
  reference_price: number;
  expected_return_pct: number;
  expected_volatility_pct: number;
  distribution_percentiles: Record<string, number>;
  return_percentiles: Record<string, number>;
  target_probabilities: PriceTargetProbability[];
  expected_max_drawdown_pct: number;
  expected_max_favourable_pct: number;
  calibration_status: string;
  calibration_details: string;
}

export interface ScenarioOutcome {
  scenario_name: string;
  probability: number;
  target_price_low: number;
  target_price_high: number;
  expected_return_range_pct: [number, number];
  expected_horizon: string;
  key_catalysts: string[];
  invalidation_criteria: string[];
  historical_support: string;
  potential_downside_pct: number;
}

export interface ModeADiscoveryOpportunity {
  instrument_id: number;
  symbol: string;
  exchange: string;
  name: string;
  sector?: string | null;
  latest_price: number;
  data_timestamp: string;
  data_provenance: string;
  directional_bias: "bullish" | "bearish" | "neutral" | "insufficient_evidence";
  primary_horizon: string;
  expected_attractiveness_score: number;
  rank: number;
  discovery_category: string;
  signals: string[];
  expected_return_pct: number;
  downside_risk_pct: number;
  touch_probability_target: number;
  volatility_regime: "low" | "normal" | "expanding" | "extreme";
  supporting_evidence: string[];
  contradictory_evidence: string[];
  relevant_catalysts: string[];
  analogues_count: number;
  top_analogue_similarity?: number | null;
  calibration_status: string;
}

export interface ModeADiscoveryResponse {
  scan_id: string;
  scan_timestamp: string;
  exchange: string;
  total_instruments_scanned: number;
  matched_opportunities_count: number;
  market_regime: string;
  benchmark_status: {
    nifty50: number;
    change_pct: number;
    india_vix: number;
    macro_posture: string;
  };
  top_ranked: ModeADiscoveryOpportunity[];
  bullish_candidates: ModeADiscoveryOpportunity[];
  bearish_candidates: ModeADiscoveryOpportunity[];
  emerging_momentum: ModeADiscoveryOpportunity[];
  unusual_volume: ModeADiscoveryOpportunity[];
  sector_opportunities: ModeADiscoveryOpportunity[];
  high_risk_candidates: ModeADiscoveryOpportunity[];
  fundamental_improvement?: ModeADiscoveryOpportunity[];
  corporate_event_opportunities?: ModeADiscoveryOpportunity[];
  divergence_candidates?: ModeADiscoveryOpportunity[];
  disclaimer: string;
}

export interface NewsIntelligenceItem {
  id: string;
  source: string;
  original_url?: string | null;
  headline: string;
  summary: string;
  published_at: string;
  event_timestamp?: string | null;
  sentiment: "POSITIVE" | "NEGATIVE" | "NEUTRAL";
  sentiment_score: number;
  event_classification: string;
  potential_impact: "HIGH" | "MEDIUM" | "LOW";
  expected_impact_horizon: string;
  source_reliability: number;
  corroborating_sources: string[];
  contradictory_reporting?: string | null;
  point_in_time_verified: boolean;
}

export interface FundamentalIntelligence {
  symbol: string;
  fiscal_period: string;
  revenue_cr?: number | null;
  revenue_growth_yoy_pct?: number | null;
  ebitda_cr?: number | null;
  ebitda_margin_pct?: number | null;
  net_profit_cr?: number | null;
  net_profit_margin_pct?: number | null;
  eps_inr?: number | null;
  pe_ratio?: number | null;
  pb_ratio?: number | null;
  industry_pe?: number | null;
  roe_pct?: number | null;
  roce_pct?: number | null;
  debt_to_equity?: number | null;
  free_cash_flow_cr?: number | null;
  promoter_holding_pct?: number | null;
  institutional_holding_pct?: number | null;
  promoter_pledged_pct?: number | null;
  piotroski_f_score?: number | null;
  piotroski_components?: Record<string, any>;
  altman_z_score?: number | null;
  altman_model_used?: string | null;
  altman_zone?: string | null;
  altman_components?: Record<string, any>;
  financial_health_score: number;
  health_assessment: string;
  valuation_verdict: string;
  red_flags: string[];
  strengths: string[];
}

export interface SectorIntelligence {
  sector_name: string;
  sector_trend: string;
  relative_strength_vs_nifty: number;
  sector_leadership_rank: number;
  sector_momentum_score: number;
  peer_comparisons: Array<Record<string, any>>;
  sector_wide_catalysts: string[];
  stock_vs_sector_divergence: string;
}

export interface MacroIntelligence {
  nifty50_close: number;
  nifty50_change_pct: number;
  nifty50_trend_regime: string;
  sensex_close: number;
  bank_nifty_trend: string;
  india_vix: number;
  vix_regime: string;
  inr_usd_rate: number;
  crude_brent_usd: number;
  ten_year_gsec_yield: number;
  fii_dii_flow_trend: string;
  market_breadth_advance_decline: number;
  macro_risk_posture: string;
}

export interface ModeBDeepIntelligenceReport {
  instrument_id: number;
  symbol: string;
  exchange: string;
  name: string;
  sector?: string | null;
  as_of: string;
  reference_price: number;
  data_provenance: string;
  overall_directional_bias: "bullish" | "bearish" | "neutral" | "insufficient_evidence";
  composite_conviction: number;
  fusion_rationale: string;
  layer_contributions: Record<string, number>;
  agreements: string[];
  contradictions: string[];
  invalidation_criteria: string[];
  multi_horizon_forecasts: Record<string, MultiHorizonTargetProbabilities>;
  scenarios: ScenarioOutcome[];
  technical_intelligence: Record<string, any>;
  news_intelligence: {
    evidence: Record<string, any>;
    recent_articles: NewsIntelligenceItem[];
  };
  fundamental_intelligence?: FundamentalIntelligence | null;
  sector_intelligence?: SectorIntelligence | null;
  macro_intelligence?: MacroIntelligence | null;
  historical_analogue_intelligence: Record<string, any>;
  data_quality_rating: string;
  calibration_status: string;
  disclaimer: string;
}

export async function fetchMarketDiscovery(params?: {
  exchange?: string;
  min_candles?: number;
  provider?: string;
}): Promise<ModeADiscoveryResponse> {
  const query = new URLSearchParams();
  if (params?.exchange) query.set("exchange", params.exchange);
  if (params?.min_candles) query.set("min_candles", String(params.min_candles));
  if (params?.provider) query.set("provider", params.provider);

  const res = await fetch(`${API_BASE_URL}/discovery?${query.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch autonomous discovery: ${res.statusText}`);
  return res.json();
}

export async function fetchDeepStockIntelligence(
  instrumentId: number,
  provider?: string
): Promise<ModeBDeepIntelligenceReport> {
  const query = new URLSearchParams();
  if (provider) query.set("provider", provider);

  const res = await fetch(`${API_BASE_URL}/deep-intelligence/${instrumentId}?${query.toString()}`, { cache: "no-store" });
  if (!res.ok) {
    const err = await res.json().catch(() => null);
    throw new Error(err?.detail || `Failed to fetch deep stock intelligence: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchCustomTargetProbabilities(
  instrumentId: number,
  horizonDays: number = 30,
  targets?: string
): Promise<PriceTargetProbability[]> {
  const query = new URLSearchParams();
  query.set("horizon_days", String(horizonDays));
  if (targets) query.set("targets", targets);

  const res = await fetch(`${API_BASE_URL}/deep-intelligence/${instrumentId}/probabilities?${query.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to calculate target probabilities: ${res.statusText}`);
  return res.json();
}

export async function fetchInstrumentNews(
  instrumentId: number,
  lookbackDays: number = 90
): Promise<NewsIntelligenceItem[]> {
  const query = new URLSearchParams();
  query.set("lookback_days", String(lookbackDays));

  const res = await fetch(`${API_BASE_URL}/deep-intelligence/${instrumentId}/news?${query.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch instrument news: ${res.statusText}`);
  return res.json();
}

export async function fetchInstrumentFundamentals(
  instrumentId: number
): Promise<FundamentalIntelligence | null> {
  const res = await fetch(`${API_BASE_URL}/deep-intelligence/${instrumentId}/fundamentals`, { cache: "no-store" });
  if (!res.ok) {
    if (res.status === 404) return null;
    throw new Error(`Failed to fetch fundamentals: ${res.statusText}`);
  }
  return res.json();
}


// ============================================================================
// MISSION 13.1 GENUINE MARKET DATA & PROVENANCE CONTRACT INTERFACES
// ============================================================================

export interface IndexQuoteItem {
  symbol: string;
  name: string;
  price: number | null;
  change: number | null;
  percent_change: number | null;
  instrument_id?: number | null;
  provider: string;
  feed_status: "LIVE" | "DELAYED_15M" | "END_OF_DAY" | "STALE" | "UNAVAILABLE" | "PROVIDER_ERROR";
  market_timestamp?: string | null;
  retrieval_timestamp: string;
  status_explanation?: string | null;
}

export interface MarketRegimeResponse {
  regime_classification: string;
  realized_volatility_pct: number | null;
  directional_trend?: string;
  sma_10?: number | null;
  sma_20?: number | null;
  india_vix: number | null;
  vix_feed_status?: string;
  vix_calculation_status?: string;
  vix_observation_date?: string | null;
  vix_freshness_status?: string;
  nifty_observation_date?: string | null;
  nifty_freshness_status?: string;
  nifty_calculation_status?: string;
  lookback_sessions: number;
  min_required_sessions?: number;
  calculation_methodology: string;
  source_index: string;
  first_observation_date?: string | null;
  last_observation_date?: string | null;
  timestamp_utc: string;
  calculation_status?: string;
  feed_status: string;
  is_stale?: boolean;
  freshness_status?: string;
  max_acceptable_age_days?: number;
}

export interface PortfolioPositionInput {
  symbol: string;
  exchange: string;
  weight_pct: number;
  shares?: number;
  entry_price?: number;
}

export interface PortfolioVaRRequest {
  positions: {
    symbol: string;
    exchange: string;
    weight_pct: number;
    shares?: number;
    entry_price?: number;
  }[];
  portfolio_value: number;
  confidence_level?: number;
  lookback_days?: number;
  lookback_trading_sessions?: number;
}

export interface PortfolioVaRResponse {
  has_sufficient_data: boolean;
  var_amount?: number | null;
  var_percentage?: number | null;
  sample_size_days: number;
  confidence_level: number;
  requested_lookback_days: number;
  requested_lookback_trading_sessions?: number | null;
  actual_observation_count?: number;
  first_observation_date?: string | null;
  last_observation_date?: string | null;
  calendar_start_date?: string | null;
  calendar_end_date?: string | null;
  missing_observation_count?: number;
  return_frequency: string;
  methodology: string;
  limitations: string;
  calculation_timestamp_utc: string;
  message?: string | null;
  asset_weights?: Record<string, number> | null;
  renormalization_applied?: boolean;
}

export interface ProviderTelemetryItem {
  id: string;
  name: string;
  category: string;
  configuration_status: string;
  authentication_status: string;
  reachability_status: string;
  payload_validity: string;
  data_availability: string;
  freshness_status?: string;
  provenance_status?: string;
  latency_ms: number | null;
  last_checked_utc: string;
  market_session_date?: string | null;
  licensing_status: string;
  licensing_class: string;
  rate_limits: string;
  notes: string;
}

export async function fetchIndexQuotes(): Promise<IndexQuoteItem[]> {
  const res = await fetch(`${API_BASE_URL}/market-data/index-quotes`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch index quotes: ${res.statusText}`);
  return res.json();
}

export async function fetchBatchQuotes(symbols: string[]): Promise<Record<string, {
  price: number | null;
  change: number | null;
  percent_change: number | null;
  volume: number | null;
  feed_status: string;
  provider: string;
  timestamp?: string;
  status_explanation?: string;
}>> {
  if (symbols.length === 0) return {};
  const query = new URLSearchParams({ symbols: symbols.join(",") });
  const res = await fetch(`${API_BASE_URL}/market-data/batch-quotes?${query.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch batch quotes: ${res.statusText}`);
  return res.json();
}

export async function fetchMarketRegime(): Promise<MarketRegimeResponse> {
  const res = await fetch(`${API_BASE_URL}/market-data/regime`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch market regime: ${res.statusText}`);
  return res.json();
}

export async function fetchPortfolioVaR(payload: PortfolioVaRRequest): Promise<PortfolioVaRResponse> {
  const res = await fetch(`${API_BASE_URL}/market-data/portfolio-var`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`Failed to calculate portfolio VaR: ${res.statusText}`);
  return res.json();
}

export async function fetchProvidersTelemetry(): Promise<ProviderTelemetryItem[]> {
  const res = await fetch(`${API_BASE_URL}/market-data/providers-telemetry`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch providers telemetry: ${res.statusText}`);
  return res.json();
}
