"""Test provider interface, capabilities, and ticker resolution."""

from backend.app.providers.factory import get_data_provider
from backend.app.schemas.provider import DataFreshness


def test_provider_info_and_freshness():
    provider = get_data_provider("yfinance")
    info = provider.get_provider_info()
    
    assert info.provider_id == "yfinance"
    assert info.data_freshness == DataFreshness.DELAYED_15M
    assert "personal research" in info.permitted_usage.lower()
    assert info.capabilities.historical_ohlcv is True
    assert info.capabilities.latest_quote is True
    assert info.quote_delay_minutes == 15
    assert len(info.capabilities.supported_exchanges) >= 4


def test_provider_ticker_resolution():
    provider = get_data_provider("yfinance")
    assert provider._resolve_provider_ticker("RELIANCE", "NSE") == "RELIANCE.NS"
    assert provider._resolve_provider_ticker("TCS", "BSE") == "TCS.BO"
    assert provider._resolve_provider_ticker("AAPL", "NASDAQ") == "AAPL"
    assert provider._resolve_provider_ticker("^NSEI", "NSE") == "^NSEI"
