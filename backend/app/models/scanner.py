"""Market Scanner SQLAlchemy Models."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    BigInteger,
    Integer,
    String,
    Text,
    Boolean,
    Numeric,
    DateTime,
    ForeignKey,
    JSON,
)
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class ScannerRun(Base):
    """Execution audit and state tracking for a bounded market scan."""

    __tablename__ = "scanner_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    exchange = Column(String(16), nullable=False, default="ALL", index=True)      # NSE, BSE, ALL
    timeframe = Column(String(16), nullable=False, default="1d", index=True)      # 1d, 1h, 15m
    status = Column(String(32), nullable=False, default="QUEUED", index=True)     # QUEUED, IN_PROGRESS, COMPLETED, CANCELLED, FAILED
    conditions = Column(JSON, nullable=False)                                     # Active filter criteria & parameters
    total_instruments = Column(Integer, default=0, nullable=False)
    scanned_instruments = Column(Integer, default=0, nullable=False)
    matched_instruments = Column(Integer, default=0, nullable=False)
    error_count = Column(Integer, default=0, nullable=False)
    checkpoint_instrument_id = Column(Integer, nullable=True)                    # Resumption point
    cancel_requested = Column(Boolean, default=False, nullable=False)
    provider_source = Column(String(32), default="yfinance", nullable=False)
    feed_mode = Column(String(32), default="DELAYED", nullable=False)
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(String(64), default="analyst", nullable=False)
    error_log = Column(JSON, nullable=True)                                       # Error events / skipped instruments
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    results = relationship("ScannerResult", back_populates="run", cascade="all, delete-orphan", passive_deletes=True)


class ScannerResult(Base):
    """Individual instrument condition matches and explainable ranking outcomes."""

    __tablename__ = "scanner_results"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(String(36), ForeignKey("scanner_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    instrument_id = Column(Integer, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol = Column(String(32), nullable=False, index=True)
    exchange_code = Column(String(16), nullable=False, index=True)
    timeframe = Column(String(16), nullable=False, default="1d")
    observation_timestamp = Column(DateTime(timezone=True), nullable=False)
    close_price = Column(Numeric(18, 4), nullable=False)
    change_percent = Column(Numeric(8, 4), nullable=True)
    matched_conditions = Column(JSON, nullable=False)                             # List of string criteria tags
    indicator_values = Column(JSON, nullable=False)                               # Dictionary of computed indicators
    composite_score = Column(Numeric(6, 4), default=0.0, nullable=False, index=True) # Ranking score
    rank = Column(Integer, nullable=True)
    analogue_matches_count = Column(Integer, default=0, nullable=False)
    analogue_top_similarity = Column(Numeric(5, 4), nullable=True)
    analogue_forward_expectation = Column(Numeric(8, 4), nullable=True)
    provider_source = Column(String(64), default="Yahoo Finance", nullable=False)
    feed_mode = Column(String(32), default="DELAYED", nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    run = relationship("ScannerRun", back_populates="results")
    instrument = relationship("Instrument")
