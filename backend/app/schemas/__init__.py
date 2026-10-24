"""Pydantic schemas registry."""

from backend.app.schemas.common import HealthResponse, ErrorDetail, ErrorResponse
from backend.app.schemas.provider import DataFreshness, ProviderCapabilities, ProviderInfo
from backend.app.schemas.market import MarketSessionRead, MarketListResponse
from backend.app.schemas.instrument import (
    InstrumentBase,
    InstrumentCreate,
    InstrumentRead,
    InstrumentSearchResult,
    InstrumentListResponse,
)
from backend.app.schemas.candle import CandleData, QuoteData, CandleResponseMetadata, CandlesResponse

__all__ = [
    "HealthResponse",
    "ErrorDetail",
    "ErrorResponse",
    "DataFreshness",
    "ProviderCapabilities",
    "ProviderInfo",
    "MarketSessionRead",
    "MarketListResponse",
    "InstrumentBase",
    "InstrumentCreate",
    "InstrumentRead",
    "InstrumentSearchResult",
    "InstrumentListResponse",
    "CandleData",
    "QuoteData",
    "CandleResponseMetadata",
    "CandlesResponse",
]
