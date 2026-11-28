"""Unit and numerical tests for Multi-Timeframe Intelligence and Volume Profile (WP1)."""

import pytest
import numpy as np
import pandas as pd
from datetime import datetime, timedelta, timezone

from backend.app.indicators.multi_timeframe import (
    resample_to_weekly,
    compute_weekly_indicators,
    compute_volume_profile,
    evaluate_multi_timeframe_alignment,
)


def _create_controlled_daily_dataframe(num_days: int = 100, base_price: float = 100.0) -> pd.DataFrame:
    """Generate controlled daily OHLCV series."""
    start_date = datetime(2025, 1, 1, tzinfo=timezone.utc)
    dates = [start_date + timedelta(days=i) for i in range(num_days)]
    
    # Deterministic sinusoidal price path
    t = np.linspace(0, 4 * np.pi, num_days)
    close = base_price + 10.0 * np.sin(t)
    high = close + 1.5
    low = close - 1.5
    open_p = close - 0.5
    volume = np.full(num_days, 50000.0)

    return pd.DataFrame({
        "timestamp": dates,
        "open": open_p,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


def test_weekly_resampling():
    """Verify weekly candle aggregation preserves OHLCV mathematical invariants."""
    df = _create_controlled_daily_dataframe(num_days=70)
    weekly = resample_to_weekly(df)

    assert not weekly.empty
    assert len(weekly) >= 9
    assert set(weekly.columns) == {"timestamp", "open", "high", "low", "close", "volume"}

    # High must be >= Open, Close, Low for each weekly bar
    for _, row in weekly.iterrows():
        assert row["high"] >= row["low"]
        assert row["high"] >= row["open"]
        assert row["high"] >= row["close"]
        assert row["low"] <= row["open"]
        assert row["low"] <= row["close"]
        assert row["volume"] > 0


def test_weekly_indicators():
    """Verify weekly technical indicators calculate without errors on adequate weekly history."""
    df = _create_controlled_daily_dataframe(num_days=250)
    weekly = resample_to_weekly(df)
    indicators = compute_weekly_indicators(weekly)

    assert indicators["status"] == "VALID"
    assert indicators["weekly_bars"] >= 35
    assert indicators["rsi14"] is not None
    assert indicators["macd_line"] is not None
    assert indicators["sma10"] is not None
    assert indicators["weekly_trend"] in ["BULLISH", "BEARISH", "NEUTRAL"]


def test_volume_profile_numerical_accuracy():
    """Controlled numerical test: inject concentrated volume at 100 to verify POC and Value Area."""
    num_days = 60
    dates = [datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(days=i) for i in range(num_days)]
    
    # 40 days at 100 with massive volume (100,000)
    # 10 days at 80 with low volume (5,000)
    # 10 days at 120 with low volume (5,000)
    prices = [100.0] * 40 + [80.0] * 10 + [120.0] * 10
    vols = [100000.0] * 40 + [5000.0] * 10 + [5000.0] * 10

    df = pd.DataFrame({
        "timestamp": dates,
        "open": [p - 0.5 for p in prices],
        "high": [p + 1.0 for p in prices],
        "low": [p - 1.0 for p in prices],
        "close": prices,
        "volume": vols,
    })

    vp = compute_volume_profile(df, lookback_bars=60, num_bins=40, value_area_pct=0.70)

    assert vp["status"] == "VALID"
    # POC must be at or very close to 100.0
    assert abs(vp["poc_price"] - 100.0) <= 2.0
    # VAL must be <= POC and VAH must be >= POC
    assert vp["val_price"] <= vp["poc_price"]
    assert vp["vah_price"] >= vp["poc_price"]
    # Value area must contain at least ~70% of total volume
    assert vp["value_area_volume_pct"] >= 65.0
    # High volume node should be identified near 100
    assert len(vp["high_volume_nodes"]) > 0


def test_multi_timeframe_alignment_and_contradiction():
    """Verify alignment classification and contradiction identification."""
    df = _create_controlled_daily_dataframe(num_days=100)
    res = evaluate_multi_timeframe_alignment(df)

    assert res["alignment_status"] in [
        "FULL_BULLISH",
        "FULL_BEARISH",
        "PARTIAL_BULLISH",
        "PARTIAL_BEARISH",
        "CONTRADICTORY",
        "NEUTRAL",
    ]
    assert 0.0 <= res["conviction_modifier"] <= 1.0
    assert isinstance(res["contradictions"], list)
    assert isinstance(res["agreements"], list)
    assert res["volume_profile"]["status"] == "VALID"
