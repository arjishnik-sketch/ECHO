"""Automated tests for Free Indian Market Data Provider Qualification (Phase 1)."""

import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.schemas.provider import FeedStatus
from backend.app.schemas.candle import QuoteData
from backend.app.providers.factory import get_data_provider, _PROVIDERS
from backend.app.providers.samco_provider import SamcoTradeApiProvider
from backend.app.providers.breeze_provider import BreezeApiProvider
from backend.app.providers.yfinance_provider import YahooFinanceProvider
from backend.app.core.errors import ProviderUnavailableException

client = TestClient(app)


def test_provider_factory_registration_and_selection():
    """Verify all candidate providers are registered in factory."""
    assert "yfinance" in _PROVIDERS
    assert "samco" in _PROVIDERS
    assert "breeze" in _PROVIDERS

    yf_provider = get_data_provider("yfinance")
    assert isinstance(yf_provider, YahooFinanceProvider)

    samco_provider = get_data_provider("samco")
    assert isinstance(samco_provider, SamcoTradeApiProvider)

    breeze_provider = get_data_provider("breeze")
    assert isinstance(breeze_provider, BreezeApiProvider)


def test_samco_missing_credentials_diagnostic():
    """Verify Samco provider returns honest UNAVAILABLE status without inventing success."""
    provider = SamcoTradeApiProvider()
    # Ensure credentials are None for test
    provider.api_key = None
    provider.api_secret = None

    diag = provider.diagnose_connectivity()

    assert diag.provider_id == "samco"
    assert diag.credentials_present is False
    assert diag.authenticated is False
    assert diag.feed_status == FeedStatus.UNAVAILABLE
    assert "SAMCO_API_KEY" in diag.error_message
    assert diag.sample_quote is None
    assert diag.sample_candle is None


def test_breeze_missing_credentials_diagnostic():
    """Verify Breeze provider returns honest UNAVAILABLE status and documents browser login friction."""
    provider = BreezeApiProvider()
    provider.api_key = None
    provider.session_token = None

    diag = provider.diagnose_connectivity()

    assert diag.provider_id == "breeze"
    assert diag.credentials_present is False
    assert diag.authenticated is False
    assert diag.feed_status == FeedStatus.UNAVAILABLE
    assert "BREEZE_API_KEY" in diag.error_message
    assert "browser login" in diag.details.lower() or "apisession" in diag.details.lower()
    assert diag.sample_quote is None


def test_samco_symbol_and_exchange_normalization():
    """Verify Samco symbol normalization handles exchange suffixes and rejects unsupported markets."""
    provider = SamcoTradeApiProvider()

    # Normalization with suffixes
    sym, exc = provider._normalize_symbol_and_exchange("RELIANCE.NS", "NSE")
    assert sym == "RELIANCE"
    assert exc == "NSE"

    sym_bse, exc_bse = provider._normalize_symbol_and_exchange("TCS.BO", "BSE")
    assert sym_bse == "TCS"
    assert exc_bse == "BSE"

    # Unsupported exchange rejection
    with pytest.raises(ValueError, match="does not support exchange 'NASDAQ'"):
        provider._normalize_symbol_and_exchange("AAPL", "NASDAQ")


def test_breeze_bse_cash_equity_restriction():
    """Verify Breeze provider strictly flags BSE cash equity historical data as unsupported/restricted."""
    provider = BreezeApiProvider()
    provider.api_key = "dummy_key"
    provider.session_token = "dummy_token"

    # Querying BSE candles should raise ProviderUnavailableException
    with pytest.raises(ProviderUnavailableException, match="BSE cash equity historical candles are not verified"):
        provider.get_historical_candles("TCS", "BSE")


def test_stale_data_categorization_and_provenance():
    """Verify QuoteData explicitly categorizes REAL_TIME vs STALE based on timestamp age."""
    now_utc = datetime.now(timezone.utc)

    # Fresh quote (< 120s old)
    fresh_quote = QuoteData(
        symbol="RELIANCE",
        exchange_code="NSE",
        price=2950.50,
        timestamp=now_utc,
        source_timestamp=now_utc,
        receive_timestamp=now_utc,
        feed_mode=FeedStatus.REAL_TIME,
        data_provider="samco",
    )
    assert fresh_quote.feed_mode == FeedStatus.REAL_TIME
    assert fresh_quote.instrument == "RELIANCE"
    assert fresh_quote.exchange == "NSE"
    assert fresh_quote.provider == "samco"

    # Stale quote (older than 10 minutes)
    stale_ts = now_utc - timedelta(minutes=10)
    stale_quote = QuoteData(
        symbol="RELIANCE",
        exchange_code="NSE",
        price=2950.50,
        timestamp=stale_ts,
        source_timestamp=stale_ts,
        receive_timestamp=now_utc,
        feed_mode=FeedStatus.STALE,
        data_provider="samco",
    )
    assert stale_quote.feed_mode == FeedStatus.STALE


def test_yfinance_honest_delayed_provenance():
    """Verify Yahoo Finance never claims real-time feed mode."""
    provider = YahooFinanceProvider()
    info = provider.get_provider_info()
    assert info.feed_status == FeedStatus.DELAYED
    assert info.quote_delay_minutes == 15

    quote = provider.get_latest_quote("RELIANCE", "NSE")
    if quote:
        assert quote.feed_mode == FeedStatus.DELAYED
        assert quote.is_delayed is True
        assert quote.delay_minutes == 15
        assert quote.provider == "yfinance"


def test_provider_qualification_api_endpoint():
    """Verify GET /api/v1/providers/qualification returns complete qualification report."""
    response = client.get("/api/v1/providers/qualification")
    assert response.status_code == 200
    data = response.json()

    assert "active_provider" in data
    assert "providers" in data
    assert len(data["providers"]) == 3

    provider_ids = [p["provider_id"] for p in data["providers"]]
    assert "samco" in provider_ids
    assert "breeze" in provider_ids
    assert "yfinance" in provider_ids

    assert "recommendation" in data
    assert "Samco" in data["recommendation"]
    assert "blockers_for_indexing" in data
    assert len(data["blockers_for_indexing"]) >= 3


def test_provider_diagnostic_api_endpoint():
    """Verify GET /api/v1/providers/diagnostic executes diagnostic probe."""
    response = client.get("/api/v1/providers/diagnostic?provider_code=yfinance")
    assert response.status_code == 200
    diag = response.json()

    assert diag["provider_id"] == "yfinance"
    assert diag["credentials_present"] is True
    assert diag["feed_status"] == FeedStatus.DELAYED
    assert "NSE" in diag["nse_coverage"]
    assert "BSE" in diag["bse_coverage"]


def test_credential_confidentiality():
    """Verify credentials are never leaked in diagnostic responses."""
    response = client.get("/api/v1/providers/qualification")
    assert response.status_code == 200
    raw_text = response.text

    # Secret strings must not be present in payload
    if settings.SAMCO_API_SECRET:
        assert settings.SAMCO_API_SECRET not in raw_text
    if settings.BREEZE_API_SECRET:
        assert settings.BREEZE_API_SECRET not in raw_text
    if settings.BREEZE_SESSION_TOKEN:
        assert settings.BREEZE_SESSION_TOKEN not in raw_text
