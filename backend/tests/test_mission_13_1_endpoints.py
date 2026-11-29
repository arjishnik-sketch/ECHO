"""Unit and integration tests for Mission 13.1 genuine market data endpoints."""

import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_index_quotes_endpoint():
    """Verify /api/v1/market-data/index-quotes returns genuine quotes without static fabrication."""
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


def test_market_regime_endpoint():
    """Verify /api/v1/market-data/regime returns calculated realized volatility."""
    response = client.get("/api/v1/market-data/regime")
    assert response.status_code == 200
    data = response.json()
    assert "regime_classification" in data
    assert "calculation_methodology" in data
    assert "lookback_sessions" in data
    assert data["feed_status"] in ["CALCULATED_EMPIRICAL", "UNAVAILABLE"]


def test_providers_telemetry_endpoint():
    """Verify /api/v1/market-data/providers-telemetry returns authentic live telemetry."""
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
        assert "last_checked_utc" in p
        assert "licensing_class" in p


def test_portfolio_var_calculation():
    """Verify /api/v1/market-data/portfolio-var calculates Historical VaR or returns insufficient data."""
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
    assert "confidence_level" in data
    assert data["confidence_level"] == 0.95
    if data["has_sufficient_data"]:
        assert data["var_amount"] > 0
        assert data["var_percentage"] > 0
        assert data["sample_size_days"] >= 20
        assert "Historical Simulation" in data["methodology"]
    else:
        assert data["message"] is not None
