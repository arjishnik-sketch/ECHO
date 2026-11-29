"""ECHO Intelligence — Mission 13.2 Deterministic Portfolio VaR Unit & Mathematical Test Suite.

Contains 20 deterministic test cases validating:
1. Normal three-instrument portfolio with known return matrix.
2. Missing first instrument handling.
3. Missing middle instrument handling (verifying positional slice bug is eliminated).
4. Missing final instrument handling.
5. Duplicate ticker consolidation.
6. NSE symbol mapping (.NS).
7. BSE symbol mapping (.BO).
8. Unsupported exchange rejection.
9. Invalid confidence level below zero (< 0).
10. Invalid confidence level equal to zero (== 0).
11. Invalid confidence level equal to one (== 1).
12. Invalid confidence level above one (> 1).
13. Zero portfolio value rejection.
14. Negative portfolio value rejection.
15. Negative weight rejection.
16. Missing values in return series (dropna alignment).
17. Date alignment across assets.
18. Lookback slicing shorter than available history.
19. Lookback requested longer than available history.
20. Insufficient historical observations (< 20).
"""

import pytest
import numpy as np
import pandas as pd
from unittest.mock import patch
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.v1.endpoints.market_data import normalize_exchange_ticker

client = TestClient(app)


def test_symbol_mapping_nse():
    """Test 6: NSE symbol mapping appends .NS."""
    assert normalize_exchange_ticker("RELIANCE", "NSE") == "RELIANCE.NS"
    assert normalize_exchange_ticker("RELIANCE.NS", "NSE") == "RELIANCE.NS"


def test_symbol_mapping_bse():
    """Test 7: BSE symbol mapping appends .BO."""
    assert normalize_exchange_ticker("TCS", "BSE") == "TCS.BO"
    assert normalize_exchange_ticker("TCS.BO", "BSE") == "TCS.BO"


def test_symbol_mapping_unsupported():
    """Test 8: Unsupported exchange raises ValueError."""
    with pytest.raises(ValueError, match="Unsupported exchange"):
        normalize_exchange_ticker("RELIANCE", "TOKYO")


def test_confidence_level_below_zero():
    """Test 9: Invalid confidence level below zero is rejected."""
    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 100000.0,
        "confidence_level": -0.05,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 422


def test_confidence_level_equal_zero():
    """Test 10: Invalid confidence level equal to zero is rejected."""
    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 100000.0,
        "confidence_level": 0.0,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 422


def test_confidence_level_equal_one():
    """Test 11: Invalid confidence level equal to one is rejected."""
    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 100000.0,
        "confidence_level": 1.0,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 422


def test_confidence_level_above_one():
    """Test 12: Invalid confidence level above one is rejected."""
    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 100000.0,
        "confidence_level": 1.05,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 422


def test_zero_portfolio_value():
    """Test 13: Zero portfolio value is rejected."""
    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 0.0,
        "confidence_level": 0.95,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 422


def test_negative_portfolio_value():
    """Test 14: Negative portfolio value is rejected."""
    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": -50000.0,
        "confidence_level": 0.95,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 422


def test_negative_position_weight():
    """Test 15: Negative position weight is rejected."""
    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 120.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": -20.0},
        ],
        "portfolio_value": 100000.0,
        "confidence_level": 0.95,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is False
    assert "Negative position weight" in data["message"]


# Deterministic price fixtures for 30 daily sessions across 3 assets
np.random.seed(42)
DATES = pd.date_range("2024-01-01", periods=30, freq="B")
PRICES_A = np.cumprod(1 + np.array([-0.01, 0.02, -0.015, 0.005, -0.02, 0.01] * 5)) * 100
PRICES_B = np.cumprod(1 + np.array([0.015, -0.01, 0.02, -0.025, 0.01, -0.005] * 5)) * 200
PRICES_C = np.cumprod(1 + np.array([-0.005, 0.01, -0.01, 0.015, -0.03, 0.02] * 5)) * 300

MOCK_DF_3 = pd.DataFrame(
    {"RELIANCE.NS": PRICES_A, "TCS.NS": PRICES_B, "HDFCBANK.NS": PRICES_C},
    index=DATES,
)


