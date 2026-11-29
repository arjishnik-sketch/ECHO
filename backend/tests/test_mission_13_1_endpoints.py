"""Unit and integration tests for genuine market data endpoints.

All tests in this suite run 100% network-independent and deterministic using mocks/fixtures.
Zero reliance on live internet connectivity or third-party uptime.
"""

import pytest
import numpy as np
import pandas as pd
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


# Mock price fixtures for deterministic index quotes
class MockQuote:
    def __init__(self, price=24500.0, change=120.0, percent_change=0.5, volume=1000000):
        self.price = price
        self.change = change
        self.percent_change = percent_change
        self.volume = volume
        self.source_timestamp = pd.Timestamp.now(tz="UTC")


@patch("backend.app.api.v1.endpoints.market_data.get_data_provider")
def test_index_quotes_endpoint(mock_get_provider):
    """Verify /api/v1/market-data/index-quotes returns genuine quotes without static fabrication (Network Independent)."""
    mock_prov = MagicMock()
    mock_prov.get_latest_quote.return_value = MockQuote(price=24150.0, change=85.0, percent_change=0.35)
    mock_get_provider.return_value = mock_prov

    response = client.get("/api/v1/market-data/index-quotes")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 5

    symbols = [item["symbol"] for item in data]
    assert "NIFTY50" in symbols
    assert "SENSEX" in symbols
    assert "BANKNIFTY" in symbols

    for item in data:
        assert "symbol" in item
        assert "feed_status" in item
        assert item["feed_status"] in ["DELAYED_15M", "UNAVAILABLE", "LIVE"]
        if item["price"] is not None:
            assert item["price"] > 0
            assert item["change"] is not None
            assert item["percent_change"] is not None
            assert item["provider"] == "yfinance"


@patch("yfinance.Ticker")
def test_market_regime_endpoint(mock_ticker):
    """Verify /api/v1/market-data/regime returns calculated realized volatility and directional trend (Deterministic & Network Independent)."""
    # Deterministic dates: 30 business days up to today
    today = pd.Timestamp.now().normalize()
    dates_30 = pd.date_range(end=today, periods=30, freq="B")
    # Strictly deterministic upward trending series: SMA10 > SMA20 without uncontrolled randomness
    trend_prices = 20000.0 + np.linspace(0, 2000, 30) + 10.0 * np.sin(np.linspace(0, 3.14159, 30))
    mock_hist = pd.DataFrame({"Close": trend_prices}, index=dates_30)

    # Setup Ticker mocks for NIFTY and VIX
    nifty_instance = MagicMock()
    nifty_instance.history.return_value = mock_hist

    vix_instance = MagicMock()
    vix_hist = pd.DataFrame({"Close": [14.50]}, index=[today])
    vix_instance.history.return_value = vix_hist
    fast_vix = MagicMock()
    fast_vix.last_price = 14.50
    vix_instance.fast_info = fast_vix

    def ticker_side_effect(symbol):
        if "^INDIAVIX" in symbol:
            return vix_instance
        return nifty_instance

    mock_ticker.side_effect = ticker_side_effect

    response = client.get("/api/v1/market-data/regime")
    assert response.status_code == 200
    data = response.json()
    assert "regime_classification" in data
    assert "directional_trend" in data
    assert "sma_10" in data
    assert "sma_20" in data
    assert "calculation_methodology" in data
    assert "lookback_sessions" in data
    assert data["feed_status"] in ["CALCULATED_EMPIRICAL", "UNAVAILABLE", "STALE"]
    assert data["lookback_sessions"] >= 20
    assert data["directional_trend"] in ["BULLISH_EXPANSION", "BEARISH_CONTRACTION", "SIDEWAYS_CONSOLIDATION"]
    assert data["india_vix"] == 14.50
    assert data["vix_feed_status"] == "AVAILABLE"
    assert data["vix_freshness_status"] in ["CURRENT_SESSION", "WEEKEND_OR_MARKET_HOLIDAY"]
    assert data["vix_observation_date"] == today.strftime("%Y-%m-%d")
    assert data["nifty_freshness_status"] in ["CURRENT_SESSION", "WEEKEND_OR_MARKET_HOLIDAY"]


@patch("backend.app.api.v1.endpoints.market_data.get_data_provider")
@patch("urllib.request.urlopen")
def test_providers_telemetry_endpoint(mock_urlopen, mock_get_provider):
    """Verify /api/v1/market-data/providers-telemetry returns decomposed operational status (Network Independent)."""
    mock_prov = MagicMock()
    mock_prov.check_health.return_value = True
    mock_get_provider.return_value = mock_prov

    # Mock responses for urllib calls (TejHQ, Twelve Data, NSE Bhavcopy)
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.read.return_value = b'{"data": [{"date": "2024-01-01", "open": 100, "high": 105, "low": 95, "close": 102, "volume": 1000}], "values": [{"datetime": "2024-01-01", "close": "180"}]}'
    mock_urlopen.return_value.__enter__.return_value = mock_resp

    response = client.get("/api/v1/market-data/providers-telemetry")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 4

    provider_ids = [p["id"] for p in data]
    assert "samco" in provider_ids
    assert "yahoo_finance" in provider_ids
    assert "tejhq" in provider_ids
    assert "twelve_data" in provider_ids

    for p in data:
        assert "reachability_status" in p
        assert "authentication_status" in p
        assert "configuration_status" in p
        assert "licensing_status" in p
        assert p["licensing_status"] == "UNVERIFIED"

    # Verify Samco does not report fake reachability
    samco_telemetry = next(p for p in data if p["id"] == "samco")
    assert samco_telemetry["reachability_status"] in ["NOT_CHECKED", "AUTH_REQUIRED", "UNKNOWN"]
    assert samco_telemetry["data_availability"] == "UNAVAILABLE"


