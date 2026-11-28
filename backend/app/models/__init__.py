"""SQLAlchemy models registry."""

from backend.app.db.base import Base
from backend.app.models.data_source import DataSource
from backend.app.models.market import MarketSession
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.models.analogue import AnalogueRun
from backend.app.models.backtest import BacktestRun
from backend.app.models.universe import UniverseImportRun, InstrumentBackfillStatus, UniverseJob
from backend.app.models.streaming import RealtimeQuote, StreamingSubscription
from backend.app.models.scanner import ScannerRun, ScannerResult
from backend.app.models.prediction_ledger import PredictionRecord
from backend.app.models.model_promotion import ModelPromotion, ConsumedArtifact, PromotionAuditEvent

__all__ = [
    "Base",
    "DataSource",
    "MarketSession",
    "Instrument",
    "OHLCVCandle",
    "AnalogueRun",
    "BacktestRun",
    "UniverseImportRun",
    "InstrumentBackfillStatus",
    "UniverseJob",
    "RealtimeQuote",
    "StreamingSubscription",
    "ScannerRun",
    "ScannerResult",
    "PredictionRecord",
    "ModelPromotion",
    "ConsumedArtifact",
    "PromotionAuditEvent",
]