@patch("yfinance.download")
def test_normal_three_instrument_portfolio(mock_yf):
    """Test 1: Normal 3-instrument portfolio with independently calculated expected VaR."""
    mock_yf.return_value = {"Close": MOCK_DF_3}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 50.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": 30.0},
            {"symbol": "HDFCBANK", "exchange": "NSE", "weight_pct": 20.0},
        ],
        "portfolio_value": 1000000.0,
        "confidence_level": 0.95,
        "lookback_days": 180,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    assert data["sample_size_days"] == 29  # 30 prices -> 29 returns

    # Independent mathematical verification
    returns = MOCK_DF_3.pct_change().dropna()
    weights = [0.5, 0.3, 0.2]
    port_ret = returns.dot(weights)
    expected_var_pct = abs(float(np.percentile(port_ret, 5)))
    expected_var_amt = round(expected_var_pct * 1000000.0, 2)

    assert pytest.approx(data["var_amount"], 0.01) == expected_var_amt
    assert pytest.approx(data["var_percentage"], 0.0001) == expected_var_pct * 100.0
    assert data["asset_weights"] == {"RELIANCE.NS": 0.5, "TCS.NS": 0.3, "HDFCBANK.NS": 0.2}


@patch("yfinance.download")
def test_missing_first_instrument_handled(mock_yf):
    """Test 2: Missing first instrument in return matrix returns clean error."""
    # Dataframe missing RELIANCE.NS
    df_missing_first = MOCK_DF_3[["TCS.NS", "HDFCBANK.NS"]]
    mock_yf.return_value = {"Close": df_missing_first}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 50.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": 30.0},
            {"symbol": "HDFCBANK", "exchange": "NSE", "weight_pct": 20.0},
        ],
        "portfolio_value": 1000000.0,
        "confidence_level": 0.95,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is False
    assert "RELIANCE.NS" in data["message"]


@patch("yfinance.download")
def test_missing_middle_instrument_no_weight_misalignment(mock_yf):
    """Test 3: Missing middle instrument correctly reports missing rather than misaligning weights."""
    # Dataframe missing TCS.NS (the middle instrument)
    df_missing_middle = MOCK_DF_3[["RELIANCE.NS", "HDFCBANK.NS"]]
    mock_yf.return_value = {"Close": df_missing_middle}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 50.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": 30.0},
            {"symbol": "HDFCBANK", "exchange": "NSE", "weight_pct": 20.0},
        ],
        "portfolio_value": 1000000.0,
        "confidence_level": 0.95,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is False
    assert "TCS.NS" in data["message"]


@patch("yfinance.download")
def test_missing_final_instrument_handled(mock_yf):
    """Test 4: Missing final instrument reports missing."""
    df_missing_last = MOCK_DF_3[["RELIANCE.NS", "TCS.NS"]]
    mock_yf.return_value = {"Close": df_missing_last}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 50.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": 30.0},
            {"symbol": "HDFCBANK", "exchange": "NSE", "weight_pct": 20.0},
        ],
        "portfolio_value": 1000000.0,
        "confidence_level": 0.95,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is False
    assert "HDFCBANK.NS" in data["message"]


@patch("yfinance.download")
def test_duplicate_ticker_consolidation(mock_yf):
    """Test 5: Duplicate ticker positions are consolidated into single weight."""
    mock_yf.return_value = {"Close": MOCK_DF_3[["RELIANCE.NS", "TCS.NS"]]}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 40.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": 40.0},
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 20.0},  # Duplicate RELIANCE!
        ],
        "portfolio_value": 1000000.0,
        "confidence_level": 0.95,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    # RELIANCE: 40 + 20 = 60%, TCS: 40% -> Normalized: 0.60 and 0.40
    assert data["asset_weights"]["RELIANCE.NS"] == 0.60
    assert data["asset_weights"]["TCS.NS"] == 0.40


@patch("yfinance.download")
def test_missing_values_in_return_series_dropna(mock_yf):
    """Test 16: Missing NaN values in middle of series are cleanly aligned via dropna."""
    df_with_nans = MOCK_DF_3[["RELIANCE.NS", "TCS.NS"]].copy()
    df_with_nans.iloc[10, 0] = np.nan  # Inject NaN

    mock_yf.return_value = {"Close": df_with_nans}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 50.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": 50.0},
        ],
        "portfolio_value": 500000.0,
        "confidence_level": 0.95,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    assert data["sample_size_days"] < 29  # Dropped NaN sessions


