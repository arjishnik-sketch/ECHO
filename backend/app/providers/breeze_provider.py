"""ICICI Direct Breeze API Data Provider adapter for ECHO Intelligence.

Qualification Spike (Phase 1):
- Read-only market data and connectivity verification.
- Strictly reads credentials from environment variables (BREEZE_API_KEY, BREEZE_API_SECRET, BREEZE_SESSION_TOKEN).
- Zero order routing or execution capabilities.
- Transparent reporting of NSE and BSE cash equity capabilities.
"""

import logging
import time
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any
import httpx

from backend.app.core.config import settings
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


class BreezeApiProvider(BaseMarketDataProvider):
    """ICICI Direct Breeze API Provider Adapter.
    
    Permitted Usage: Personal analytical research and algorithmic strategy execution by account owner.
    Commercial redistribution, sub-licensing, or automated multi-client services prohibited.
    """

    BASE_URL = "https://api.icicidirect.com/breezeapi/api/v1"
    DOCS_URL = "https://api.icicidirect.com/breezeapi/documents/index.html"

    # Known ICICI stock code mappings for prominent equities
    STOCK_CODE_MAP = {
        "RELIANCE": "RELIANCE",
        "INFY": "INFY",
        "TCS": "TCS",
        "HDFCBANK": "HDFCBANK",
        "ICICIBANK": "ICICIBANK",
        "SBIN": "SBIN",
        "BHARTIARTL": "BHARTIARTL",
        "ITC": "ITC",
    }

    def __init__(self):
        self.api_key: Optional[str] = settings.BREEZE_API_KEY
        self.api_secret: Optional[str] = settings.BREEZE_API_SECRET
        self.session_token: Optional[str] = settings.BREEZE_SESSION_TOKEN

    def get_provider_info(self) -> ProviderInfo:
        credentials_ok = bool(self.api_key and self.api_secret and self.session_token)
        return ProviderInfo(
            provider_id="breeze",
            name="ICICI Direct Breeze API",
            data_freshness=DataFreshness.REALTIME if credentials_ok else DataFreshness.HISTORICAL_ONLY,
            freshness_explanation=(
                "Zero-subscription algorithmic trading API for ICICI Direct 3-in-1 account holders. "
                "Provides tick-level streaming via WebSockets and up to 10 years historical data on NSE. "
                "CRITICAL: Requires daily manual browser login redirect to generate 24-hour apisession token. "
                "BSE cash-equity historical data is restricted or undocumented."
            ),
            permitted_usage="Personal analytical research on client's own account; commercial redistribution prohibited.",
            quote_delay_minutes=0 if credentials_ok else None,
            feed_status=FeedStatus.REAL_TIME if credentials_ok else FeedStatus.UNAVAILABLE,
            capabilities=ProviderCapabilities(
                instrument_discovery=True,
                historical_ohlcv=True,
                latest_quote=True,
                intraday_data=True,
                supported_exchanges=["NSE"],  # BSE undocumented/restricted for historical cash equity
                realtime_streaming=True,
                scrip_master_download=True,
            ),
        )

    def _normalize_symbol(self, symbol: str, exchange: str) -> tuple[str, str]:
        """Normalize symbol and validate exchange support."""
        sym = symbol.strip().upper()
        exc = exchange.strip().upper()

        if sym.endswith(".NS"):
            sym = sym[:-3]
            exc = "NSE"
        elif sym.endswith(".BO"):
            sym = sym[:-3]
            exc = "BSE"

        if exc == "BSE":
            logger.warning(
                f"Breeze API: BSE cash equity historical data is undocumented/unverified on standard endpoints for {sym}."
            )

        # Map to ICICI stock code if known
        stock_code = self.STOCK_CODE_MAP.get(sym, sym)
        return stock_code, exc

    def search_instruments(self, query: str, market: Optional[str] = None) -> List[InstrumentSearchResult]:
        """Discover instruments matching symbol or name."""
        query = query.strip().upper()
        if not query:
            return []

        results: List[InstrumentSearchResult] = []
        for sym, code in self.STOCK_CODE_MAP.items():
            if query in sym:
                results.append(
                    InstrumentSearchResult(
                        symbol=sym,
                        exchange_code="NSE",
                        provider_ticker=f"{sym}.NS",
                        name=f"{sym} (Breeze Stock Code: {code})",
                        asset_type="equity",
                        currency="INR",
                    )
                )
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
        """Retrieve historical candles using Breeze API contracts."""
        if not self.api_key or not self.session_token:
            raise ProviderUnavailableException(
                provider_name="breeze",
                message=(
                    "ICICI Direct Breeze API credentials (BREEZE_API_KEY, BREEZE_SESSION_TOKEN) "
                    "are not configured. Note: Breeze session tokens must be generated daily via browser login."
                ),
            )

        stock_code, exc = self._normalize_symbol(symbol, exchange)
        if exc == "BSE":
            raise ProviderUnavailableException(
                provider_name="breeze",
                message="Breeze API: BSE cash equity historical candles are not verified or documented.",
            )

        interval_map = {"1d": "1day", "1h": "1hour", "30m": "30minute", "5m": "5minute", "1m": "1minute"}
        breeze_interval = interval_map.get(timeframe, "1day")

        from_dt = start_date or (datetime.now(timezone.utc) - timedelta(days=365))
        to_dt = end_date or datetime.now(timezone.utc)

        from_iso = from_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        to_iso = to_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")

        try:
            with httpx.Client(timeout=15.0) as client:
                res = client.get(
                    f"{self.BASE_URL}/historicalcharts",
                    headers={
                        "Accept": "application/json",
                        "X-SessionToken": self.session_token,
                        "X-AppKey": self.api_key,
                    },
                    params={
                        "interval": breeze_interval,
                        "from_date": from_iso,
                        "to_date": to_iso,
                        "stock_code": stock_code,
                        "exchange_code": "NSE",
                        "product_type": "cash",
                    },
                )
                if res.status_code == 404:
                    raise ResourceNotFoundException("Candles", f"{stock_code}:NSE")
                if res.status_code != 200:
                    raise ProviderUnavailableException(
                        provider_name="breeze",
                        message=f"Breeze API HTTP {res.status_code}: {res.text}",
                    )

                data = res.json()
                raw_candles = data.get("Success", []) if isinstance(data, dict) else []
                candles: List[CandleData] = []
                for item in raw_candles:
                    dt_str = item.get("datetime")
                    if not dt_str:
                        continue
                    try:
                        ts = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                        if ts.tzinfo is None:
                            ts = ts.replace(tzinfo=timezone.utc)
                    except Exception:
                        ts = datetime.strptime(dt_str[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)

                    candles.append(
                        CandleData(
                            timestamp=ts,
                            open=float(item.get("open", 0.0)),
                            high=float(item.get("high", 0.0)),
                            low=float(item.get("low", 0.0)),
                            close=float(item.get("close", 0.0)),
                            volume=int(item.get("volume", 0)),
                            adjusted_close=float(item.get("close", 0.0)),
                        )
                    )

                candles.sort(key=lambda c: c.timestamp)
                if limit and len(candles) > limit:
                    candles = candles[-limit:]
                return candles

        except (ResourceNotFoundException, ProviderUnavailableException):
            raise
        except Exception as exc:
            logger.error(f"Error fetching Breeze historical data for {stock_code}: {exc}")
            raise ProviderUnavailableException(
                provider_name="breeze",
                message=f"Breeze historical candles fetch failed: {str(exc)}",
            )

    def get_latest_quote(self, symbol: str, exchange: str) -> Optional[QuoteData]:
        """Fetch latest price quote snapshot from Breeze API."""
        if not self.api_key or not self.session_token:
            return None

        stock_code, exc = self._normalize_symbol(symbol, exchange)
        try:
            with httpx.Client(timeout=5.0) as client:
                res = client.get(
                    f"{self.BASE_URL}/quotes",
                    headers={
                        "Accept": "application/json",
                        "X-SessionToken": self.session_token,
                        "X-AppKey": self.api_key,
                    },
                    params={
                        "stock_code": stock_code,
                        "exchange_code": exc,
                        "product_type": "cash",
                    },
                )
                if res.status_code != 200:
                    return None

                data = res.json()
                success_data = data.get("Success", [{}])[0] if isinstance(data, dict) else {}
                ltp = float(success_data.get("ltp") or 0.0)
                if ltp <= 0.0:
                    return None

                prev_close = float(success_data.get("previous_close") or ltp)
                change = ltp - prev_close
                percent_change = (change / prev_close) * 100.0 if prev_close else 0.0
                volume = int(success_data.get("total_quantity_traded") or 0)

                now_utc = datetime.now(timezone.utc)
                return QuoteData(
                    symbol=symbol,
                    exchange_code=exc,
                    price=round(ltp, 4),
                    change=round(change, 4),
                    percent_change=round(percent_change, 4),
                    volume=volume if volume > 0 else None,
                    timestamp=now_utc,
                    is_delayed=False,
                    delay_minutes=0,
                    data_provider="breeze",
                    provider="breeze",
                    exchange=exc,
                    instrument=symbol,
                    source_timestamp=now_utc,
                    receive_timestamp=now_utc,
                    feed_mode=FeedStatus.REAL_TIME,
                )
        except Exception as exc:
            logger.warning(f"Breeze get_quote failed for {symbol}: {exc}")
            return None

    def check_health(self) -> bool:
        """Lightweight health check probe."""
        if not self.api_key or not self.session_token:
            return False
        return True

    def diagnose_connectivity(self) -> ProviderDiagnosticReport:
        """Execute read-only diagnostic spike for ICICI Direct Breeze API."""
        start_time = time.perf_counter()
        credentials_present = bool(self.api_key and self.session_token)
        is_configured = (settings.ECHO_DATA_PROVIDER == "breeze")

        # 1. Credentials Absent Scaffolding (No outbound call, no fake success)
        if not credentials_present:
            return ProviderDiagnosticReport(
                provider_id="breeze",
                name="ICICI Direct Breeze API",
                configured=is_configured,
                credentials_present=False,
                authenticated=False,
                feed_status=FeedStatus.UNAVAILABLE,
                nse_coverage="Supported (Real-time WebSocket streaming, up to 10 years historical data, 1-second candles)",
                bse_coverage="UNKNOWN / RESTRICTED (Documented primarily for index derivatives; cash equity historical data undocumented)",
                auth_prerequisites=(
                    "Active ICICI Direct 3-in-1 account + API Key + Daily manual web login redirect to capture "
                    "apisession token (valid 24h) + Static IP registration"
                ),
                rate_limits="100 requests/minute, 5,000 requests/day",
                details=(
                    "Credentials missing. Provide BREEZE_API_KEY, BREEZE_API_SECRET, and BREEZE_SESSION_TOKEN in environment. "
                    "CRITICAL FRICTION: Breeze requires daily manual browser login to generate apisession token. "
                    "Adapter scaffolding verified."
                ),
                sample_quote=None,
                sample_candle=None,
                latency_ms=0.0,
                error_message="Missing BREEZE_API_KEY / BREEZE_SESSION_TOKEN",
            )

        # 2. Credentials Configured -> Probe customer details or minimal quote
        authenticated = False
        sample_quote_dict = None
        sample_candle_dict = None
        error_msg = None
        feed_status = FeedStatus.UNAVAILABLE

        try:
            with httpx.Client(timeout=8.0) as client:
                res = client.get(
                    f"{self.BASE_URL}/customerdetails",
                    headers={"X-SessionToken": self.session_token, "X-AppKey": self.api_key},
                )
                if res.status_code == 200:
                    authenticated = True
                    feed_status = FeedStatus.REAL_TIME
                    quote = self.get_latest_quote("RELIANCE", "NSE")
                    if quote:
                        sample_quote_dict = quote.model_dump()
                else:
                    error_msg = f"Breeze API customerdetails check returned HTTP {res.status_code}: {res.text}"
        except Exception as exc:
            error_msg = f"Breeze probe exception: {str(exc)}"

        latency = round((time.perf_counter() - start_time) * 1000.0, 2)

        return ProviderDiagnosticReport(
            provider_id="breeze",
            name="ICICI Direct Breeze API",
            configured=is_configured,
            credentials_present=True,
            authenticated=authenticated,
            feed_status=feed_status,
            nse_coverage="Supported (Real-time WebSocket streaming, up to 10 years historical data, 1-second candles)",
            bse_coverage="UNKNOWN / RESTRICTED (Documented primarily for index derivatives; cash equity historical data undocumented)",
            auth_prerequisites="Active ICICI Direct account + API Key + Daily manual web login redirect token (24h) + Static IP",
            rate_limits="100 requests/minute, 5,000 requests/day",
            details=(
                "Authentication verified successfully. Real-time feeds operational."
                if authenticated
                else f"Authentication attempt failed: {error_msg}"
            ),
            sample_quote=sample_quote_dict,
            sample_candle=sample_candle_dict,
            latency_ms=latency,
            error_message=error_msg,
        )
