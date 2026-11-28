"""Instrument SQLAlchemy Model."""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint, Numeric
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class Instrument(Base):
    """Financial instrument (equity, index, ETF)."""

    __tablename__ = "instruments"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(32), nullable=False, index=True)             # e.g., RELIANCE, AAPL
    exchange_code = Column(String(16), ForeignKey("market_sessions.code"), nullable=False, index=True)
    provider_ticker = Column(String(64), nullable=False, index=True)    # e.g., RELIANCE.NS, AAPL
    name = Column(String(256), nullable=False)
    asset_type = Column(String(32), default="equity", nullable=False)   # equity, index, etf
    currency = Column(String(8), default="INR", nullable=False)
    data_source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_synthetic = Column(Boolean, default=False, nullable=False)

    # ScripMaster provider metadata (Phase 2)
    instrument_token = Column(String(64), nullable=True, index=True)    # e.g., 29678_NSE
    trading_symbol = Column(String(64), nullable=True)                  # e.g., RELIANCE-EQ
    lot_size = Column(Integer, default=1, nullable=True)
    tick_size = Column(Numeric(10, 4), default=0.05, nullable=True)
    exchange_segment = Column(String(32), nullable=True)                # e.g., nse_cm, bse_cm
    listing_status = Column(String(32), default="ACTIVE", nullable=False)  # ACTIVE, SUSPENDED, DELISTED

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint("symbol", "exchange_code", name="uq_instrument_symbol_exchange"),
    )

    market_session = relationship("MarketSession", back_populates="instruments")
    data_source = relationship("DataSource", back_populates="instruments")
    candles = relationship("OHLCVCandle", back_populates="instrument", cascade="all, delete-orphan")
    backfill_statuses = relationship("InstrumentBackfillStatus", back_populates="instrument", cascade="all, delete-orphan")
    realtime_quote = relationship("RealtimeQuote", back_populates="instrument", uselist=False, cascade="all, delete-orphan")
    streaming_subscription = relationship("StreamingSubscription", back_populates="instrument", uselist=False, cascade="all, delete-orphan")
