"""BacktestRun SQLAlchemy Model."""

from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class BacktestRun(Base):
    """Historical backtest execution records with equity curves and metrics."""

    __tablename__ = "backtest_runs"

    id = Column(String(64), primary_key=True)
    instrument_id = Column(Integer, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True)
    timeframe = Column(String(16), nullable=False, default="1d")
    initial_capital = Column(Numeric(14, 2), nullable=False)
    total_return = Column(Numeric(8, 4), nullable=False)
    sharpe_ratio = Column(Numeric(8, 4), nullable=False)
    max_drawdown = Column(Numeric(8, 4), nullable=False)
    win_rate = Column(Numeric(8, 4), nullable=False)
    total_trades = Column(Integer, nullable=False, default=0)
    parameters = Column(JSON, nullable=False)
    metrics = Column(JSON, nullable=False)
    equity_curve = Column(JSON, nullable=False)
    trades = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    instrument = relationship("Instrument")
