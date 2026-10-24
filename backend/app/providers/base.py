"""Abstract Base Class for market data providers."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional
from backend.app.schemas.provider import ProviderInfo, ProviderDiagnosticReport
from backend.app.schemas.instrument import InstrumentSearchResult
from backend.app.schemas.candle import CandleData, QuoteData


class BaseMarketDataProvider(ABC):
    """Data provider contract for instrument discovery, historical OHLCV, and quotes."""

    @abstractmethod
    def get_provider_info(self) -> ProviderInfo:
        """Report provider capabilities, freshness, and permitted usage."""
        pass

    @abstractmethod
    def search_instruments(self, query: str, market: Optional[str] = None) -> List[InstrumentSearchResult]:
        """Discover instruments matching symbol or company name."""
        pass

    @abstractmethod
    def get_historical_candles(
        self,
        symbol: str,
        exchange: str,
        timeframe: str = "1d",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 500,
    ) -> List[CandleData]:
        """Retrieve historical OHLCV candlestick records with UTC normalized timestamps."""
        pass

    @abstractmethod
    def get_latest_quote(self, symbol: str, exchange: str) -> Optional[QuoteData]:
        """Fetch latest price quote snapshot with latency/delay annotations."""
        pass

    @abstractmethod
    def check_health(self) -> bool:
        """Check provider reachability and operational status."""
        pass

    @abstractmethod
    def diagnose_connectivity(self) -> ProviderDiagnosticReport:
        """Execute read-only connectivity, authentication, and entitlement diagnostics."""
        pass
