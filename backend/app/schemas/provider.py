"""Provider schemas and data contracts."""

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class FeedStatus(str, Enum):
    """Explicit data feed timeliness and operational modes."""

    REAL_TIME = "REAL_TIME"
    DELAYED = "DELAYED"
    HISTORICAL = "HISTORICAL"
    STALE = "STALE"
    UNAVAILABLE = "UNAVAILABLE"


class DataFreshness(str, Enum):
    """Categorization of data delivery timeliness (legacy compatibility)."""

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
    realtime_streaming: bool = Field(False, description="Whether WebSocket/realtime streaming is supported")
    scrip_master_download: bool = Field(False, description="Whether bulk symbol master file download is supported")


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
    feed_status: FeedStatus = Field(FeedStatus.DELAYED, description="Verified current operational feed mode")


class ProviderDiagnosticReport(BaseModel):
    """Connectivity, entitlement, and data verification report for a provider."""

    provider_id: str
    name: str
    configured: bool = Field(..., description="Whether provider is selected in settings")
    credentials_present: bool = Field(..., description="Whether required credentials exist in environment")
    authenticated: bool = Field(..., description="Whether credentials passed handshake verification")
    feed_status: FeedStatus = Field(..., description="Verified operational feed status")
    nse_coverage: str = Field(..., description="Documented & verified NSE cash equity capability")
    bse_coverage: str = Field(..., description="Documented & verified BSE cash equity capability")
    auth_prerequisites: str = Field(..., description="Summary of credential prerequisites and token expiry")
    rate_limits: str = Field(..., description="Documented rate limits and throttling policy")
    details: str = Field(..., description="Detailed connectivity and entitlement diagnosis")
    sample_quote: Optional[Dict[str, Any]] = Field(None, description="Probe quote snapshot if authenticated")
    sample_candle: Optional[Dict[str, Any]] = Field(None, description="Probe candle record if authenticated")
    latency_ms: Optional[float] = Field(None, description="Round-trip diagnostic latency in milliseconds")
    error_message: Optional[str] = Field(None, description="Error message if diagnosis failed")


class ProviderQualificationSummary(BaseModel):
    """Comprehensive qualification matrix for Indian market data providers."""

    active_provider: str
    evaluated_at: datetime
    providers: List[ProviderDiagnosticReport]
    recommendation: str
    blockers_for_indexing: List[str]


class ProviderSelectRequest(BaseModel):
    """Request payload to switch data provider."""

    provider: str = Field(..., description="Provider code ('samco', 'yfinance', 'breeze')")


class ActiveProviderStatus(BaseModel):
    """Current active and selected data provider operational state."""

    active_provider: str = Field(..., description="Currently active backend data provider")
    selected_provider: str = Field(..., description="Requested or selected provider")
    name: str = Field(..., description="Provider human-readable name")
    feed_status: FeedStatus = Field(..., description="Actual verified feed status")
    credentials_present: bool = Field(..., description="Whether required credentials exist in environment")
    authenticated: bool = Field(..., description="Whether provider is verified authenticated")
    is_live_capable: bool = Field(..., description="Whether provider can stream live quotes")
    message: str = Field(..., description="Operational status or fallback notice")
    last_evaluated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
