"""High-level feature extraction coordinator for ECHO Intelligence."""

import logging
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd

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
from backend.app.core.errors import InsufficientHistoryException

logger = logging.getLogger(__name__)

# Core feature names used in distance calculation
CORE_FEATURE_NAMES = [
    "ret_1",
    "ret_3",
    "ret_5",
    "ret_10",
    "ret_20",
    "rel_volume",
    "volume_surprise",
    "volatility",
    "body_ratio",
    "upper_wick_ratio",
    "lower_wick_ratio",
    "dist_sma20",
    "dist_sma50",
    "sma_ribbon_20_50",
    "atr_norm_range",
    "atr_norm_ret_1",
    "atr_norm_ret_5",
]

DEFAULT_FEATURE_WEIGHTS: Dict[str, float] = {
    # Returns (Trend & Momentum Profile)
    "ret_1": 1.0,
    "ret_3": 1.2,
    "ret_5": 1.5,
    "ret_10": 1.2,
    "ret_20": 1.0,
    # Volume Profile
    "rel_volume": 1.2,
    "volume_surprise": 1.0,
    # Volatility Profile
    "volatility": 1.2,
    # Candle Geometry
    "body_ratio": 1.0,
    "upper_wick_ratio": 1.0,
    "lower_wick_ratio": 1.0,
    # Trend & MA Ribbon
    "dist_sma20": 1.2,
    "dist_sma50": 1.2,
    "sma_ribbon_20_50": 1.0,
    # Volatility Normalized Movement
    "atr_norm_range": 1.0,
    "atr_norm_ret_1": 1.0,
    "atr_norm_ret_5": 1.2,
}


def extract_features_dataframe(
    df: pd.DataFrame,
    market_df: Optional[pd.DataFrame] = None,
    min_bars: int = 50,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Extract full scale-invariant feature matrix from OHLCV candles.
    
    Returns:
        (validated_ohlcv_df, features_df)
    """
    df_clean = validate_ohlcv_dataframe(df, min_bars=min_bars)

    # 1. Multi-window returns
    returns_df = compute_multi_window_returns(df_clean, windows=(1, 3, 5, 10, 20))

    # 2. Volume relative & surprise
    rel_vol = compute_relative_volume(df_clean, window=20)
    vol_surprise = compute_volume_surprise(df_clean, window=20)
    intraday_vol = compute_intraday_time_of_day_volume(df_clean)

    # 3. Rolling volatility
    volatility = compute_rolling_volatility(df_clean, window=20)

    # 4. Candle geometry
    candle_ratios = compute_candle_ratios(df_clean)

    # 5. Moving average relationships
    ma_df = compute_moving_average_relationships(df_clean, windows=(20, 50))

    # 6. ATR and normalized movements
    atr = compute_atr(df_clean, period=14)
    atr_norm = compute_atr_normalized_movement(df_clean, period=14)

    # 7. Optional market context
    mkt_context = compute_broad_market_context(df_clean, market_df=market_df, window=5)

    # Combine into single feature DataFrame
    features = pd.concat(
        [
            df_clean[["timestamp"]],
            returns_df,
            pd.DataFrame({"rel_volume": rel_vol, "volume_surprise": vol_surprise, "intraday_rel_volume": intraday_vol}),
            pd.DataFrame({"volatility": volatility, "atr": atr}),
            candle_ratios,
            ma_df,
            atr_norm,
            mkt_context,
        ],
        axis=1,
    )

    return df_clean, features


def get_feature_vector_at_index(
    features_df: pd.DataFrame,
    index: int,
    feature_names: Optional[List[str]] = None,
) -> Dict[str, float]:
    """Extract a dictionary representation of features at a specific row index.
    
    Omits or preserves NaNs rather than converting to fake 0s.
    """
    names = feature_names or CORE_FEATURE_NAMES
    row = features_df.iloc[index]

    vector: Dict[str, float] = {}
    for name in names:
        if name in row:
            val = row[name]
            vector[name] = float(val) if not pd.isna(val) else None
        else:
            vector[name] = None

    return vector
