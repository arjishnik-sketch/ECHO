"""Market analysis and feature engineering package."""

from backend.app.analysis.indicators import (
    validate_ohlcv_dataframe,
    compute_multi_window_returns,
    compute_relative_volume,
    compute_volume_surprise,
    compute_rolling_volatility,
    compute_candle_ratios,
    compute_moving_average_relationships,
    compute_atr,
    compute_atr_normalized_movement,
    compute_intraday_time_of_day_volume,
    compute_broad_market_context,
)
from backend.app.analysis.feature_extractor import (
    extract_features_dataframe,
    get_feature_vector_at_index,
    CORE_FEATURE_NAMES,
    DEFAULT_FEATURE_WEIGHTS,
)

__all__ = [
    "validate_ohlcv_dataframe",
    "compute_multi_window_returns",
    "compute_relative_volume",
    "compute_volume_surprise",
    "compute_rolling_volatility",
    "compute_candle_ratios",
    "compute_moving_average_relationships",
    "compute_atr",
    "compute_atr_normalized_movement",
    "compute_intraday_time_of_day_volume",
    "compute_broad_market_context",
    "extract_features_dataframe",
    "get_feature_vector_at_index",
    "CORE_FEATURE_NAMES",
    "DEFAULT_FEATURE_WEIGHTS",
]
