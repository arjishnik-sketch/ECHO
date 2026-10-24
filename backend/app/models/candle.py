"""OHLCVCandle SQLAlchemy Model."""

from datetime import datetime, timezone
from sqlalchemy import Column, BigInteger, Integer, String, Numeric, Boolean, DateTime, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class OHLCVCandle(Base):
    """Historical and intraday OHLCV candlestick records with UTC timestamps."""

    __tablename__ = "ohlcv_candles"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    instrument_id = Column(Integer, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True)
    timeframe = Column(String(16), nullable=False, index=True)  # e.g., '1d', '1h', '15m'
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)  # Normalized to UTC
    open = Column(Numeric(18, 4), nullable=False)
    high = Column(Numeric(18, 4), nullable=False)
    low = Column(Numeric(18, 4), nullable=False)
    close = Column(Numeric(18, 4), nullable=False)
    volume = Column(BigInteger, nullable=False, default=0)
    adjusted_close = Column(Numeric(18, 4), nullable=True)
    is_final = Column(Boolean, default=True, nullable=False)
    source_type = Column(String(32), default="HISTORICAL", nullable=False)  # 'HISTORICAL', 'DELAYED', 'LIVE_AGGREGATED'
    exchange_timezone = Column(String(64), nullable=True)  # e.g., 'Asia/Kolkata', 'America/New_York'
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint("instrument_id", "timeframe", "timestamp", name="uq_candle_inst_tf_ts"),
        Index("ix_candles_inst_tf_ts_desc", "instrument_id", "timeframe", timestamp.desc()),
    )

    instrument = relationship("Instrument", back_populates="candles")
