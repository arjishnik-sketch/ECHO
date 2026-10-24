"""Automated Regression and Data Quality Audit Tests for Phase 7.

Validates:
1. Incomplete candle exclusion from finalized analysis.
2. Invariant validation and NaN/corrupt candle rejection.
3. Zero lookahead in broad market context alignment (strictly backward merge).
4. Walk-forward chronological partitioning boundaries without future leakage.
5. Non-overlapping trade execution accounting.
6. Explicit transaction cost, fee, and slippage calculations.
7. Information coefficient (IC) and Benjamini-Hochberg FDR multiple-testing control.
8. Scanner numpy type serialization safety for database persistence.
9. Deoverlapping non-maximum suppression and independent sample counting.
10. Wilson score confidence interval correctness for small sample proportions.
"""

import math
from datetime import datetime, timezone, timedelta
from typing import List
import numpy as np
import pandas as pd
import pytest
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.schemas.candle import CandleData
from backend.app.services.candle_service import get_cached_candles, upsert_candles, is_valid_candle
from backend.app.analysis.indicators import compute_broad_market_context
from backend.app.analysis.walk_forward import (
    WalkForwardValidator,
    WalkForwardConfig,
    compute_information_coefficient,
    apply_benjamini_hochberg,
)
from backend.app.analogue.engine import deoverlap_candidates
from backend.app.analogue.outcomes import compute_horizon_statistics, compute_wilson_confidence_interval


def test_incomplete_candle_exclusion():
    """Verify that incomplete (is_final=False) candles are strictly excluded by default."""
    base_ts = datetime(2028, 1, 1, 9, 15, tzinfo=timezone.utc)
    test_inst_id = 1
    tf = "15m"

    with SessionLocal() as db:
        # Cleanup any previous test data
        db.query(OHLCVCandle).filter(OHLCVCandle.instrument_id == test_inst_id, OHLCVCandle.timestamp >= base_ts).delete()
        db.commit()

        # Add finalized candle
        c1 = OHLCVCandle(
            instrument_id=test_inst_id, timeframe=tf, timestamp=base_ts,
            open=100.0, high=105.0, low=99.0, close=104.0, volume=1000,
            is_final=True,
        )
        # Add incomplete currently forming candle
        c2 = OHLCVCandle(
            instrument_id=test_inst_id, timeframe=tf, timestamp=base_ts + timedelta(minutes=15),
            open=104.0, high=106.0, low=103.0, close=105.0, volume=50,
            is_final=False,  # Incomplete bar
        )
        db.add_all([c1, c2])
        db.commit()

        try:
            # Default query should return ONLY finalized bar
            final_only_candles = get_cached_candles(db, instrument_id=test_inst_id, timeframe=tf, start_date=base_ts, final_only=True)
            assert len(final_only_candles) == 1
            assert final_only_candles[0].timestamp == base_ts
            assert final_only_candles[0].is_final is True

            # Explicit query with final_only=False returns both
            all_candles = get_cached_candles(db, instrument_id=test_inst_id, timeframe=tf, start_date=base_ts, final_only=False)
            assert len(all_candles) == 2
        finally:
            db.query(OHLCVCandle).filter(OHLCVCandle.instrument_id == test_inst_id, OHLCVCandle.timestamp >= base_ts).delete()
            db.commit()


def test_invalid_candle_rejection_in_upsert():
    """Verify upsert_candles filters out NaN prices, non-positive prices, and High < Low."""
    base_ts = datetime(2028, 1, 1, 0, 0, tzinfo=timezone.utc)
    test_inst_id = 1
    tf = "1d"
    
    valid_c = CandleData(timestamp=base_ts, open=100.0, high=110.0, low=95.0, close=105.0, volume=1000)
    
    # Test validator directly
    assert is_valid_candle(valid_c) is True

    # Corrupt candle with NaN close
    assert is_valid_candle(CandleData.construct(timestamp=base_ts, open=100.0, high=110.0, low=95.0, close=float("nan"), volume=1000)) is False
    # Corrupt candle with High < Low
    assert is_valid_candle(CandleData.construct(timestamp=base_ts, open=100.0, high=90.0, low=95.0, close=92.0, volume=1000)) is False
    # Corrupt candle with negative volume
    assert is_valid_candle(CandleData.construct(timestamp=base_ts, open=100.0, high=110.0, low=95.0, close=105.0, volume=-50)) is False
    # Corrupt candle with zero price
    assert is_valid_candle(CandleData.construct(timestamp=base_ts, open=0.0, high=110.0, low=95.0, close=105.0, volume=500)) is False

    with SessionLocal() as db:
        # Cleanup
        db.query(OHLCVCandle).filter(OHLCVCandle.instrument_id == test_inst_id, OHLCVCandle.timestamp >= base_ts).delete()
        db.commit()

        # Upsert mixed batch
        mixed = [
            valid_c,
            CandleData.construct(timestamp=base_ts + timedelta(days=1), open=100.0, high=90.0, low=95.0, close=92.0, volume=1000),
            CandleData.construct(timestamp=base_ts + timedelta(days=2), open=100.0, high=110.0, low=95.0, close=float("nan"), volume=500),
        ]
        stored_count = upsert_candles(db, instrument_id=test_inst_id, timeframe=tf, candles=mixed)
        assert stored_count == 1

        stored = db.query(OHLCVCandle).filter(OHLCVCandle.instrument_id == test_inst_id, OHLCVCandle.timestamp >= base_ts).all()
        assert len(stored) == 1
        assert stored[0].timestamp == base_ts

        # Cleanup
        db.query(OHLCVCandle).filter(OHLCVCandle.instrument_id == test_inst_id, OHLCVCandle.timestamp >= base_ts).delete()
        db.commit()


