"""Yahoo Finance Data Provider implementation for ECHO Intelligence."""

import logging
import time
from datetime import datetime, timezone, timedelta
from typing import List, Optional
import pandas as pd
import yfinance as yf

from backend.app.providers.base import BaseMarketDataProvider
from backend.app.schemas.provider import (
    ProviderInfo,
    ProviderCapabilities,
    DataFreshness,
    FeedStatus,
    ProviderDiagnosticReport,
)
from backend.app.schemas.instrument import InstrumentSearchResult
from backend.app.schemas.candle import CandleData, QuoteData
from backend.app.core.errors import ProviderUnavailableException, ResourceNotFoundException

logger = logging.getLogger(__name__)


class YahooFinanceProvider(BaseMarketDataProvider):
    """Data provider using Yahoo Finance API via yfinance.
    
    Permitted Usage: Personal research and educational development only.
    Commercial redistribution or automated live execution requires direct exchange licenses.
    """

    TIMEFRAME_MAP = {
        "1m": "1m",
        "5m": "5m",
        "15m": "15m",
        "30m": "30m",
        "1h": "1h",
        "60m": "1h",
        "1d": "1d",
        "1wk": "1wk",
        "1mo": "1mo",
    }

    def get_provider_info(self) -> ProviderInfo:
        return ProviderInfo(
            provider_id="yfinance",
            name="Yahoo Finance (Personal Research)",
            data_freshness=DataFreshness.DELAYED_15M,
            freshness_explanation=(
                "Data is delayed by at least 15 minutes for equities and indices per public exchange "
                "dissemination agreements. End-of-day candles are finalized after daily market settlement. "
                "Never treated as a live or real-time tick stream."
            ),
            permitted_usage="Personal research and analytical prototyping only; no commercial redistribution.",
            quote_delay_minutes=15,
            feed_status=FeedStatus.DELAYED,
            capabilities=ProviderCapabilities(
                instrument_discovery=True,
                historical_ohlcv=True,
                latest_quote=True,
                intraday_data=True,
                supported_exchanges=["NSE", "BSE", "NASDAQ", "NYSE", "AMEX"],
                realtime_streaming=False,
                scrip_master_download=False,
            ),
        )

    def _resolve_provider_ticker(self, symbol: str, exchange: str) -> str:
        symbol = symbol.strip().upper()
        exchange = exchange.strip().upper()

        # If symbol already has suffix or is an index marker (^), return directly
        if symbol.startswith("^") or "." in symbol:
            return symbol

        if exchange == "NSE":
            return f"{symbol}.NS"
        elif exchange == "BSE":
            return f"{symbol}.BO"
        elif exchange in ["NASDAQ", "NYSE", "AMEX", "US"]:
            return symbol
        return symbol

    def search_instruments(self, query: str, market: Optional[str] = None) -> List[InstrumentSearchResult]:
        """Search instruments using Yahoo Finance search endpoint."""
        query = query.strip()
        if not query:
            return []

        results: List[InstrumentSearchResult] = []
        try:
            search_obj = yf.Search(query, max_results=10)
            quotes = getattr(search_obj, "quotes", [])
            for q in quotes:
                ticker = q.get("symbol", "")
                name = q.get("shortname") or q.get("longname") or ticker
                exchange_raw = q.get("exchange", "")
                quote_type = q.get("quoteType", "EQUITY").lower()

                # Deduce exchange code
                exchange_code = "UNKNOWN"
                if ticker.endswith(".NS") or "NSI" in exchange_raw or "NSE" in exchange_raw:
                    exchange_code = "NSE"
                elif ticker.endswith(".BO") or "BOM" in exchange_raw or "BSE" in exchange_raw:
                    exchange_code = "BSE"
                elif exchange_raw in ["NMS", "NGS", "NCM", "NASDAQ"]:
                    exchange_code = "NASDAQ"
                elif exchange_raw in ["NYQ", "NYSE"]:
                    exchange_code = "NYSE"
                else:
                    exchange_code = exchange_raw or "GLOBAL"

                if market and exchange_code.upper() != market.upper():
                    continue

                clean_symbol = ticker.split(".")[0]
                results.append(
                    InstrumentSearchResult(
                        symbol=clean_symbol,
                        exchange_code=exchange_code,
                        provider_ticker=ticker,
                        name=name,
                        asset_type=quote_type,
                        currency="INR" if exchange_code in ["NSE", "BSE"] else "USD",
                        country="India" if exchange_code in ["NSE", "BSE"] else "United States",
                    )
                )
        except Exception as exc:
            logger.warning(f"Yahoo Finance search failed for query '{query}': {exc}")
        return results

    def get_historical_candles(
        self,
        symbol: str,
        exchange: str,
        timeframe: str = "1d",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 500,
    ) -> List[CandleData]:
        """Fetch real historical candles via yfinance."""
        provider_ticker = self._resolve_provider_ticker(symbol, exchange)
        yf_interval = self.TIMEFRAME_MAP.get(timeframe.lower())
        if not yf_interval:
            raise ProviderUnavailableException(
                provider_name="yfinance",
                message=f"Unsupported timeframe '{timeframe}'. Supported: {list(self.TIMEFRAME_MAP.keys())}",
            )

        try:
            ticker = yf.Ticker(provider_ticker)
            
            # Default date window if not supplied
            if not end_date:
                end_date = datetime.now(timezone.utc)
            if not start_date:
                if timeframe in ["1m", "5m", "15m", "30m", "1h", "60m"]:
                    start_date = end_date - timedelta(days=28)
                else:
                    start_date = end_date - timedelta(days=365)

            # yfinance history query
            df: pd.DataFrame = ticker.history(
                interval=yf_interval,
                start=start_date.strftime("%Y-%m-%d"),
                end=(end_date + timedelta(days=1)).strftime("%Y-%m-%d"),
                auto_adjust=False,
            )

            if df is None or df.empty:
                raise ResourceNotFoundException(
                    resource_type="Candles",
                    resource_id=f"{provider_ticker} ({timeframe})",
                )

            candles: List[CandleData] = []
            for idx, row in df.iterrows():
                # Timestamp parsing and UTC normalization
                if isinstance(idx, pd.Timestamp):
                    if idx.tzinfo is None:
                        ts = idx.tz_localize("UTC").to_pydatetime()
                    else:
                        ts = idx.tz_convert("UTC").to_pydatetime()
                else:
                    ts = pd.to_datetime(idx, utc=True).to_pydatetime()

                adj_close = None
                if "Adj Close" in row and not pd.isna(row["Adj Close"]):
                    adj_close = float(row["Adj Close"])

                candles.append(
                    CandleData(
                        timestamp=ts,
                        open=float(row["Open"]),
                        high=float(row["High"]),
                        low=float(row["Low"]),
                        close=float(row["Close"]),
                        volume=int(row["Volume"]) if not pd.isna(row["Volume"]) else 0,
                        adjusted_close=adj_close,
                    )
                )

            # Sort ascending by timestamp and apply limit if requested
            candles.sort(key=lambda c: c.timestamp)
            if limit and len(candles) > limit:
                candles = candles[-limit:]

            return candles

        except ResourceNotFoundException:
            raise
        except Exception as exc:
            logger.error(f"Error fetching historical data for {provider_ticker}: {exc}")
            raise ProviderUnavailableException(
                provider_name="yfinance",
                message=f"Failed to fetch market data for {provider_ticker}: {str(exc)}",
            )

    def get_latest_quote(self, symbol: str, exchange: str) -> Optional[QuoteData]:
        """Fetch latest quote snapshot with explicit delayed metadata."""
        provider_ticker = self._resolve_provider_ticker(symbol, exchange)
        try:
            ticker = yf.Ticker(provider_ticker)
            fast = getattr(ticker, "fast_info", None)
            
            price = None
            prev_close = None
            vol = None
            source_ts: Optional[datetime] = None

            if fast:
                price = getattr(fast, "last_price", None)
                prev_close = getattr(fast, "previous_close", None)
                vol = getattr(fast, "last_volume", None)

            if price is None:
                df = ticker.history(period="2d")
                if not df.empty:
                    price = float(df["Close"].iloc[-1])
                    prev_close = float(df["Close"].iloc[-2]) if len(df) > 1 else price
                    vol = int(df["Volume"].iloc[-1])
                    last_idx = df.index[-1]
                    if isinstance(last_idx, pd.Timestamp):
                        source_ts = (
                            last_idx.tz_localize("UTC").to_pydatetime()
                            if last_idx.tzinfo is None
                            else last_idx.tz_convert("UTC").to_pydatetime()
                        )
                    else:
                        source_ts = pd.to_datetime(last_idx, utc=True).to_pydatetime()

            if price is None:
                return None

            change = (price - prev_close) if prev_close else 0.0
            percent_change = ((change / prev_close) * 100.0) if prev_close else 0.0

            recv_now = datetime.now(timezone.utc)
            return QuoteData(
                symbol=symbol,
                exchange_code=exchange,
                price=round(float(price), 4),
                change=round(float(change), 4),
                percent_change=round(float(percent_change), 4),
                volume=int(vol) if vol else None,
                timestamp=source_ts if source_ts else recv_now,
                is_delayed=True,
                delay_minutes=15,
                data_provider="yfinance",
                provider="yfinance",
                exchange=exchange,
                instrument=symbol,
                source_timestamp=source_ts,
                receive_timestamp=recv_now,
                feed_mode=FeedStatus.DELAYED,
            )
        except Exception as exc:
            logger.warning(f"Failed to retrieve quote for {provider_ticker}: {exc}")
            return None

    def check_health(self) -> bool:
        """Verify reachability using a lightweight ticker metadata ping."""
        try:
            t = yf.Ticker("^NSEI")
            _ = t.fast_info.last_price
            return True
        except Exception:
            try:
                t = yf.Ticker("AAPL")
                _ = t.fast_info.last_price
                return True
            except Exception as exc:
                logger.warning(f"Provider health check failed: {exc}")
                return False

    def diagnose_connectivity(self) -> ProviderDiagnosticReport:
        """Execute read-only diagnostic probe on Yahoo Finance."""
        from backend.app.core.config import settings

        start_time = time.perf_counter()
        probe_quote = None
        error_msg = None
        status = FeedStatus.DELAYED
        authenticated = True

        try:
            probe_quote = self.get_latest_quote("RELIANCE", "NSE")
            if not probe_quote:
                probe_quote = self.get_latest_quote("^NSEI", "NSE")
        except Exception as exc:
            error_msg = str(exc)
            status = FeedStatus.UNAVAILABLE
            authenticated = False

        latency = round((time.perf_counter() - start_time) * 1000.0, 2)

        return ProviderDiagnosticReport(
            provider_id="yfinance",
            name="Yahoo Finance (Personal Research)",
            configured=(settings.ECHO_DATA_PROVIDER == "yfinance"),
            credentials_present=True,
            authenticated=authenticated,
            feed_status=status if authenticated else FeedStatus.UNAVAILABLE,
            nse_coverage="Supported (15m delayed dissemination; NSE equities via .NS, indices via ^)",
            bse_coverage="Supported (15m delayed dissemination; BSE equities via .BO, indices via ^)",
            auth_prerequisites="None (public endpoints; rate-limited by Yahoo TLS fingerprint)",
            rate_limits="~60 requests/minute per client IP before HTTP 429 throttling",
            details=(
                "Operational. Provides multi-exchange historical OHLCV and delayed quotes. "
                "Retained as robust research/fallback provider for Indian & Global equities."
            ),
            sample_quote=probe_quote.model_dump() if probe_quote else None,
            latency_ms=latency,
            error_message=error_msg,
        )
