"""AnalogueRun SQLAlchemy model."""

from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, Integer, String, Boolean, Numeric, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class AnalogueRun(Base):
    """Persisted historical analogue search query and forecast results."""

    __tablename__ = "analogue_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    instrument_id = Column(Integer, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True)
    timeframe = Column(String(16), nullable=False, default="1d")
    query_timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    cross_instrument = Column(Boolean, default=False, nullable=False)
    min_similarity = Column(Numeric(5, 4), nullable=False, default=0.6)
    raw_matches_count = Column(Integer, nullable=False, default=0)
    independent_matches_count = Column(Integer, nullable=False, default=0)
    forecast_data = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    instrument = relationship("Instrument")
