"""MarketSession SQLAlchemy Model."""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class MarketSession(Base):
    """Supported market / exchange operational parameters and trading session metadata."""

    __tablename__ = "market_sessions"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(16), unique=True, nullable=False, index=True)  # e.g., NSE, BSE, NASDAQ, NYSE
    name = Column(String(128), nullable=False)
    country = Column(String(64), nullable=False)
    timezone = Column(String(64), nullable=False)  # e.g., Asia/Kolkata, America/New_York
    currency = Column(String(8), nullable=False)   # e.g., INR, USD
    open_time = Column(String(8), nullable=False)  # HH:MM (Local) e.g., 09:15
    close_time = Column(String(8), nullable=False) # HH:MM (Local) e.g., 15:30
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    instruments = relationship("Instrument", back_populates="market_session")
