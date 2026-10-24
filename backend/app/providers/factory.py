"""Data provider registry and factory."""

from typing import Dict, Type, Optional
from backend.app.core.config import settings
from backend.app.providers.base import BaseMarketDataProvider
from backend.app.providers.yfinance_provider import YahooFinanceProvider
from backend.app.providers.samco_provider import SamcoTradeApiProvider
from backend.app.providers.breeze_provider import BreezeApiProvider

_PROVIDERS: Dict[str, Type[BaseMarketDataProvider]] = {
    "yfinance": YahooFinanceProvider,
    "samco": SamcoTradeApiProvider,
    "breeze": BreezeApiProvider,
}

_PROVIDER_INSTANCES: Dict[str, BaseMarketDataProvider] = {}


def register_provider(code: str, provider_cls: Type[BaseMarketDataProvider]) -> None:
    """Register a new market data provider class."""
    _PROVIDERS[code.lower()] = provider_cls


def get_data_provider(provider_code: Optional[str] = None) -> BaseMarketDataProvider:
    """Get or initialize market data provider instance based on code or configuration."""
    code = (provider_code or settings.ECHO_DATA_PROVIDER).lower()
    
    if code not in _PROVIDER_INSTANCES:
        if code not in _PROVIDERS:
            raise ValueError(f"Unknown data provider '{code}'. Available: {list(_PROVIDERS.keys())}")
        _PROVIDER_INSTANCES[code] = _PROVIDERS[code]()

    return _PROVIDER_INSTANCES[code]
