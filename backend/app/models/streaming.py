"""Streaming market data and realtime quotes models."""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    BigInteger,
    String,
    Numeric,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class RealtimeQuote(Base):
    """Latest verified market quote snapshot with provenance and timeliness tracking."""

    __tablename__ = "realtime_quotes"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    instrument_id = Column(
        Integer,
        ForeignKey("instruments.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    symbol = Column(String(32), nullable=False, index=True)
    exchange_code = Column(String(16), nullable=False)
    price = Column(Numeric(18, 4), nullable=False)
    change = Column(Numeric(18, 4), nullable=True)
    percent_change = Column(Numeric(8, 4), nullable=True)
    volume = Column(BigInteger, nullable=True)
    open_price = Column(Numeric(18, 4), nullable=True)
    high_price = Column(Numeric(18, 4), nullable=True)
    low_price = Column(Numeric(18, 4), nullable=True)
    close_price = Column(Numeric(18, 4), nullable=True)
    source_timestamp = Column(DateTime(timezone=True), nullable=True)
    receive_timestamp = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    provider = Column(String(32), nullable=False, default="samco")
    feed_status = Column(String(32), nullable=False, default="REAL_TIME")
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("ix_realtime_quotes_sym_exc", "symbol", "exchange_code"),
    )

    instrument = relationship("Instrument", back_populates="realtime_quote")


class StreamingSubscription(Base):
    """Active streaming subscriptions registered with the market data streaming service."""

    __tablename__ = "streaming_subscriptions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    instrument_id = Column(
        Integer,
        ForeignKey("instruments.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    symbol = Column(String(32), nullable=False, index=True)
    exchange_code = Column(String(16), nullable=False)
    instrument_token = Column(String(64), nullable=True, index=True)
    status = Column(String(32), nullable=False, default="ACTIVE")  # ACTIVE, PAUSED, CANCELLED
    subscribed_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    last_tick_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_streaming_subs_sym_exc", "symbol", "exchange_code"),
    )

    instrument = relationship("Instrument", back_populates="streaming_subscription")
