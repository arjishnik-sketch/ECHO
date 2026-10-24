"""Provider schemas and data contracts."""

from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class DataFreshness(str, Enum):
    """Categorization of data delivery timeliness."""

    REALTIME = "realtime"
    DELAYED_15M = "delayed_15m"
    END_OF_DAY = "end_of_day"
    HISTORICAL_ONLY = "historical_only"


class ProviderCapabilities(BaseModel):
    """Explicit capabilities supported by a data provider implementation."""

    instrument_discovery: bool = Field(..., description="Whether provider supports searching symbols/tickers")
    historical_ohlcv: bool = Field(..., description="Whether provider provides historical candle retrieval")
    latest_quote: bool = Field(..., description="Whether provider provides latest price quote snapshot")
    intraday_data: bool = Field(..., description="Whether intraday resolutions (< 1d) are supported")
    supported_exchanges: List[str] = Field(default_factory=list, description="Supported market exchanges")


class ProviderInfo(BaseModel):
    """Metadata report for data freshness, licensing, and capabilities."""

    provider_id: str
    name: str
    data_freshness: DataFreshness
    freshness_explanation: str
    permitted_usage: str = Field(
        ...,
        description="Explicit usage boundary (e.g., 'Personal research only; no commercial redistribution')",
    )
    quote_delay_minutes: Optional[int] = Field(None, description="Reported feed latency in minutes")
    capabilities: ProviderCapabilities
