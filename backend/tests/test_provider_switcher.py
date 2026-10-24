"""Automated tests for Market Data Provider Switcher & Routing (Phase 5)."""

import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.schemas.provider import FeedStatus
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.services.candle_service import get_instrument_candles
from backend.app.indicators.engine import LiveIndicatorEngine

client = TestClient(app)


def test_get_active_provider_endpoint():
    """Verify GET /api/v1/providers/active returns authoritative backend state."""
    response = client.get("/api/v1/providers/active")
    assert response.status_code == 200
    data = response.json()

    assert "active_provider" in data
    assert "name" in data
    assert "feed_status" in data
    assert "credentials_present" in data
    assert "authenticated" in data
    assert "last_evaluated_at" in data

    # Yahoo Finance should never be labeled REAL_TIME
    if data["active_provider"] == "yfinance":
        assert data["feed_status"] == "DELAYED"
        assert "Yahoo Finance" in data["name"]


def test_select_provider_yfinance():
    """Verify switching to Yahoo Finance succeeds with honest DELAYED status."""
    response = client.post("/api/v1/providers/select", json={"provider": "yfinance"})
    assert response.status_code == 200
    data = response.json()

    assert data["active_provider"] == "yfinance"
    assert data["feed_status"] == "DELAYED"
    assert settings.ECHO_DATA_PROVIDER == "yfinance"


def test_select_provider_samco_without_credentials():
    """Verify switching to Samco without credentials returns honest UNAVAILABLE status and warning."""
    with patch.object(settings, "SAMCO_API_KEY", None), \
         patch.object(settings, "SAMCO_API_SECRET", None):
        response = client.post("/api/v1/providers/select", json={"provider": "samco"})
        assert response.status_code == 200
        data = response.json()

        assert data["active_provider"] == "samco"
        assert data["feed_status"] == "UNAVAILABLE"
        assert "credentials" in data["message"].lower() and "missing" in data["message"].lower()
        assert settings.ECHO_DATA_PROVIDER == "samco"

    # Reset back to yfinance
    client.post("/api/v1/providers/select", json={"provider": "yfinance"})


def test_select_provider_invalid():
    """Verify selecting an unknown provider returns 400 Bad Request."""
    response = client.post("/api/v1/providers/select", json={"provider": "invalid_feed_xyz"})
    assert response.status_code == 400
    assert "Unknown data provider" in response.json()["detail"]


def test_candle_service_global_fallback():
    """Verify CandleService routes non-NSE/BSE instruments to Yahoo Finance when Samco is requested."""
    with SessionLocal() as db:
        # Find a global instrument (e.g. AAPL on NASDAQ)
        inst = db.query(Instrument).filter(Instrument.exchange_code == "NASDAQ").first()
        if not inst:
            pytest.skip("No NASDAQ instrument found in test database.")

        candles_resp = get_instrument_candles(
            db=db,
            instrument_id=inst.id,
            timeframe="1d",
            limit=10,
            provider_code="samco",
        )

        # Must cleanly route to Yahoo Finance with fallback disclosure
        assert "Yahoo Finance" in candles_resp.metadata.provider_source
        assert "NASDAQ" in candles_resp.metadata.provider_source
        assert candles_resp.metadata.data_freshness in ["delayed_15m", "historical"]


def test_instruments_api_candles_with_provider_param():
    """Verify /instruments/{id}/candles handles ?provider= query param."""
    with SessionLocal() as db:
        inst = db.query(Instrument).first()
        assert inst is not None

        # Request with explicit yfinance provider
        resp_yf = client.get(f"/api/v1/instruments/{inst.id}/candles?timeframe=1d&limit=10&provider=yfinance")
        assert resp_yf.status_code == 200
        data_yf = resp_yf.json()
        assert "Yahoo Finance" in data_yf["metadata"]["provider_source"]

        # Request with explicit samco provider
        resp_samco = client.get(f"/api/v1/instruments/{inst.id}/candles?timeframe=1d&limit=10&provider=samco")
        assert resp_samco.status_code == 200
        data_samco = resp_samco.json()
        assert data_samco["metadata"]["provider_source"] is not None


def test_quote_endpoint_provider_honesty():
    """Verify GET /instruments/{id}/quote respects provider parameter and never fabricates live ticks."""
    with SessionLocal() as db:
        inst = db.query(Instrument).first()
        assert inst is not None

        resp = client.get(f"/api/v1/instruments/{inst.id}/quote?provider=samco")
        assert resp.status_code == 200
        quote = resp.json()

        # If unauthenticated, feed_mode must be UNAVAILABLE or DELAYED, never REAL_TIME without credentials
        assert quote["feed_mode"] in ["UNAVAILABLE", "DELAYED", "HISTORICAL"]


def test_live_indicator_engine_source_provenance():
    """Verify LiveIndicatorEngine discloses candle source and does not claim REAL_TIME on daily bars."""
    with SessionLocal() as db:
        inst = db.query(Instrument).first()
        assert inst is not None

        readout = LiveIndicatorEngine.compute_indicators(db=db, instrument_id=inst.id, timeframe="1d", provider_override="samco")

        assert readout is not None
        assert readout.instrument_id == inst.id
        # Feed status should reflect underlying candle source or unavailability
        assert readout.feed_status in [FeedStatus.HISTORICAL, FeedStatus.DELAYED, FeedStatus.UNAVAILABLE]
        if readout.notes:
            assert "historical" in readout.notes.lower() or "not active" in readout.notes.lower()
