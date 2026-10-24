"""Automated tests for Feature Engineering indicators and validation.

All fixtures in this file are SYNTHETIC FIXTURES FOR ISOLATED TESTING ONLY.
No synthetic data enters the production market database.
"""

from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import pytest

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
)
from backend.app.core.errors import (
    InsufficientHistoryException,
    InvalidCandleDataException,
)


def _generate_synthetic_candles(
    n_bars: int = 100,
    base_price: float = 100.0,
    vol_scale: float = 10000.0,
    price_multiplier: float = 1.0,
) -> pd.DataFrame:
    """[SYNTHETIC TEST FIXTURE] Generate deterministic OHLCV candles."""
    start_time = datetime(2025, 1, 1, 9, 15, tzinfo=timezone.utc)
    timestamps = [start_time + timedelta(days=i) for i in range(n_bars)]

    # Deterministic sinusoidal price series
    x = np.linspace(0, 4 * np.pi, n_bars)
    trend = 1.0 + 0.05 * np.sin(x)
    closes = base_price * price_multiplier * trend
    opens = np.roll(closes, 1)
    opens[0] = closes[0]

    highs = np.maximum(opens, closes) * 1.01
    lows = np.minimum(opens, closes) * 0.99
    volumes = vol_scale * (1.0 + 0.2 * np.cos(x))

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": volumes,
    })


def test_scale_invariance_of_percentage_returns():
    """Verify returns are identical for identical percentage moves regardless of nominal price scale.
    
    [SYNTHETIC TEST FIXTURE]
    """
    # Asset A: $100 price level (US Equities scale)
    df_a = _generate_synthetic_candles(n_bars=60, base_price=100.0)
    # Asset B: ₹3500 price level (Indian Equities scale)
    df_b = _generate_synthetic_candles(n_bars=60, base_price=3500.0)

    ret_a = compute_multi_window_returns(df_a, windows=(1, 3, 5, 10, 20))
    ret_b = compute_multi_window_returns(df_b, windows=(1, 3, 5, 10, 20))

    for col in ret_a.columns:
        valid = ~ret_a[col].isna()
        np.testing.assert_allclose(
            ret_a.loc[valid, col].values,
            ret_b.loc[valid, col].values,
            rtol=1e-5,
            err_msg=f"Scale invariance failure on {col}",
        )


def test_scale_normalized_volume_comparisons():
    """Verify volume metrics are comparable across small-cap and mega-cap share counts.
    
    [SYNTHETIC TEST FIXTURE]
    """
    df_small = _generate_synthetic_candles(n_bars=60, vol_scale=5000.0)
    df_large = _generate_synthetic_candles(n_bars=60, vol_scale=50000000.0)

    rel_vol_small = compute_relative_volume(df_small, window=20)
    rel_vol_large = compute_relative_volume(df_large, window=20)

    valid = ~rel_vol_small.isna()
    np.testing.assert_allclose(
        rel_vol_small[valid].values,
        rel_vol_large[valid].values,
        rtol=1e-5,
        err_msg="Relative volume scale invariance failed",
    )

    surprise_small = compute_volume_surprise(df_small, window=20)
    surprise_large = compute_volume_surprise(df_large, window=20)

    valid_s = ~surprise_small.isna()
    np.testing.assert_allclose(
        surprise_small[valid_s].values,
        surprise_large[valid_s].values,
        rtol=1e-5,
        err_msg="Volume surprise scale invariance failed",
    )


def test_missing_and_zero_valued_inputs():
    """Verify zero volume and zero range candles are handled gracefully without silent false zeroes.
    
    [SYNTHETIC TEST FIXTURE]
    """
    df = _generate_synthetic_candles(n_bars=30)
    # Set volume to zero for multiple bars
    df.loc[10:15, "volume"] = 0

    rel_vol = compute_relative_volume(df, window=5)
    # When volume is zero, relative volume is zero (not missing baseline)
    assert rel_vol.iloc[11] == 0.0

    # Candle geometry with flat high == low
    df.loc[5, "open"] = 100.0
    df.loc[5, "high"] = 100.0
    df.loc[5, "low"] = 100.0
    df.loc[5, "close"] = 100.0

    ratios = compute_candle_ratios(df)
    # Flat candle has zero body ratio and zero wicks, not NaN or ZeroDivisionError
    assert ratios.loc[5, "body_ratio"] == 0.0
    assert ratios.loc[5, "upper_wick_ratio"] == 0.0
    assert ratios.loc[5, "lower_wick_ratio"] == 0.0


def test_insufficient_historical_data_exception():
    """Verify InsufficientHistoryException is raised when bars < required.
    
    [SYNTHETIC TEST FIXTURE]
    """
    short_df = _generate_synthetic_candles(n_bars=25)
    with pytest.raises(InsufficientHistoryException) as excinfo:
        validate_ohlcv_dataframe(short_df, min_bars=50)

    assert excinfo.value.status_code == 422
    assert "Insufficient historical data" in excinfo.value.message


def test_invalid_candle_data_detection():
    """Verify InvalidCandleDataException on invalid high < low or negative prices.
    
    [SYNTHETIC TEST FIXTURE]
    """
    df = _generate_synthetic_candles(n_bars=30)
    # Corrupt a bar: high < low
    df.loc[10, "high"] = 50.0
    df.loc[10, "low"] = 100.0

    with pytest.raises(InvalidCandleDataException) as excinfo:
        validate_ohlcv_dataframe(df)

    assert "High < Low" in excinfo.value.message


def test_timestamp_ordering_validation():
    """Verify timestamp sorting enforces ascending order.
    
    [SYNTHETIC TEST FIXTURE]
    """
    df = _generate_synthetic_candles(n_bars=30)
    # Shuffle order
    shuffled = df.sample(frac=1.0, random_state=42).reset_index(drop=True)
    assert not shuffled["timestamp"].is_monotonic_increasing

    validated = validate_ohlcv_dataframe(shuffled, min_bars=30)
    assert validated["timestamp"].is_monotonic_increasing


def test_atr_normalized_movement_scale_invariance():
    """Verify ATR-normalized price movements normalize volatility differences.
    
    [SYNTHETIC TEST FIXTURE]
    """
    df_a = _generate_synthetic_candles(n_bars=60, base_price=100.0)
    df_b = _generate_synthetic_candles(n_bars=60, base_price=1000.0)

    atr_norm_a = compute_atr_normalized_movement(df_a, period=14)
    atr_norm_b = compute_atr_normalized_movement(df_b, period=14)

    valid = ~atr_norm_a["atr_norm_range"].isna()
    np.testing.assert_allclose(
        atr_norm_a.loc[valid, "atr_norm_range"].values,
        atr_norm_b.loc[valid, "atr_norm_range"].values,
        rtol=1e-4,
    )
