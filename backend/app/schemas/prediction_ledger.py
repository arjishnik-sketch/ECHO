"""Pydantic schemas for the Prediction Validation Ledger and Evaluation Engine."""

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
from pydantic import BaseModel, Field, computed_field


class PredictionCreateRequest(BaseModel):
    """Request to generate and record a prospective forecast."""

    instrument_id: Optional[int] = Field(None, description="Database instrument ID (or specify symbol + exchange)")
    symbol: Optional[str] = Field(None, description="Instrument ticker symbol (e.g. RELIANCE, AAPL)")
    exchange: Optional[str] = Field(None, description="Exchange code (e.g. NSE, BSE, NASDAQ, NYSE)")
    horizon: str = Field("1d", description="Forecast horizon: '15m', '1h', '1d'")
    engine_version: str = Field("echo-signal-v1.0.0", description="Prediction engine rule version")
    allow_duplicate: bool = Field(False, description="Whether to allow duplicate forecasts for the same input state")


class PredictionBatchCreateRequest(BaseModel):
    """Request to batch generate prospective forecasts across the indexed universe."""

    exchange: str = Field("ALL", description="Target exchange: 'ALL', 'NSE', 'BSE', 'NASDAQ'")
    horizon: str = Field("1d", description="Forecast horizon: '15m', '1h', '1d'")
    max_instruments: Optional[int] = Field(None, ge=1, le=100, description="Optional cap on instruments evaluated")
    engine_version: str = Field("echo-signal-v1.0.0", description="Prediction engine rule version")
    allow_duplicate: bool = Field(False, description="Whether to allow duplicate forecasts for the same input state")


class PredictionRead(BaseModel):
    """Immutable forecast record with provenance and asynchronous evaluation outcomes."""

    id: str
    instrument_id: int
    symbol: str
    exchange_code: str
    market: str
    timeframe: str
    created_at: datetime
    market_timezone: str
    created_at_market_tz: Optional[str] = None
    forecast_horizon: str
    forecast_window_start: datetime
    forecast_window_end: datetime
    earliest_evaluation_time: datetime

    # Forecast Content
    directional_forecast: str
    forecasted_return: Optional[float] = None
    forecasted_range_low: Optional[float] = None
    forecasted_range_high: Optional[float] = None
    composite_score: Optional[float] = None
    rationale: str
    evidence_snapshot: Dict[str, Any]

    # Provenance & Audit
    input_candle_timestamp: datetime
    input_data_hash: str
    reference_price: float
    data_source: str
    feed_mode: str
    source_timestamp: Optional[datetime] = None
    data_available_at: datetime
    feature_engine_version: str
    prediction_engine_version: str
    config_version: str
    status: str

    # Evaluation Outcomes
    evaluated_at: Optional[datetime] = None
    evaluation_status: str
    outcome_price: Optional[float] = None
    realized_return: Optional[float] = None
    realized_direction: Optional[str] = None
    is_direction_correct: Optional[bool] = None
    absolute_error: Optional[float] = None
    squared_error: Optional[float] = None
    outcome_candle_timestamp: Optional[datetime] = None
    evaluation_reason: Optional[str] = None
    retry_count: int
    updated_at: datetime

    @computed_field
    @property
    def engine_version(self) -> str:
        return self.prediction_engine_version

    class Config:
        from_attributes = True


class PredictionListResponse(BaseModel):
    """Paginated list of prediction ledger records with summary telemetry."""

    total: int
    pending_count: int
    evaluated_count: int
    expired_count: int
    items: List[PredictionRead]


class EvaluationTriggerRequest(BaseModel):
    """Request parameters for triggering prospective evaluation runs."""

    batch_size: int = Field(50, ge=1, le=200, description="Maximum pending predictions to evaluate in one run")
    timeout_days: int = Field(7, ge=1, le=90, description="Days after earliest_evaluation_time before marking EXPIRED")


class EvaluationRunResult(BaseModel):
    """Outcome telemetry of a prospective evaluation execution."""

    total_evaluated_in_run: int
    newly_evaluated_count: int
    still_pending_count: int
    newly_expired_count: int
    failed_count: int
    run_timestamp: datetime


class ScoreBucketMetrics(BaseModel):
    """Metrics aggregated within a specific composite research score range."""

    bucket_range: str
    total_evaluated: int
    correct_count: int
    directional_accuracy: Optional[float]
    wilson_ci_95: Optional[Tuple[float, float]]


class ValidationMetricsSummary(BaseModel):
    """Comprehensive prospective validation performance metrics with uncertainty intervals."""

    total_predictions: int
    evaluated_count: int
    pending_count: int
    expired_count: int
    insufficient_data_count: int
    failed_count: int

    # Directional Performance
    sample_size: int = Field(..., description="Number of evaluated predictions excluding neutral/insufficient data")
    directional_accuracy: Optional[float] = Field(None, description="Fraction of correct directional predictions")
    directional_accuracy_ci_95: Optional[Tuple[float, float]] = Field(None, description="Wilson score 95% confidence interval")
    status_label: str = Field("PILOT / INSUFFICIENT SAMPLE", description="'PILOT / INSUFFICIENT SAMPLE' if N < 30 else 'CONFIRMED SAMPLE'")

    # Numerical Forecast Performance (if supported)
    mean_absolute_error: Optional[float] = None
    root_mean_squared_error: Optional[float] = None
    is_calibrated_probability: bool = Field(False, description="Explicit disclaimer: ECHO scores are heuristic, not calibrated probabilities")

    # Baseline Comparisons
    baseline_random_accuracy: float = Field(0.50, description="Random walk directional baseline (50.0%)")
    baseline_majority_class_accuracy: Optional[float] = Field(None, description="Accuracy achieved by guessing majority class always")

    # Granular Segmentations
    accuracy_by_horizon: Dict[str, Optional[float]] = Field(default_factory=dict)
    score_bucket_breakdown: List[ScoreBucketMetrics] = Field(default_factory=list)
    performance_by_market: Dict[str, Dict[str, Any]] = Field(default_factory=dict)


class EngineVersionComparison(BaseModel):
    """Comparative performance telemetry across distinct engine rule versions."""

    version_name: str
    total_predictions: int
    evaluated_count: int
    sample_size: int
    directional_accuracy: Optional[float]
    wilson_ci_95: Optional[Tuple[float, float]]
    mean_absolute_error: Optional[float]
    root_mean_squared_error: Optional[float]
    status_label: str


class EvaluatorHealthStatus(BaseModel):
    """Operational health telemetry of the continuous evaluation pipeline."""

    is_healthy: bool
    active_provider: str
    total_ledger_records: int
    pending_evaluations: int
    overdue_evaluations: int  # Pending past earliest_evaluation_time
    oldest_pending_time: Optional[datetime]
    last_evaluation_time: Optional[datetime]