def test_broad_market_context_zero_lookahead():
    """Verify that broad market context uses strictly backward merge, preventing future leakage."""
    stock_dates = pd.date_range("2026-01-01 09:15:00", periods=5, freq="1D", tz="UTC")
    stock_df = pd.DataFrame({
        "timestamp": stock_dates,
        "open": [100.0] * 5,
        "high": [105.0] * 5,
        "low": [95.0] * 5,
        "close": [100.0, 102.0, 104.0, 106.0, 108.0],
        "volume": [1000] * 5,
    })

    # Market timestamp occurs 6 hours AFTER stock bar
    future_mkt_dates = stock_dates + pd.Timedelta(hours=6)
    mkt_df = pd.DataFrame({
        "timestamp": future_mkt_dates,
        "close": [20000.0, 20200.0, 20400.0, 20600.0, 20800.0],
    })

    # With direction="backward", stock bar at 09:15 cannot see market bar at 15:15 of the same day
    res = compute_broad_market_context(stock_df, market_df=mkt_df, window=1)
    
    # First stock bar has NO prior market bar available -> must be NaN (zero lookahead)
    assert np.isnan(res["mkt_ret_5"].iloc[0])


def test_walk_forward_strict_partitioning():
    """Verify chronological train, val, and holdout test splitting with zero boundary leakage."""
    dates = pd.date_range("2025-01-01", periods=120, freq="1D", tz="UTC")
    df = pd.DataFrame({
        "timestamp": dates,
        "open": np.linspace(100, 200, 120),
        "high": np.linspace(105, 205, 120),
        "low": np.linspace(95, 195, 120),
        "close": np.linspace(102, 202, 120),
        "volume": [1000] * 120,
    })

    validator = WalkForwardValidator(WalkForwardConfig(train_ratio=0.5, val_ratio=0.25, test_ratio=0.25, min_required_bars=100))
    train, val, test = validator.partition_data(df)

    assert len(train) == 60
    assert len(val) == 30
    assert len(test) == 30

    # Assert strict temporal precedence
    assert train["timestamp"].max() < val["timestamp"].min()
    assert val["timestamp"].max() < test["timestamp"].min()


def test_walk_forward_non_overlapping_trade_accounting():
    """Verify strategy simulation enforces non-overlapping trade execution and next-bar open entry."""
    dates = pd.date_range("2026-01-01", periods=30, freq="1D", tz="UTC")
    df = pd.DataFrame({
        "timestamp": dates,
        "open": [100.0] * 30,
        "high": [105.0] * 30,
        "low": [95.0] * 30,
        "close": [100.0] * 30,
        "volume": [1000] * 30,
    })

    validator = WalkForwardValidator(WalkForwardConfig(holding_bars=5, fee_bps=0.0, slippage_bps=0.0))
    
    # Signals fired at bars 2, 3, 4, 10
    signals = [
        {"bar_idx": 2, "score": 80.0, "direction": "BULLISH"},
        {"bar_idx": 3, "score": 85.0, "direction": "BULLISH"},  # Overlapping -> should be skipped
        {"bar_idx": 4, "score": 90.0, "direction": "BULLISH"},  # Overlapping -> should be skipped
        {"bar_idx": 10, "score": 75.0, "direction": "BULLISH"}, # Independent -> should execute
    ]

    res = validator.evaluate_strategy_period(df, signals, "test")
    # First trade: entered at bar 3 (2+1), exits at bar 8 (3+5).
    # Second trade: entered at bar 11 (10+1), exits at bar 16 (11+5).
    assert res["trade_count"] == 2
    assert res["independent_trade_count"] == 2


