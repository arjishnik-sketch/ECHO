import pytest
from unittest.mock import patch, MagicMock
import pandas as pd
import numpy as np
from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def make_nifty_series(periods: int = 30, end_date: pd.Timestamp = None, base: float = 24000.0) -> pd.DataFrame:
    """Generate strictly deterministic NIFTY series with upward trend."""
    if end_date is None:
        end_date = pd.Timestamp.now().normalize()
    dates = pd.date_range(end=end_date, periods=periods, freq="B")
    prices = base + np.linspace(0, 1000, periods) + 15.0 * np.sin(np.linspace(0, 6.28, periods))
    return pd.DataFrame({"Close": prices}, index=dates)


@patch("yfinance.Ticker")
def test_regime_fresh_nifty_and_fresh_vix(mock_ticker):
    """Scenario 1: Fresh NIFTY and Fresh VIX (both recent within 5 days)."""
    today = pd.Timestamp.now().normalize()
    nifty_df = make_nifty_series(periods=30, end_date=today)
    vix_df = pd.DataFrame({"Close": [13.25]}, index=[today])

    nifty_mock = MagicMock()
    nifty_mock.history.return_value = nifty_df

    vix_mock = MagicMock()
    vix_mock.history.return_value = vix_df
    fast_vix = MagicMock()
    fast_vix.last_price = 13.25
    vix_mock.fast_info = fast_vix

    def side_effect(symbol):
        return vix_mock if "^INDIAVIX" in symbol else nifty_mock

    mock_ticker.side_effect = side_effect

    resp = client.get("/api/v1/market-data/regime")
    assert resp.status_code == 200
    data = resp.json()

    assert data["feed_status"] == "CALCULATED_EMPIRICAL"
    assert data["nifty_freshness_status"] in ["CURRENT_SESSION", "WEEKEND_OR_MARKET_HOLIDAY"]
    assert "STALE" not in data["nifty_freshness_status"]
    assert data["vix_freshness_status"] in ["CURRENT_SESSION", "WEEKEND_OR_MARKET_HOLIDAY"]
    assert "STALE" not in data["vix_freshness_status"]
    assert data["vix_observation_date"] == today.strftime("%Y-%m-%d")
    assert data["vix_calculation_status"] == "AUTHENTICATED_HISTORICAL_FEED"
    assert data["india_vix"] == 13.25


@patch("yfinance.Ticker")
def test_regime_fresh_nifty_and_stale_vix(mock_ticker):
    """Scenario 2: Fresh NIFTY (today) and Stale VIX (15 days ago)."""
    today = pd.Timestamp.now().normalize()
    stale_vix_date = today - pd.Timedelta(days=15)

    nifty_df = make_nifty_series(periods=30, end_date=today)
    vix_df = pd.DataFrame({"Close": [15.50]}, index=[stale_vix_date])

    nifty_mock = MagicMock()
    nifty_mock.history.return_value = nifty_df

    vix_mock = MagicMock()
    vix_mock.history.return_value = vix_df
    fast_vix = MagicMock()
    fast_vix.last_price = 15.50
    vix_mock.fast_info = fast_vix

    def side_effect(symbol):
        return vix_mock if "^INDIAVIX" in symbol else nifty_mock

    mock_ticker.side_effect = side_effect

    resp = client.get("/api/v1/market-data/regime")
    assert resp.status_code == 200
    data = resp.json()

    assert data["feed_status"] == "CALCULATED_EMPIRICAL"
    assert data["nifty_freshness_status"] in ["CURRENT_SESSION", "WEEKEND_OR_MARKET_HOLIDAY"]
    assert "STALE" in data["vix_freshness_status"]
    assert data["vix_observation_date"] == stale_vix_date.strftime("%Y-%m-%d")
    assert data["india_vix"] == 15.50


