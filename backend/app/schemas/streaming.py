"""Streaming market data schemas and contracts."""

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from backend.app.schemas.provider import FeedStatus


class StreamState(str, Enum):
    """Lifecycle operational state of the streaming connection."""

    CONNECTING = "CONNECTING"
    CONNECTED = "CONNECTED"
    DEGRADED = "DEGRADED"
    DISCONNECTED = "DISCONNECTED"
    UNAVAILABLE = "UNAVAILABLE"


class StreamingStatusResponse(BaseModel):
    """Health and status of the market data streaming worker."""

    state: StreamState = Field(..., description="Current connection lifecycle state")
    provider: str = Field(..., description="Active data provider ID (e.g. 'samco')")
    credentials_configured: bool = Field(..., description="Whether API credentials exist in environment")
    active_subscriptions_count: int = Field(0, description="Number of currently subscribed instruments")
    max_subscriptions: int = Field(50, description="Maximum permitted concurrent subscriptions")
    last_heartbeat: Optional[datetime] = Field(None, description="Timestamp of latest ping/pong or event in UTC")
    uptime_seconds: float = Field(0.0, description="Uptime of current streaming session")
    reconnect_attempts: int = Field(0, description="Consecutive reconnection retry attempts")
    message: str = Field(..., description="Diagnostic summary or operational notes")


class SubscriptionRequest(BaseModel):
    """Request payload to subscribe to a bounded batch of instruments."""

    instrument_ids: List[int] = Field(..., min_length=1, max_length=50, description="List of instrument IDs (max 50)")


class SubscriptionResponse(BaseModel):
    """Result of batch subscription request."""

    subscribed: List[int] = Field(default_factory=list, description="IDs of successfully subscribed instruments")
    failed: List[Dict[str, Any]] = Field(default_factory=list, description="List of failed instrument IDs with error reasons")
    total_active: int = Field(..., description="Total active subscriptions after this operation")


class SubscriptionItemRead(BaseModel):
    """Detailed view of an active instrument subscription."""

    instrument_id: int
    symbol: str
    exchange_code: str
    instrument_token: Optional[str] = None
    status: str
    subscribed_at: datetime
    last_tick_at: Optional[datetime] = None


class RealtimeQuoteRead(BaseModel):
    """Latest price quote snapshot with verified provenance and timeliness."""

    instrument_id: int
    symbol: str
    exchange_code: str
    price: float
    change: Optional[float] = None
    percent_change: Optional[float] = None
    volume: Optional[int] = None
    open_price: Optional[float] = None
    high_price: Optional[float] = None
    low_price: Optional[float] = None
    close_price: Optional[float] = None
    source_timestamp: Optional[datetime] = None
    receive_timestamp: datetime
    provider: str
    feed_status: FeedStatus
    latency_ms: Optional[float] = None
    updated_at: datetime


class LiveIndicatorRead(BaseModel):
    """Verified technical indicators computed from actual OHLCV and live ticks."""

    instrument_id: int
    symbol: str
    exchange_code: str
    timeframe: str
    calculation_timestamp: datetime
    source_timestamp: Optional[datetime] = None
    provider: str
    feed_status: FeedStatus

    # Moving Averages
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    sma_200: Optional[float] = None
    ema_12: Optional[float] = None
    ema_26: Optional[float] = None
    ema_50: Optional[float] = None

    # Momentum & Volatility
    rsi_14: Optional[float] = None
    macd_line: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_hist: Optional[float] = None
    atr_14: Optional[float] = None
    relative_volume_20: Optional[float] = None

    # Intraday Only
    vwap: Optional[float] = None

    # Warm-up tracking
    warmup_status: Dict[str, bool] = Field(default_factory=dict)
    notes: Optional[str] = None
