"""Pydantic schemas for the versioned deterministic signal engine."""

from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class SignalDirection(str, Enum):
    """Categorical directional assessment."""

    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class EvidenceComponent(BaseModel):
    """Individual evidence block supporting the signal assessment."""

    category: str = Field(..., description="Category: Trend, Momentum, Relative Volume, Volatility Regime, Analogue Evidence")
    score: float = Field(..., ge=-1.0, le=1.0, description="Component score from -1.0 (strongly bearish) to +1.0 (strongly bullish)")
    assessment: str = Field(..., description="Qualitative summary of component findings")
    details: Dict[str, Any] = Field(default_factory=dict, description="Raw feature metrics supporting this component")


class SignalPayload(BaseModel):
    """Explainable deterministic market signal."""

    signal_id: str
    instrument_id: int
    symbol: str
    exchange_code: str
    timeframe: str
    generation_timestamp: datetime = Field(..., description="Signal generation timestamp in UTC")
    direction: SignalDirection
    rule_version: str = Field(default="v1.0.0", description="Version of the deterministic rule engine")
    data_source: str
    data_freshness: str
    rationale: str = Field(..., description="Clear textual explanation of the evidence synthesis")
    evidence_components: List[EvidenceComponent]
    analogue_summary: Optional[Dict[str, Any]] = Field(
        None,
        description="Historical analogue sample size, win rate, and outcome quantiles if available",
    )
    invalidation_conditions: str = Field(..., description="Explicit conditions under which this signal is invalidated")
    expiry_bars: int = Field(default=5, description="Validity duration in bars")
    risk_assumptions: Dict[str, Any] = Field(
        default_factory=dict,
        description="Assumed execution parameters (e.g., fee bps, slippage bps, ATR volatility unit)",
    )


class SignalListResponse(BaseModel):
    """List of signals across instruments."""

    total: int
    items: List[SignalPayload]
