"""Candlestick and historical market data schemas."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class CandleData(BaseModel):
    """Normalized single OHLCV candlestick with UTC timestamp."""

    timestamp: datetime = Field(..., description="Candle period start timestamp in UTC")
    open: float = Field(..., description="Opening price")
    high: float = Field(..., description="High price")
    low: float = Field(..., description="Low price")
    close: float = Field(..., description="Closing price")
    volume: int = Field(..., description="Trading volume")
    adjusted_close: Optional[float] = Field(None, description="Corporate action adjusted closing price")


class QuoteData(BaseModel):
    """Latest price quote snapshot."""

    symbol: str
    exchange_code: str
    price: float
    change: Optional[float] = None
    percent_change: Optional[float] = None
    volume: Optional[int] = None
    timestamp: datetime
    is_delayed: bool = True
    delay_minutes: int = 15
    data_provider: str


class CandleResponseMetadata(BaseModel):
    """Provenance and data freshness metadata for returned candles."""

    instrument_id: int
    symbol: str
    exchange: str
    timeframe: str
    total_candles: int
    data_freshness: str = Field(..., description="Freshness status (e.g., DELAYED_15M, HISTORICAL_ONLY)")
    is_live_feed: bool = Field(False, description="Explicit indicator whether stream is live")
    freshness_explanation: str = Field(
        ...,
        description="Explanation of data latency, exchange delay, and permitted usage context",
    )
    provider_source: str
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class CandlesResponse(BaseModel):
    """Payload returned by GET /api/v1/instruments/{instrument_id}/candles."""

    metadata: CandleResponseMetadata
    candles: List[CandleData]
