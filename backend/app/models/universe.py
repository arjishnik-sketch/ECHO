"""Universe and Historical Backfill SQLAlchemy Models."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, BigInteger, Integer, String, Text, Boolean, DateTime, ForeignKey, UniqueConstraint, JSON
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class UniverseImportRun(Base):
    """Audit record of instrument-master import executions."""

    __tablename__ = "universe_import_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source = Column(String(512), nullable=False)                         # URL or file path
    exchange = Column(String(32), default="ALL", nullable=False)        # ALL, NSE, BSE
    total_rows = Column(Integer, default=0, nullable=False)
    accepted_rows = Column(Integer, default=0, nullable=False)
    skipped_rows = Column(Integer, default=0, nullable=False)
    rejection_summary = Column(JSON, nullable=True)                     # Breakdown of rejection reasons
    status = Column(String(32), default="COMPLETED", nullable=False)     # IN_PROGRESS, COMPLETED, FAILED
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(String(64), default="system", nullable=False)


class InstrumentBackfillStatus(Base):
    """Per-instrument and per-timeframe historical candle backfill tracking."""

    __tablename__ = "instrument_backfill_status"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    instrument_id = Column(Integer, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True)
    timeframe = Column(String(16), default="1d", nullable=False, index=True)
    requested_start = Column(DateTime(timezone=True), nullable=True)
    requested_end = Column(DateTime(timezone=True), nullable=True)
    last_backfilled_timestamp = Column(DateTime(timezone=True), nullable=True)
    earliest_available_timestamp = Column(DateTime(timezone=True), nullable=True)
    total_candles_ingested = Column(Integer, default=0, nullable=False)
    status = Column(String(32), default="PENDING", nullable=False, index=True)  # PENDING, SYNCING, SYNCED, FAILED, EMPTY, STALE
    retry_count = Column(Integer, default=0, nullable=False)
    last_error = Column(Text, nullable=True)
    provider_source = Column(String(32), default="samco", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint("instrument_id", "timeframe", name="uq_backfill_inst_tf"),
    )

    instrument = relationship("Instrument", back_populates="backfill_statuses")


class UniverseJob(Base):
    """Asynchronous job record with resumable checkpointing."""

    __tablename__ = "universe_jobs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    job_type = Column(String(32), nullable=False, index=True)           # import_universe, backfill_history
    provider = Column(String(32), default="samco", nullable=False)
    exchange = Column(String(16), default="NSE", nullable=False)        # NSE, BSE, ALL
    timeframe = Column(String(16), default="1d", nullable=False)
    start_date = Column(DateTime(timezone=True), nullable=True)
    end_date = Column(DateTime(timezone=True), nullable=True)
    batch_size = Column(Integer, default=50, nullable=False)
    status = Column(String(32), default="QUEUED", nullable=False, index=True)  # QUEUED, IN_PROGRESS, COMPLETED, FAILED, CANCELLED
    total_instruments = Column(Integer, default=0, nullable=False)
    processed_instruments = Column(Integer, default=0, nullable=False)
    failed_instruments = Column(Integer, default=0, nullable=False)
    checkpoint_instrument_id = Column(Integer, nullable=True)           # Resumption point
    error_message = Column(Text, nullable=True)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    created_by = Column(String(64), default="system", nullable=False)