@patch("yfinance.download")
def test_portfolio_var_calculation(mock_yf):
    """Verify /api/v1/market-data/portfolio-var calculates Historical VaR deterministically (Network Independent)."""
    dates_30 = pd.date_range("2024-01-01", periods=30, freq="B")
    mock_df = pd.DataFrame(
        {
            "RELIANCE.NS": [100.0 * (1.005 ** i) for i in range(30)],
            "TCS.NS": [200.0 * (1.002 ** i) for i in range(30)],
        },
        index=dates_30,
    )
    mock_yf.return_value = {"Close": mock_df}

    payload = {
        "positions": [
            {"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 50.0},
            {"symbol": "TCS", "exchange": "NSE", "weight_pct": 50.0},
        ],
        "portfolio_value": 1000000.0,
        "confidence_level": 0.95,
        "lookback_days": 180,
    }
    response = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "has_sufficient_data" in data
    assert data["has_sufficient_data"] is True
    assert data["confidence_level"] == 0.95
    assert data["var_amount"] is not None
    assert data["var_amount"] >= 0
    assert data["sample_size_days"] >= 20
    assert data["missing_observation_count"] == 0
    assert data["calendar_start_date"] is not None
    assert data["calendar_end_date"] is not None


# --- Adversarial Network Failure Resilience Tests ---


@patch("backend.app.api.v1.endpoints.market_data.get_data_provider")
def test_index_quotes_network_failure_resilience(mock_get_provider):
    """Verify index quotes endpoint gracefully returns UNAVAILABLE when provider network fails."""
    mock_prov = MagicMock()
    mock_prov.get_latest_quote.side_effect = ConnectionError("Upstream DNS resolution failed")
    mock_get_provider.return_value = mock_prov

    response = client.get("/api/v1/market-data/index-quotes")
    assert response.status_code == 200
    data = response.json()
    for item in data:
        assert item["price"] is None
        assert item["feed_status"] == "UNAVAILABLE"


@patch("yfinance.Ticker")
def test_market_regime_network_failure_resilience(mock_ticker):
    """Verify regime endpoint returns INSUFFICIENT_OBSERVATIONS when yfinance network fails."""
    mock_instance = MagicMock()
    mock_instance.history.side_effect = TimeoutError("Connection to Yahoo Finance timed out")
    mock_ticker.return_value = mock_instance

    response = client.get("/api/v1/market-data/regime")
    assert response.status_code == 200
    data = response.json()
    assert data["regime_classification"] == "INSUFFICIENT_OBSERVATIONS"
    assert data["feed_status"] == "UNAVAILABLE"
    assert data["realized_volatility_pct"] is None
    assert data["vix_feed_status"] == "UNAVAILABLE"


@patch("yfinance.download")
def test_portfolio_var_network_failure_resilience(mock_yf):
    """Verify portfolio VaR endpoint returns clean insufficient data response when download fails."""
    mock_yf.side_effect = RuntimeError("Simulated remote server 503 Service Unavailable")

    payload = {
        "positions": [{"symbol": "RELIANCE", "exchange": "NSE", "weight_pct": 100.0}],
        "portfolio_value": 500000.0,
        "confidence_level": 0.95,
        "lookback_days": 180,
    }
    response = client.post("/api/v1/market-data/portfolio-var", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["has_sufficient_data"] is False
    assert "Failed to calculate VaR" in data["message"]


@patch("urllib.request.urlopen")
@patch("backend.app.api.v1.endpoints.market_data.get_data_provider")
def test_providers_telemetry_network_failure_resilience(mock_get_provider, mock_urlopen):
    """Verify providers telemetry handles upstream timeouts and connection refusals gracefully."""
    mock_prov = MagicMock()
    mock_prov.check_health.return_value = False
    mock_get_provider.return_value = mock_prov

    mock_urlopen.side_effect = TimeoutError("Simulated socket timeout on telemetry poll")

    response = client.get("/api/v1/market-data/providers-telemetry")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 4
    for p in data:
        # None of the network-failing providers should claim REACHABLE or AVAILABLE
        if p["id"] in ["tejhq", "twelve_data", "nse_bhavcopy", "yahoo_finance"]:
            assert p["data_availability"] == "UNAVAILABLE"