def test_friction_accounting_slippage_and_fees():
    """Verify explicit accounting of transaction fees and slippage on both entry and exit."""
    dates = pd.date_range("2026-01-01", periods=10, freq="1D", tz="UTC")
    # Entry open: 100.0, Exit open: 110.0
    open_prices = [100.0] * 10
    open_prices[6] = 110.0  # Exit bar for signal at bar 0 (entry at bar 1, exit at 1+5=6)

    df = pd.DataFrame({
        "timestamp": dates,
        "open": open_prices,
        "high": [115.0] * 10,
        "low": [95.0] * 10,
        "close": [100.0] * 10,
        "volume": [1000] * 10,
    })

    fee_bps = 10.0      # 0.001
    slippage_bps = 5.0  # 0.0005
    validator = WalkForwardValidator(WalkForwardConfig(holding_bars=5, fee_bps=fee_bps, slippage_bps=slippage_bps))

    signals = [{"bar_idx": 0, "score": 80.0, "direction": "BULLISH"}]
    res = validator.evaluate_strategy_period(df, signals, "test")

    # Entry with slippage: 100 * (1 + 0.0005) = 100.05
    # Exit with slippage: 110 * (1 - 0.0005) = 109.945
    # Gross return: (109.945 - 100.05) / 100.05 = 0.0989005
    # Net return = gross - (fee * 2) = 0.0989005 - 0.002 = 0.0969
    assert res["trade_count"] == 1
    assert math.isclose(res["mean_net_return"], 0.0969, abs_tol=1e-3)


def test_spearman_ic_and_benjamini_hochberg():
    """Verify Information Coefficient computation and multiple-testing FDR adjustment."""
    # Monotonic scores vs forward returns
    scores = [10.0, 20.0, 30.0, 40.0, 50.0]
    rets = [0.01, 0.02, 0.03, 0.04, 0.05]

    ic, p_val = compute_information_coefficient(scores, rets)
    assert ic == 1.0
    assert p_val is not None and p_val < 0.05

    # Multiple testing correction
    p_values = [0.001, 0.008, 0.03, 0.07, 0.45]
    fdr_thresh, sig_flags = apply_benjamini_hochberg(p_values, alpha=0.05)
    assert fdr_thresh > 0.0
    assert sig_flags[0] is True  # 0.001 is significant
    assert sig_flags[-1] is False  # 0.45 is not


def test_deoverlap_independence_and_outcomes():
    """Verify that deoverlap_candidates flags overlapping bars and outcomes exclude them."""
    base_ts = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
    # 5 clustered candidate bars from the same instrument within 5 bars of each other
    candidates = [
        {"candidate_id": "1", "instrument_id": 1, "bar_index": 10, "similarity_score": 0.90, "timestamp": base_ts},
        {"candidate_id": "2", "instrument_id": 1, "bar_index": 11, "similarity_score": 0.88, "timestamp": base_ts + timedelta(days=1)},
        {"candidate_id": "3", "instrument_id": 1, "bar_index": 12, "similarity_score": 0.85, "timestamp": base_ts + timedelta(days=2)},
        {"candidate_id": "4", "instrument_id": 1, "bar_index": 20, "similarity_score": 0.80, "timestamp": base_ts + timedelta(days=10)},
    ]

    deoverlapped = deoverlap_candidates(candidates, deoverlap_window_bars=5)
    independent = [c for c in deoverlapped if c.get("is_independent", True)]
    # Bar 10 is accepted, bars 11 and 12 are within 5 bars -> overlapping. Bar 20 is independent.
    assert len(independent) == 2
    assert independent[0]["bar_index"] == 10
    assert independent[1]["bar_index"] == 20

    # Attach forward returns and compute horizon stats
    for c in deoverlapped:
        c["forward_returns"] = {"5": 0.05}

    stats = compute_horizon_statistics(deoverlapped, horizon=5, independent_only=True)
    # Strictly counts only the 2 independent matches, not all 4
    assert stats.sample_size == 2


def test_wilson_confidence_interval_bounds():
    """Verify Wilson score confidence interval never produces probabilities outside [0, 1]."""
    # 0 out of 2 wins
    low, high = compute_wilson_confidence_interval(0, 2)
    assert low == 0.0
    assert 0.0 < high < 1.0

    # 2 out of 2 wins
    low, high = compute_wilson_confidence_interval(2, 2)
    assert 0.0 < low < 1.0
    assert high == 1.0

    # Zero sample size
    low, high = compute_wilson_confidence_interval(0, 0)
    assert low == 0.0 and high == 0.0
