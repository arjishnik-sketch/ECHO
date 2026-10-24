"""Instrument SQLAlchemy Model."""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint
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
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint("symbol", "exchange_code", name="uq_instrument_symbol_exchange"),
    )

    market_session = relationship("MarketSession", back_populates="instruments")
    data_source = relationship("DataSource", back_populates="instruments")
    candles = relationship("OHLCVCandle", back_populates="instrument", cascade="all, delete-orphan")