@patch("yfinance.download")
def test_date_alignment_across_assets(mock_yf):
    """Test 17: Date alignment across assets is correctly matched by index."""
    mock_yf.return_value = {"Close": MOCK_DF_3[["RELIANCE.NS", "TCS.NS"]]}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 50.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": 50.0},
        ],
        "portfolio_value": 500000.0,
        "confidence_level": 0.95,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    assert data["first_observation_date"] is not None
    assert data["last_observation_date"] is not None


@patch("yfinance.download")
def test_lookback_slicing_enforced(mock_yf):
    """Test 18: Requested lookback window is actually enforced on sample size."""
    # 50 days of data using deterministic progression
    dates_50 = pd.date_range("2024-01-01", periods=50, freq="B")
    prices_50 = 100.0 + 5.0 * np.sin(np.linspace(0, 3.14, 50)) + np.linspace(0, 10, 50)
    df_50 = pd.DataFrame({"RELIANCE.NS": prices_50}, index=dates_50)
    mock_yf.return_value = {"Close": df_50}

    # Request lookback 30 days (~21 trading sessions)
    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 100000.0,
        "confidence_level": 0.95,
        "lookback_days": 30,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    assert data["requested_lookback_days"] == 30
    assert data["actual_observation_count"] <= 22


@patch("yfinance.download")
def test_insufficient_historical_observations(mock_yf):
    """Test 20: Fewer than 20 sessions returns insufficient data."""
    dates_15 = pd.date_range("2024-01-01", periods=15, freq="B")
    prices_15 = 100.0 + np.linspace(0, 5, 15)
    df_15 = pd.DataFrame({"RELIANCE.NS": prices_15}, index=dates_15)
    mock_yf.return_value = {"Close": df_15}

    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 100000.0,
        "confidence_level": 0.95,
        "lookback_days": 30,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is False
    assert "minimum 20 required" in data["message"]


@patch("yfinance.download")
def test_lookback_longer_than_available(mock_yf):
    """Test 19: Requested lookback longer than available uses all valid available sessions."""
    mock_yf.return_value = {"Close": MOCK_DF_3[["RELIANCE.NS"]]}

    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 100000.0,
        "confidence_level": 0.95,
        "lookback_days": 365,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    assert data["actual_observation_count"] == 29


@patch("yfinance.download")
def test_exact_calendar_boundary_enforcement(mock_yf):
    """Test 21: Exact calendar date boundary cut-off excludes older historical dates."""
    dates_100 = pd.date_range("2024-01-01", periods=100, freq="D")
    prices_100 = 100.0 + np.linspace(0, 20, 100)
    df_100 = pd.DataFrame({"RELIANCE.NS": prices_100}, index=dates_100)
    mock_yf.return_value = {"Close": df_100}

    # Request lookback 30 calendar days
    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 100000.0,
        "confidence_level": 0.95,
        "lookback_days": 30,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    assert data["requested_lookback_days"] == 30
    assert data["calendar_start_date"] is not None
    assert data["calendar_end_date"] is not None
    # 30 calendar days inclusive (T-30 to T = 31 price points, yielding 30 daily returns)
    assert data["actual_observation_count"] == 30


@patch("yfinance.download")
def test_exact_trading_session_boundary_enforcement(mock_yf):
    """Test 22: lookback_trading_sessions selects exact number of trading sessions."""
    dates_60 = pd.date_range("2024-01-01", periods=60, freq="B")
    prices_60 = 100.0 + np.linspace(0, 15, 60)
    df_60 = pd.DataFrame({"RELIANCE.NS": prices_60}, index=dates_60)
    mock_yf.return_value = {"Close": df_60}

    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 100000.0,
        "confidence_level": 0.95,
        "lookback_days": 180,
        "lookback_trading_sessions": 25,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    assert data["actual_observation_count"] == 25
    assert data["sample_size_days"] == 25