@patch("yfinance.Ticker")
def test_regime_stale_nifty_and_fresh_vix(mock_ticker):
    """Scenario 3: Stale NIFTY (12 days ago) and Fresh VIX (today)."""
    today = pd.Timestamp.now().normalize()
    stale_nifty_date = today - pd.Timedelta(days=12)

    nifty_df = make_nifty_series(periods=30, end_date=stale_nifty_date)
    vix_df = pd.DataFrame({"Close": [12.80]}, index=[today])

    nifty_mock = MagicMock()
    nifty_mock.history.return_value = nifty_df

    vix_mock = MagicMock()
    vix_mock.history.return_value = vix_df
    fast_vix = MagicMock()
    fast_vix.last_price = 12.80
    vix_mock.fast_info = fast_vix

    def side_effect(symbol):
        return vix_mock if "^INDIAVIX" in symbol else nifty_mock

    mock_ticker.side_effect = side_effect

    resp = client.get("/api/v1/market-data/regime")
    assert resp.status_code == 200
    data = resp.json()

    assert data["feed_status"] == "STALE"
    assert "STALE" in data["nifty_freshness_status"]
    assert data["vix_freshness_status"] in ["CURRENT_SESSION", "WEEKEND_OR_MARKET_HOLIDAY"]
    assert data["vix_observation_date"] == today.strftime("%Y-%m-%d")


@patch("yfinance.Ticker")
def test_regime_missing_nifty(mock_ticker):
    """Scenario 4: Missing NIFTY history (empty DataFrame / exception)."""
    today = pd.Timestamp.now().normalize()
    vix_df = pd.DataFrame({"Close": [14.00]}, index=[today])

    nifty_mock = MagicMock()
    nifty_mock.history.return_value = pd.DataFrame()  # Empty

    vix_mock = MagicMock()
    vix_mock.history.return_value = vix_df
    fast_vix = MagicMock()
    fast_vix.last_price = 14.00
    vix_mock.fast_info = fast_vix

    def side_effect(symbol):
        return vix_mock if "^INDIAVIX" in symbol else nifty_mock

    mock_ticker.side_effect = side_effect

    resp = client.get("/api/v1/market-data/regime")
    assert resp.status_code == 200
    data = resp.json()

    assert data["feed_status"] == "UNAVAILABLE"
    assert data["regime_classification"] == "INSUFFICIENT_OBSERVATIONS"
    assert data["nifty_freshness_status"] == "UNAVAILABLE"
    assert data["nifty_observation_date"] is None


@patch("yfinance.Ticker")
def test_regime_missing_vix(mock_ticker):
    """Scenario 5: Missing VIX history and missing fast_info."""
    today = pd.Timestamp.now().normalize()
    nifty_df = make_nifty_series(periods=30, end_date=today)

    nifty_mock = MagicMock()
    nifty_mock.history.return_value = nifty_df

    vix_mock = MagicMock()
    vix_mock.history.return_value = pd.DataFrame()  # Empty
    fast_vix = MagicMock()
    fast_vix.last_price = None
    vix_mock.fast_info = fast_vix

    def side_effect(symbol):
        return vix_mock if "^INDIAVIX" in symbol else nifty_mock

    mock_ticker.side_effect = side_effect

    resp = client.get("/api/v1/market-data/regime")
    assert resp.status_code == 200
    data = resp.json()

    # NIFTY is calculated, but VIX is marked UNAVAILABLE
    assert data["feed_status"] == "CALCULATED_EMPIRICAL"
    assert data["nifty_freshness_status"] in ["CURRENT_SESSION", "WEEKEND_OR_MARKET_HOLIDAY"]
    assert data["india_vix"] is None
    assert data["vix_feed_status"] == "UNAVAILABLE"
    assert data["vix_freshness_status"] == "UNAVAILABLE"
    assert data["vix_observation_date"] is None


@patch("yfinance.Ticker")
def test_regime_invalid_vix_value(mock_ticker):
    """Scenario 6: Invalid VIX value (e.g. negative or non-finite)."""
    today = pd.Timestamp.now().normalize()
    nifty_df = make_nifty_series(periods=30, end_date=today)

    nifty_mock = MagicMock()
    nifty_mock.history.return_value = nifty_df

    vix_mock = MagicMock()
    # Negative close in historical bars
    vix_mock.history.return_value = pd.DataFrame({"Close": [-5.0]}, index=[today])
    fast_vix = MagicMock()
    fast_vix.last_price = -5.0
    vix_mock.fast_info = fast_vix

    def side_effect(symbol):
        return vix_mock if "^INDIAVIX" in symbol else nifty_mock

    mock_ticker.side_effect = side_effect

    resp = client.get("/api/v1/market-data/regime")
    assert resp.status_code == 200
    data = resp.json()

    # Negative VIX must be rejected and not returned as valid positive volatility
    assert data["india_vix"] is None
    assert data["vix_feed_status"] == "UNAVAILABLE"
