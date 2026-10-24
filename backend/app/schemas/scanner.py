"""Market Scanner and Cross-Market Analogue Pydantic Schemas."""

from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


# --- Scan Conditions Configuration ---

class TrendConditions(BaseModel):
    above_sma20: bool = False
    above_sma50: bool = False
    above_sma200: bool = False
    golden_cross: bool = False         # SMA 50 crossed above SMA 200
    death_cross: bool = False          # SMA 50 crossed below SMA 200
    bullish_alignment: bool = False    # Price > SMA 20 > SMA 50 > SMA 200
    bearish_alignment: bool = False    # Price < SMA 20 < SMA 50 < SMA 200


class MomentumConditions(BaseModel):
    rsi_oversold: Optional[float] = None        # e.g. < 30.0
    rsi_overbought: Optional[float] = None      # e.g. > 70.0
    rsi_bullish_cross_50: bool = False         # Crossed above 50.0
    rsi_bearish_cross_50: bool = False         # Crossed below 50.0
    macd_bullish_cross: bool = False           # MACD line crossed above signal
    macd_bearish_cross: bool = False           # MACD line crossed below signal
    macd_hist_expanding: bool = False          # Histogram expanding in sign direction


class VolumeConditions(BaseModel):
    min_relative_volume: Optional[float] = None   # e.g. >= 1.5x
    max_relative_volume: Optional[float] = None   # e.g. <= 0.5x
    volume_spike_threshold: Optional[float] = None # e.g. >= 2.0x


class VolatilityConditions(BaseModel):
    volatility_expansion: bool = False         # ATR 14 expanding relative to historical 50-bar baseline
    volatility_compression: bool = False       # ATR 14 contracted into squeeze band


class BreakoutConditions(BaseModel):
    breakout_20d_high: bool = False            # Close > 20-period highest high
    breakdown_20d_low: bool = False            # Close < 20-period lowest low
    breakout_50d_high: bool = False            # Close > 50-period highest high
    breakdown_50d_low: bool = False            # Close < 50-period lowest low


class AnalogueScanConditions(BaseModel):
    require_analogues: bool = False            # Search historical analogues
    min_similarity: float = 0.65               # Minimum similarity threshold
    min_matches: int = 3                       # Minimum independent matches
    confluence_direction: Optional[str] = None # "bullish" | "bearish"


class ScannerConditionsPayload(BaseModel):
    """Unified container for all configurable scanner criteria."""
    trend: Optional[TrendConditions] = None
    momentum: Optional[MomentumConditions] = None
    volume: Optional[VolumeConditions] = None
    volatility: Optional[VolatilityConditions] = None
    breakout: Optional[BreakoutConditions] = None
    analogue: Optional[AnalogueScanConditions] = None


# --- Scanner Run Schemas ---

class ScannerRunCreateRequest(BaseModel):
    """Parameters for creating a bounded market scan."""
    exchange: str = Field("ALL", description="Target exchange: NSE, BSE, NASDAQ, NYSE, or ALL")
    timeframe: str = Field("1d", description="Analysis timeframe: 1d (daily default)")
    batch_size: int = Field(25, ge=5, le=100, description="Instruments per processing batch")
    max_instruments: Optional[int] = Field(None, ge=1, le=1000, description="Upper bound on instruments to scan")
    conditions: Optional[ScannerConditionsPayload] = Field(default_factory=ScannerConditionsPayload)
    provider: Optional[str] = Field(None, description="Explicit provider override ('samco', 'yfinance')")


class ScannerRunRead(BaseModel):
    """Status and progress representation of a market scan."""
    id: str
    exchange: str
    timeframe: str
    status: str
    conditions: Dict[str, Any]
    total_instruments: int
    scanned_instruments: int
    matched_instruments: int
    error_count: int
    checkpoint_instrument_id: Optional[int] = None
    cancel_requested: bool
    provider_source: str
    feed_mode: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    created_by: str
    created_at: datetime

    class Config:
        from_attributes = True


class ScannerResultRead(BaseModel):
    """Single instrument scan hit with indicator evidence and ranking."""
    id: int
    run_id: str
    instrument_id: int
    symbol: str
    exchange_code: str
    timeframe: str
    observation_timestamp: datetime
    close_price: float
    change_percent: Optional[float] = None
    matched_conditions: List[str]
    indicator_values: Dict[str, Any]
    composite_score: float
    rank: Optional[int] = None
    analogue_matches_count: int = 0
    analogue_top_similarity: Optional[float] = None
    analogue_forward_expectation: Optional[float] = None
    provider_source: str
    feed_mode: str
    created_at: datetime

    class Config:
        from_attributes = True


class ScannerResultsListResponse(BaseModel):
    """Paginated collection of scan results."""
    total: int
    page: int
    page_size: int
    run_id: str
    results: List[ScannerResultRead]
    ranking_breakdown: Dict[str, int]


class ScannerCoverageReport(BaseModel):
    """Operational coverage breakdown across universe."""
    total_universe: int
    exchanges: Dict[str, int]
    eligible_daily: int
    eligible_intraday: int
    insufficient_history_count: int
    active_provider: str
    feed_status: str
    last_scanned_at: Optional[datetime] = None


# --- Cross-Market Analogue Schemas ---

class CrossMarketMatch(BaseModel):
    """A single analogue match from another instrument in the eligible universe."""
    candidate_id: str
    source_instrument_id: int
    source_symbol: str
    source_exchange: str
    candidate_timestamp: datetime
    similarity_score: float
    is_independent: bool
    subsequent_outcomes: Dict[str, float]      # { "1": 0.012, "5": 0.034, "10": 0.051, "20": 0.078 }


class CrossMarketAnalogueResponse(BaseModel):
    """Results of cross-market historical analogue discovery."""
    target_instrument_id: int
    target_symbol: str
    target_exchange: str
    query_timestamp: datetime
    timeframe: str
    total_candidates_evaluated: int
    qualifying_matches_count: int
    independent_matches_count: int
    matches: List[CrossMarketMatch]
    forecast_summary: Optional[Dict[str, Any]] = None
    provider_source: str
    feed_mode: str
