"""SQLAlchemy model for the prospective Prediction Validation Ledger."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    Integer,
    BigInteger,
    Numeric,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    JSON,
    Index,
)
from sqlalchemy.orm import relationship

from backend.app.db.base import Base


class PredictionRecord(Base):
    """Prospective forecast ledger record.
    
    Stores prospective market forecasts at time of generation with an immutable
    audit trail of input data, rationale, and provenance.
    Outcome evaluation fields are populated asynchronously once the evaluation horizon concludes.
    """

    __tablename__ = "prediction_records"

    # Identity
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    instrument_id = Column(Integer, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol = Column(String(32), nullable=False, index=True)
    exchange_code = Column(String(16), nullable=False, index=True)
    market = Column(String(32), default="IN", nullable=False)
    timeframe = Column(String(16), default="1d", nullable=False)

    # Creation Timestamps & Market Timezone
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    market_timezone = Column(String(64), default="Asia/Kolkata", nullable=False)
    created_at_market_tz = Column(String(64), nullable=True)

    # Forecast Horizon & Time Window Conventions
    forecast_horizon = Column(String(16), default="1d", nullable=False, index=True)  # '15m', '1h', '1d'
    forecast_window_start = Column(DateTime(timezone=True), nullable=False)
    forecast_window_end = Column(DateTime(timezone=True), nullable=False)
    earliest_evaluation_time = Column(DateTime(timezone=True), nullable=False, index=True)

    # Forecast Content (Immutable)
    directional_forecast = Column(String(32), nullable=False)  # 'bullish', 'bearish', 'neutral', 'insufficient_evidence'
    forecasted_return = Column(Numeric(10, 6), nullable=True)   # Expected return from analogue distribution or null
    forecasted_range_low = Column(Numeric(10, 6), nullable=True)
    forecasted_range_high = Column(Numeric(10, 6), nullable=True)
    composite_score = Column(Numeric(6, 2), nullable=True)      # Composite research score (0-100)
    rationale = Column(Text, nullable=False)
    evidence_snapshot = Column(JSON, nullable=False)            # Complete JSON snapshot of indicators, analogues, and components

    # Input Data Provenance & Cryptographic Audit Hash
    input_candle_timestamp = Column(DateTime(timezone=True), nullable=False)
    input_candle_id = Column(BigInteger, nullable=True)
    input_data_hash = Column(String(64), nullable=False)        # SHA-256 of the input OHLCV series
    reference_price = Column(Numeric(18, 4), nullable=False)    # Price at forecast generation (observation close)
    data_source = Column(String(64), default="Yahoo Finance", nullable=False)
    feed_mode = Column(String(32), default="DELAYED", nullable=False)
    source_timestamp = Column(DateTime(timezone=True), nullable=True)
    data_available_at = Column(DateTime(timezone=True), nullable=False)

    # Version Tracking
    feature_engine_version = Column(String(32), default="v1.0.0", nullable=False)
    prediction_engine_version = Column(String(64), default="echo-signal-v1.0.0", nullable=False, index=True)
    config_version = Column(String(32), default="default-v1", nullable=False)

    # Prediction Status: PENDING, EVALUATED, INSUFFICIENT_DATA, EXPIRED, FAILED
    status = Column(String(32), default="PENDING", nullable=False, index=True)

    # --- Asynchronous Evaluation Outcomes (Never overwrite forecast fields above) ---
    evaluated_at = Column(DateTime(timezone=True), nullable=True)
    evaluation_status = Column(String(32), default="PENDING", nullable=False)
    outcome_price = Column(Numeric(18, 4), nullable=True)       # Price observed at horizon conclusion
    realized_return = Column(Numeric(10, 6), nullable=True)      # (outcome_price - reference_price) / reference_price
    realized_direction = Column(String(16), nullable=True)      # 'UP', 'DOWN', 'FLAT'
    is_direction_correct = Column(Boolean, nullable=True)       # True if directional_forecast matches realized_direction
    absolute_error = Column(Numeric(10, 6), nullable=True)      # abs(forecasted_return - realized_return)
    squared_error = Column(Numeric(12, 8), nullable=True)       # (forecasted_return - realized_return)**2
    outcome_candle_id = Column(BigInteger, nullable=True)
    outcome_candle_timestamp = Column(DateTime(timezone=True), nullable=True)
    evaluation_reason = Column(Text, nullable=True)             # Explanation or error diagnosis
    retry_count = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    instrument = relationship("Instrument")

    __table_args__ = (
        Index("ix_pred_status_eval_time", "status", "earliest_evaluation_time"),
        Index("ix_pred_inst_horizon_status", "instrument_id", "forecast_horizon", "status"),
        Index("ix_pred_engine_version_created", "prediction_engine_version", "created_at"),
    )
