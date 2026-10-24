"""Automated tests for the deterministic Signal Engine."""

from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import pytest

from backend.app.signals.engine import DeterministicSignalEngine
from backend.app.signals.schemas import SignalDirection
from backend.app.analysis.feature_extractor import extract_features_dataframe


def _generate_synthetic_trend(n_bars: int = 80, slope: float = 1.0) -> pd.DataFrame:
    """[SYNTHETIC TEST FIXTURE] Generate deterministic trending OHLCV candles."""
    start_time = datetime(2025, 1, 1, 9, 15, tzinfo=timezone.utc)
    timestamps = [start_time + timedelta(days=i) for i in range(n_bars)]

    # Linear trend + minor oscillation
    x = np.arange(n_bars)
    closes = 100.0 + slope * x * 0.5 + np.sin(x) * 0.5
    opens = closes - slope * 0.2
    highs = closes + 1.0
    lows = opens - 1.0
    volumes = np.full(n_bars, 10000.0)

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": volumes,
    })


def test_signal_bullish_confluence():
    """Verify strong upward trend and momentum generates BULLISH signal."""
    df = _generate_synthetic_trend(n_bars=80, slope=1.5)
    _, feat_df = extract_features_dataframe(df, min_bars=50)

    engine = DeterministicSignalEngine()
    signal = engine.evaluate(
        instrument_id=1,
        symbol="SYNTH_BULL",
        exchange_code="NSE",
        timeframe="1d",
        df=df,
        features_df=feat_df,
    )

    assert signal.direction == SignalDirection.BULLISH
    assert "bullish" in signal.rationale.lower()
    assert "Invalidated if price closes below" in signal.invalidation_conditions
    assert signal.rule_version == "v1.0.0"


def test_signal_bearish_confluence():
    """Verify strong downward trend and momentum generates BEARISH signal."""
    df = _generate_synthetic_trend(n_bars=80, slope=-1.5)
    _, feat_df = extract_features_dataframe(df, min_bars=50)

    engine = DeterministicSignalEngine()
    signal = engine.evaluate(
        instrument_id=1,
        symbol="SYNTH_BEAR",
        exchange_code="NSE",
        timeframe="1d",
        df=df,
        features_df=feat_df,
    )

    assert signal.direction == SignalDirection.BEARISH
    assert "bearish" in signal.rationale.lower()
    assert "Invalidated if price closes above" in signal.invalidation_conditions


def test_signal_conflicting_evidence_returns_neutral():
    """Verify engine returns NEUTRAL when trend and analogue evidence conflict (never forced!)."""
    # Strong upward trend: trend_score > 0.4
    df = _generate_synthetic_trend(n_bars=80, slope=1.5)
    _, feat_df = extract_features_dataframe(df, min_bars=50)

    # Opposing bearish historical analogue forecast (20% win rate)
    opposing_analogue_forecast = {
        "horizons": {
            "5": {
                "sample_size": 10,
                "positive_outcome_fraction": 0.20,
                "median_return": -0.045,
                "positive_outcome_ci_95": [0.05, 0.45],
            }
        }
    }

    engine = DeterministicSignalEngine()
    signal = engine.evaluate(
        instrument_id=1,
        symbol="SYNTH_CONFLICT",
        exchange_code="NSE",
        timeframe="1d",
        df=df,
        features_df=feat_df,
        analogue_forecast=opposing_analogue_forecast,
    )

    # Conflicting trend vs analogue evidence must yield NEUTRAL
    assert signal.direction == SignalDirection.NEUTRAL
    assert "conflicting" in signal.rationale.lower()


def test_signal_insufficient_history_gate():
    """Verify engine yields INSUFFICIENT_EVIDENCE if bars < 50."""
    short_df = _generate_synthetic_trend(n_bars=30)
    engine = DeterministicSignalEngine()
    signal = engine.evaluate(
        instrument_id=1,
        symbol="SHORT_HIST",
        exchange_code="NSE",
        timeframe="1d",
        df=short_df,
        features_df=None,
    )

    assert signal.direction == SignalDirection.INSUFFICIENT_EVIDENCE
    assert "insufficient historical data" in signal.rationale.lower()


def test_signal_api_endpoints(client):
    """Integration test for GET /api/v1/signals and /instruments/{id}/signal."""
    inst_res = client.get("/api/v1/instruments?query=RELIANCE")
    reliance_id = inst_res.json()["items"][0]["id"]

    # 1. Single instrument signal
    res = client.get(f"/api/v1/instruments/{reliance_id}/signal?timeframe=1d")
    assert res.status_code == 200
    data = res.json()
    assert data["instrument_id"] == reliance_id
    assert "direction" in data
    assert "evidence_components" in data
    assert "invalidation_conditions" in data
    assert "rule_version" in data

    # 2. Universe signals
    uni_res = client.get("/api/v1/signals?timeframe=1d")
    assert uni_res.status_code == 200
    uni_data = uni_res.json()
    assert "total" in uni_data
    assert "items" in uni_data
    assert uni_data["total"] > 0
