"""Unified Intelligence Architecture Data Contracts for ECHO Intelligence (Mission 10).

Defines structured schemas for:
- Mode A: Autonomous Market Discovery & Opportunity Ranking
- Mode B: Deep Stock Intelligence & Cross-Layer Evidence Fusion
- Multi-Horizon Probabilistic Target & Scenario Forecasting
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Tuple, Any, Union
from pydantic import BaseModel, Field, ConfigDict


class AnalyticalLayer(str, Enum):
    """Analytical intelligence subsystems."""
    TECHNICAL = "technical"
    NEWS = "news"
    FUNDAMENTAL = "fundamental"
    SECTOR = "sector"
    MACRO = "macro"
    ANALOGUE = "analogue"
    FUSION = "fusion"


class DirectionalStance(str, Enum):
    """Directional bias of an indicator or fused forecast."""
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class VolatilityRegime(str, Enum):
    """Market or stock-specific volatility classification."""
    LOW = "low"
    NORMAL = "normal"
    EXPANDING = "expanding"
    EXTREME = "extreme"


class DiscoveryCategory(str, Enum):
    """Opportunity category in Autonomous Market Discovery."""
    TOP_OPPORTUNITY = "top_opportunity"
    BULLISH_MOMENTUM = "bullish_momentum"
    BEARISH_BREAKDOWN = "bearish_breakdown"
    EMERGING_MOMENTUM = "emerging_momentum"
    UNUSUAL_VOLUME = "unusual_volume"
    SECTOR_LEADERSHIP = "sector_leadership"
    HIGH_RISK_OPPORTUNITY = "high_risk_opportunity"
    FUNDAMENTAL_IMPROVEMENT = "fundamental_improvement"
    CORPORATE_EVENT = "corporate_event"
    DIVERGENCE_CANDIDATE = "divergence_candidate"
    VALUE_COMPRESSION = "value_compression"
    REVERSAL_CANDIDATE = "reversal_candidate"


class IntelligenceEvidence(BaseModel):
    """Standardized atomic evidence unit emitted by any analytical layer."""
    layer: AnalyticalLayer
    direction: DirectionalStance
    score: float = Field(..., description="Normalized score in range [-1.0, 1.0]")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Reliability / sample confidence in [0, 1]")
    weight: float = Field(default=1.0, ge=0.0, description="Relative contribution weight in fusion")
    summary: str = Field(..., description="Concise human-readable evidence summary")
    details: Dict[str, Any] = Field(default_factory=dict, description="Underlying quantitative metrics")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(extra="ignore")


class PriceTargetProbability(BaseModel):
    """Probabilistic assessment for reaching or closing beyond a specific price target."""
    target_price: float
    target_return_pct: float
    touch_probability: float = Field(..., ge=0.0, le=1.0, description="Probability of reaching target at ANY time during horizon (first passage)")
    close_probability: float = Field(..., ge=0.0, le=1.0, description="Probability of closing AT or beyond target at horizon maturity")
    touch_ci_95: Tuple[float, float] = Field(..., description="95% confidence interval for touch probability")
    close_ci_95: Tuple[float, float] = Field(..., description="95% confidence interval for close probability")
    event_type: str = Field(..., description="'UPSIDE' or 'DOWNSIDE'")

    model_config = ConfigDict(extra="ignore")


class MultiHorizonTargetProbabilities(BaseModel):
    """Full probabilistic price distribution for a specified forward horizon."""
    horizon: str = Field(..., description="e.g. '1d', '5d', '10d', '20d', '60d'")
    horizon_days: int
    reference_price: float
    expected_return_pct: float
    expected_volatility_pct: float
    distribution_percentiles: Dict[str, float] = Field(
        ..., description="Implied price levels at P10, P25, P50, P75, P90"
    )
    return_percentiles: Dict[str, float] = Field(
        ..., description="Implied returns at P10, P25, P50, P75, P90"
    )
    target_probabilities: List[PriceTargetProbability] = Field(default_factory=list)
    expected_max_drawdown_pct: float
    expected_max_favourable_pct: float
    calibration_status: str = Field(default="THEORETICAL_MODEL_ESTIMATE")
    calibration_details: str = Field(default="Theoretical model estimate; pending out-of-sample holdout validation.")

    model_config = ConfigDict(extra="ignore")


class ScenarioOutcome(BaseModel):
    """Comprehensive conditional market scenario."""
    scenario_name: str = Field(..., description="'BULL_CASE', 'BASE_CASE', 'BEAR_CASE', 'TAIL_RISK'")
    probability: float = Field(..., ge=0.0, le=1.0)
    target_price_low: float
    target_price_high: float
    expected_return_range_pct: Tuple[float, float]
    expected_horizon: str
    key_catalysts: List[str]
    invalidation_criteria: List[str]
    historical_support: str
    potential_downside_pct: float

    model_config = ConfigDict(extra="ignore")


# -------------------------------------------------------------
# MODE A: Autonomous Market Discovery Schemas
# -------------------------------------------------------------

class ModeADiscoveryOpportunity(BaseModel):
    """A prioritized stock opportunity identified by autonomous market scanning."""
    instrument_id: int
    symbol: str
    exchange: str
    name: str
    sector: Optional[str] = None
    latest_price: float
    data_timestamp: datetime
    data_provenance: str
    directional_bias: DirectionalStance
    primary_horizon: str = "10d"
    expected_attractiveness_score: float = Field(..., ge=0.0, le=100.0, description="Composite risk-adjusted ranking score")
    rank: int = 1
    discovery_category: DiscoveryCategory
    signals: List[str] = Field(default_factory=list, description="Specific triggers fired (e.g. UNUSUAL_VOLUME, 20D_BREAKOUT)")
    
    # Probabilistic summary
    expected_return_pct: float
    downside_risk_pct: float
    touch_probability_target: float
    volatility_regime: VolatilityRegime
    
    # Evidence & Catalysts
    supporting_evidence: List[str] = Field(default_factory=list)
    contradictory_evidence: List[str] = Field(default_factory=list)
    relevant_catalysts: List[str] = Field(default_factory=list)
    analogues_count: int = 0
    top_analogue_similarity: Optional[float] = None
    calibration_status: str = "HISTORICAL_ESTIMATE_UNVALIDATED"

    model_config = ConfigDict(extra="ignore")


class ModeADiscoveryResponse(BaseModel):
    """Discovery dashboard payload containing ranked opportunities and categorical buckets."""
    scan_id: str
    scan_timestamp: datetime
    exchange: str
    total_instruments_scanned: int
    matched_opportunities_count: int
    market_regime: str
    benchmark_status: Dict[str, Any]
    
    # Categorical Buckets
    top_ranked: List[ModeADiscoveryOpportunity] = Field(default_factory=list)
    bullish_candidates: List[ModeADiscoveryOpportunity] = Field(default_factory=list)
    bearish_candidates: List[ModeADiscoveryOpportunity] = Field(default_factory=list)
    emerging_momentum: List[ModeADiscoveryOpportunity] = Field(default_factory=list)
    unusual_volume: List[ModeADiscoveryOpportunity] = Field(default_factory=list)
    sector_opportunities: List[ModeADiscoveryOpportunity] = Field(default_factory=list)
    high_risk_candidates: List[ModeADiscoveryOpportunity] = Field(default_factory=list)
    fundamental_improvement: List[ModeADiscoveryOpportunity] = Field(default_factory=list)
    corporate_event_opportunities: List[ModeADiscoveryOpportunity] = Field(default_factory=list)
    divergence_candidates: List[ModeADiscoveryOpportunity] = Field(default_factory=list)
    
    disclaimer: str = "RESEARCH ONLY. Statistical pattern discovery and probabilistic simulations are not financial trading recommendations."

    model_config = ConfigDict(extra="ignore")


# -------------------------------------------------------------
# MODE B: Deep Stock Intelligence Schemas
# -------------------------------------------------------------

class NewsIntelligenceItem(BaseModel):
    """Structured company announcement or news event."""
    id: str
    source: str
    original_url: Optional[str] = None
    headline: str
    summary: str
    published_at: Optional[datetime] = None
    event_timestamp: Optional[datetime] = None
    sentiment: str = Field(..., description="'POSITIVE', 'NEGATIVE', 'NEUTRAL'")
    sentiment_score: float = Field(..., ge=-1.0, le=1.0)
    event_classification: str = Field(..., description="e.g. 'EARNINGS', 'MANAGEMENT', 'SEBI', 'SECTOR', 'MACRO'")
    potential_impact: str = Field(..., description="'HIGH', 'MEDIUM', 'LOW'")
    expected_impact_horizon: str = Field(..., description="'SHORT_TERM', 'SWING', 'MEDIUM_TERM'")
    source_reliability: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    corroborating_sources: List[str] = Field(default_factory=list)
    contradictory_reporting: Optional[str] = None
    point_in_time_verified: bool = False

    model_config = ConfigDict(extra="ignore")


class FundamentalIntelligence(BaseModel):
    """Comprehensive financial health and valuation profile."""
    symbol: str
    fiscal_period: str
    revenue_cr: Optional[float] = None
    revenue_growth_yoy_pct: Optional[float] = None
    ebitda_cr: Optional[float] = None
    ebitda_margin_pct: Optional[float] = None
    net_profit_cr: Optional[float] = None
    net_profit_margin_pct: Optional[float] = None
    eps_inr: Optional[float] = None
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    industry_pe: Optional[float] = None
    roe_pct: Optional[float] = None
    roce_pct: Optional[float] = None
    debt_to_equity: Optional[float] = None
    free_cash_flow_cr: Optional[float] = None
    promoter_holding_pct: Optional[float] = None
    institutional_holding_pct: Optional[float] = None
    promoter_pledged_pct: Optional[float] = None
    piotroski_f_score: Optional[int] = None
    piotroski_components: Dict[str, Any] = Field(default_factory=dict)
    altman_z_score: Optional[float] = None
    altman_model_used: Optional[str] = None
    altman_zone: Optional[str] = None
    altman_components: Dict[str, Any] = Field(default_factory=dict)
    financial_health_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    health_assessment: str
    valuation_verdict: str
    red_flags: List[str] = Field(default_factory=list)
    strengths: List[str] = Field(default_factory=list)
    quality_status: str = Field(default="VERIFIED")
    provenance: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(extra="ignore")


class SectorIntelligence(BaseModel):
    """Industry and sector context intelligence."""
    sector_name: str
    sector_trend: str
    relative_strength_vs_nifty: float
    sector_leadership_rank: int
    sector_momentum_score: float
    peer_comparisons: List[Dict[str, Any]] = Field(default_factory=list)
    sector_wide_catalysts: List[str] = Field(default_factory=list)
    stock_vs_sector_divergence: str

    model_config = ConfigDict(extra="ignore")


class MacroIntelligence(BaseModel):
    """Broad Indian macroeconomic and benchmark intelligence."""
    nifty50_close: float
    nifty50_change_pct: float
    nifty50_trend_regime: str
    sensex_close: float
    bank_nifty_trend: str
    india_vix: float
    vix_regime: str
    inr_usd_rate: float
    crude_brent_usd: float
    ten_year_gsec_yield: float
    fii_dii_flow_trend: str
    market_breadth_advance_decline: float
    macro_risk_posture: str

    model_config = ConfigDict(extra="ignore")


class ModeBDeepIntelligenceReport(BaseModel):
    """Comprehensive multi-layered stock intelligence investigation."""
    instrument_id: int
    symbol: str
    exchange: str
    name: str
    sector: Optional[str] = None
    as_of: datetime
    reference_price: float
    data_provenance: str
    
    # Fused Verdict
    overall_directional_bias: DirectionalStance
    composite_conviction: float = Field(..., ge=0.0, le=100.0)
    fusion_rationale: str
    layer_contributions: Dict[str, float]
    agreements: List[str]
    contradictions: List[str]
    invalidation_criteria: List[str]
    
    # Probabilistic Predictions by Horizon
    multi_horizon_forecasts: Dict[str, MultiHorizonTargetProbabilities]
    scenarios: List[ScenarioOutcome]
    
    # Layer-by-Layer Subsystem Intelligence
    technical_intelligence: Dict[str, Any]
    news_intelligence: Dict[str, Any]
    fundamental_intelligence: Optional[FundamentalIntelligence] = None
    sector_intelligence: Optional[SectorIntelligence] = None
    macro_intelligence: Optional[MacroIntelligence] = None
    historical_analogue_intelligence: Dict[str, Any]
    
    # Uncertainty & Governance
    data_quality_rating: str
    calibration_status: str
    disclaimer: str = "RESEARCH ONLY. Multilayered analytical intelligence is not financial advice."

    model_config = ConfigDict(extra="ignore")