@patch("yfinance.download")
def test_missing_observations_accounting_different_calendars(mock_yf):
    """Test 23: Accurate missing observations accounting across assets with different trading calendars."""
    dates = pd.date_range("2024-01-01", periods=35, freq="B")
    df_cal = pd.DataFrame(
        {
            "RELIANCE.NS": 100.0 + np.linspace(0, 10, 35),
            "AAPL": 150.0 + np.linspace(0, 15, 35),
        },
        index=dates,
    )
    # Inject 3 holiday / missing observations for AAPL (US holiday) and 2 for RELIANCE (India holiday)
    df_cal.iloc[5, 1] = np.nan
    df_cal.iloc[12, 1] = np.nan
    df_cal.iloc[20, 1] = np.nan
    df_cal.iloc[7, 0] = np.nan
    df_cal.iloc[18, 0] = np.nan

    mock_yf.return_value = {"Close": df_cal}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 50.0},
            {"symbol": "AAPL", "exchange": "NASDAQ", "weight_pct": 50.0},
        ],
        "portfolio_value": 1000000.0,
        "confidence_level": 0.95,
        "lookback_days": 180,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    # Exactly 5 sessions had NaNs across the two assets
    assert data["missing_observation_count"] == 5
    assert data["actual_observation_count"] == (35 - 5 - 1)  # 29 returns


@patch("yfinance.download")
def test_missing_observations_inside_vs_outside_lookback(mock_yf):
    """Test 24: Missing observations outside the requested lookback window are NOT counted."""
    # 100 calendar days of data
    dates_100 = pd.date_range("2024-01-01", periods=100, freq="D")
    df_100 = pd.DataFrame(
        {
            "RELIANCE.NS": 100.0 + np.linspace(0, 20, 100),
            "TCS.NS": 200.0 + np.linspace(0, 30, 100),
        },
        index=dates_100,
    )
    # 3 missing observations in older dates (OUTSIDE the 30-day lookback window)
    df_100.iloc[10, 0] = np.nan
    df_100.iloc[20, 1] = np.nan
    df_100.iloc[30, 0] = np.nan

    # Exactly 2 missing observations INSIDE the 30-day lookback window (from day 70 to 99)
    df_100.iloc[80, 0] = np.nan
    df_100.iloc[90, 1] = np.nan

    mock_yf.return_value = {"Close": df_100}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 60.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": 40.0},
        ],
        "portfolio_value": 500000.0,
        "confidence_level": 0.95,
        "lookback_days": 30,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    # CRITICAL: missing_observation_count must strictly reflect only the 2 inside the lookback window!
    assert data["missing_observation_count"] == 2
    # 31 calendar points - 2 missing = 29 clean price points => 28 daily returns
    assert data["actual_observation_count"] == 28


@patch("yfinance.download")
def test_var_rejects_positive_and_negative_infinity(mock_yf):
    """Test 25: Non-finite values (+inf, -inf) are treated as invalid observations, not corrupting returns."""
    dates = pd.date_range("2024-01-01", periods=30, freq="D")
    df_inf = pd.DataFrame(
        {"RELIANCE.NS": 100.0 + np.linspace(0, 10, 30)},
        index=dates,
    )
    # Inject +inf and -inf
    df_inf.iloc[10, 0] = float("inf")
    df_inf.iloc[20, 0] = float("-inf")

    mock_yf.return_value = {"Close": df_inf}

    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 100000.0,
        "confidence_level": 0.95,
        "lookback_days": 30,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    # Exactly 2 non-finite sessions counted as missing
    assert data["missing_observation_count"] == 2
    # 30 price points - 2 invalid = 28 clean points => 27 valid returns
    assert data["actual_observation_count"] == 27
    assert data["var_amount"] is not None
    assert np.isfinite(data["var_amount"])


@patch("yfinance.download")
def test_var_multiple_missing_instruments_same_date(mock_yf):
    """Test 26: Multiple missing instruments on the same date count as a single affected session."""
    dates = pd.date_range("2024-01-01", periods=30, freq="D")
    df_multi = pd.DataFrame(
        {
            "RELIANCE.NS": 100.0 + np.linspace(0, 10, 30),
            "TCS.NS": 200.0 + np.linspace(0, 20, 30),
        },
        index=dates,
    )
    # Both missing on day 15
    df_multi.iloc[15, 0] = np.nan
    df_multi.iloc[15, 1] = np.nan

    mock_yf.return_value = {"Close": df_multi}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 50.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": 50.0},
        ],
        "portfolio_value": 100000.0,
        "confidence_level": 0.95,
        "lookback_days": 30,
    }
    resp = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_sufficient_data"] is True
    # Counted as 1 affected session, not 2
    assert data["missing_observation_count"] == 1
    assert data["actual_observation_count"] == 28
