"""Pydantic schemas and data contracts for Historical Analogue Engine."""

from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from pydantic import BaseModel, Field


class FeatureAnalysisResponse(BaseModel):
    """Extracted market state features for an instrument at a specific query timestamp."""

    instrument_id: int
    symbol: str
    exchange_code: str
    timeframe: str
    query_timestamp: datetime = Field(..., description="Timestamp of the query candle (UTC)")
    close_price: float
    features: Dict[str, Optional[float]] = Field(..., description="Scale-invariant normalized feature values")
    feature_methodology: str = Field(
        default="Returns, relative volume, volatility, ATR-normalized motion, candle geometry, and MA ribbon",
        description="Summary of feature engineering methodology",
    )


class AnalogueMatch(BaseModel):
    """Individual historical candidate match with similarity score and forward outcomes."""

    match_id: str
    instrument_id: int
    symbol: str
    exchange_code: str
    window_end_timestamp: datetime = Field(..., description="Candidate window end timestamp in UTC (strictly < query_timestamp)")
    similarity_score: float = Field(..., ge=0.0, le=1.0, description="Normalized similarity metric (1.0 = identical)")
    weighted_distance: float = Field(..., ge=0.0, description="Weighted Euclidean distance across normalized features")
    is_independent: bool = Field(True, description="Whether this candidate survived temporal de-overlapping")
    overlap_cluster_size: int = Field(1, description="Number of adjacent candidate windows grouped into this cluster")
    forward_returns: Dict[str, Optional[float]] = Field(
        default_factory=dict,
        description="Percentage return at forward horizons (e.g., '1': 0.012, '5': -0.005)",
    )
    max_favourable_excursion: Dict[str, Optional[float]] = Field(
        default_factory=dict,
        description="Maximum high reached during forward horizon relative to entry close",
    )
    max_adverse_excursion: Dict[str, Optional[float]] = Field(
        default_factory=dict,
        description="Maximum low reached during forward horizon relative to entry close",
    )


class HorizonStatistics(BaseModel):
    """Empirical distribution statistics for a specific forward horizon."""

    horizon_bars: int = Field(..., description="Lookahead horizon in bars (e.g., 1, 5, 10, 20)")
    sample_size: int = Field(..., description="Number of independent historical observations evaluated")
    mean_return: Optional[float] = Field(None, description="Arithmetic mean of forward percentage returns")
    median_return: Optional[float] = Field(None, description="Median forward percentage return")
    std_return: Optional[float] = Field(None, description="Standard deviation of returns")
    iqr_return: Optional[float] = Field(None, description="Interquartile range (P75 - P25)")
    quantiles: Dict[str, Optional[float]] = Field(
        default_factory=dict,
        description="Return percentiles ('p10', 'p25', 'p50', 'p75', 'p90')",
    )
    positive_outcome_fraction: Optional[float] = Field(
        None,
        description="Fraction of historical instances where forward return > 0 (Descriptive past frequency)",
    )
    positive_outcome_ci_95: Optional[Tuple[float, float]] = Field(
        None,
        description="Wilson score 95% confidence interval for positive fraction",
    )
    mean_return_ci_95: Optional[Tuple[float, float]] = Field(
        None,
        description="Standard error 95% confidence interval for mean return",
    )
    mean_mfe: Optional[float] = Field(None, description="Average Maximum Favourable Excursion")
    mean_mae: Optional[float] = Field(None, description="Average Maximum Adverse Excursion")


class AnalogueSearchResponse(BaseModel):
    """Result of historical analogue retrieval search."""

    query_instrument_id: int
    query_symbol: str
    query_exchange: str
    query_timestamp: datetime
    timeframe: str
    total_candidates_evaluated: int
    raw_matches_count: int
    independent_matches_count: int
    deoverlap_window_bars: int
    similarity_threshold: float
    cross_instrument: bool
    matches: List[AnalogueMatch]
    exclusions_summary: Dict[str, int] = Field(
        default_factory=dict,
        description="Counts of candidates excluded due to overlap, incomplete forward data, or missing features",
    )


class ForecastResponse(BaseModel):
    """Statistical forward outcome distribution derived from historical analogues."""

    query_instrument_id: int
    query_symbol: str
    query_exchange: str
    query_timestamp: datetime
    timeframe: str
    total_analogues_used: int
    independent_samples: int
    similarity_threshold: float
    horizons: Dict[str, HorizonStatistics]
    data_coverage: Dict[str, Any]
    regulatory_disclaimer: str = Field(
        default=(
            "Historical outcome distributions are strictly descriptive summaries of prior market regimes. "
            "A past positive return frequency does NOT constitute a probability of future profit or an execution recommendation."
        ),
        description="Mandatory compliance disclaimer",
    )
