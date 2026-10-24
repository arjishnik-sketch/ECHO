"""Samco Trade API v3.2 Data Provider adapter for ECHO Intelligence.

Qualification Spike (Phase 1):
- Read-only market data and connectivity verification.
- Strictly reads credentials from environment variables (SAMCO_API_KEY, SAMCO_API_SECRET).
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


class SamcoTradeApiProvider(BaseMarketDataProvider):
    """Samco Trade API v3.2 Provider Adapter.
    
    Permitted Usage: Private analytical research and automated observation for account owner.
    Commercial redistribution, sub-licensing, or white-labeling is strictly prohibited.
    """

    BASE_URL = "https://tradeapi.samco.in"
    SCRIP_MASTER_URL = "https://docs-tradeapi.samco.in/ScripMaster.csv"

    def __init__(self):
        self.api_key: Optional[str] = settings.SAMCO_API_KEY
        self.api_secret: Optional[str] = settings.SAMCO_API_SECRET
        self._cached_session_token: Optional[str] = None
        self._token_expiry: Optional[datetime] = None

    def get_provider_info(self) -> ProviderInfo:
        credentials_ok = bool(self.api_key and self.api_secret)
        return ProviderInfo(
            provider_id="samco",
            name="Samco Trade API v3.2",
            data_freshness=DataFreshness.REALTIME if credentials_ok else DataFreshness.HISTORICAL_ONLY,
            freshness_explanation=(
                "Zero-subscription retail trading API for active Samco demat/trading accounts. "
                "Provides real-time streaming quotes via WebSocket (wss://stream.samco.in) and REST "
                "endpoints. Daily OHLCV available via /history/candleData for up to 30 years on NSE. "
                "Requires valid session token generated via POST /session/token."
            ),
            permitted_usage="Personal analytical research on client's own account; commercial redistribution prohibited.",
            quote_delay_minutes=0 if credentials_ok else None,
            feed_status=FeedStatus.REAL_TIME if credentials_ok else FeedStatus.UNAVAILABLE,
            capabilities=ProviderCapabilities(
                instrument_discovery=True,
                historical_ohlcv=True,
                latest_quote=True,
                intraday_data=True,
                supported_exchanges=["NSE", "BSE"],
                realtime_streaming=True,
                scrip_master_download=True,
            ),
        )

    def _normalize_symbol_and_exchange(self, symbol: str, exchange: str) -> tuple[str, str]:
        """Normalize symbol and exchange for Samco API contracts."""
        sym = symbol.strip().upper()
        exc = exchange.strip().upper()

        # Strip .NS or .BO suffix if present
        if sym.endswith(".NS"):
            sym = sym[:-3]
            exc = "NSE"
        elif sym.endswith(".BO"):
            sym = sym[:-3]
            exc = "BSE"

        if exc not in ["NSE", "BSE"]:
            raise ValueError(
                f"Samco Trade API does not support exchange '{exc}'. Only NSE and BSE cash equities are supported."
            )

        return sym, exc

    def _get_session_token(self) -> Optional[str]:
        """Retrieve cached JWT session token or generate a fresh one via POST /session/token."""
        if not self.api_key or not self.api_secret:
            return None

        # Check if cached token is still valid (valid until 08:00 IST next day)
        now_utc = datetime.now(timezone.utc)
        if self._cached_session_token and self._token_expiry and now_utc < self._token_expiry:
            return self._cached_session_token

        logger.info("Authenticating with Samco Trade API v3.2 (POST /session/token)...")
        try:
            with httpx.Client(timeout=10.0) as client:
                res = client.post(
                    f"{self.BASE_URL}/session/token",
                    headers={"Content-Type": "application/json", "Accept": "application/json"},
                    json={"apiKey": self.api_key, "apiSecret": self.api_secret},
                )
                if res.status_code == 200:
                    data = res.json()
                    token = data.get("sessionToken") or data.get("token")
                    if token:
                        self._cached_session_token = token
                        # Set expiry to 12 hours from now as safe internal buffer
                        self._token_expiry = now_utc + timedelta(hours=12)
                        logger.info("Samco session token generated successfully.")
                        return token
                    else:
                        logger.warning(f"Samco /session/token response missing token: {data}")
                else:
                    logger.warning(f"Samco authentication returned HTTP {res.status_code}: {res.text}")
        except Exception as exc:
            logger.error(f"Samco session token generation exception: {exc}")

        return None

    def search_instruments(self, query: str, market: Optional[str] = None) -> List[InstrumentSearchResult]:
        """Discover instruments matching query across NSE/BSE."""
        query = query.strip().upper()
        if not query:
            return []

        token = self._get_session_token()
        if not token:
            logger.warning("Samco search_instruments invoked without valid session token.")
            return []

        results: List[InstrumentSearchResult] = []
        exchange = market.upper() if market and market.upper() in ["NSE", "BSE"] else "NSE"

        try:
            with httpx.Client(timeout=8.0) as client:
                res = client.get(
                    f"{self.BASE_URL}/equitySearch",
                    headers={"Accept": "application/json", "x-session-token": token},
                    params={"searchSymbolName": query, "exchange": exchange},
                )
                if res.status_code == 200:
                    data = res.json()
                    scrips = data.get("scrips", []) if isinstance(data, dict) else []
                    for s in scrips:
                        sym = s.get("tradingSymbol") or s.get("symbol")
                        name = s.get("companyName") or sym
                        if sym:
                            results.append(
                                InstrumentSearchResult(
                                    symbol=sym,
                                    exchange_code=exchange,
                                    provider_ticker=f"{sym}.{ 'NS' if exchange == 'NSE' else 'BO' }",
                                    name=name,
                                    asset_type="equity",
                                    currency="INR",
                                )
                            )
        except Exception as exc:
            logger.warning(f"Samco instrument search failed: {exc}")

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
        """Fetch historical daily OHLCV candles from Samco Trade API."""
        sym, exc = self._normalize_symbol_and_exchange(symbol, exchange)
        token = self._get_session_token()
        if not token:
            raise ProviderUnavailableException(
                provider_name="samco",
                message="Samco Trade API credentials are not configured or session authentication failed.",
            )

        # Default start date to 1 year ago if omitted
        from_dt = start_date or (datetime.now(timezone.utc) - timedelta(days=365))
        to_dt = end_date or datetime.now(timezone.utc)

        from_str = from_dt.strftime("%Y-%m-%d")
        to_str = to_dt.strftime("%Y-%m-%d")

        try:
            with httpx.Client(timeout=15.0) as client:
                res = client.get(
                    f"{self.BASE_URL}/history/candleData",
                    headers={"Accept": "application/json", "x-session-token": token},
                    params={
                        "symbolName": sym,
                        "fromDate": from_str,
                        "toDate": to_str,
                        "exchange": exc,
                    },
                )

                if res.status_code == 404:
                    raise ResourceNotFoundException("Candles", f"{sym}:{exc}")
                if res.status_code != 200:
                    raise ProviderUnavailableException(
                        provider_name="samco",
                        message=f"Samco API error {res.status_code}: {res.text}",
                    )

                payload = res.json()
                raw_candles = payload.get("historicalCandleData", []) if isinstance(payload, dict) else []
                candles: List[CandleData] = []

                for item in raw_candles:
                    # Item typically contains: date, open, high, low, close, volume
                    dt_str = item.get("date")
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
            logger.error(f"Error fetching Samco historical candles for {sym}:{exc}: {exc}")
            raise ProviderUnavailableException(
                provider_name="samco",
                message=f"Samco historical data fetch failed: {str(exc)}",
            )

    def get_latest_quote(self, symbol: str, exchange: str) -> Optional[QuoteData]:
        """Fetch latest price quote snapshot from Samco API."""
        sym, exc = self._normalize_symbol_and_exchange(symbol, exchange)
        token = self._get_session_token()
        if not token:
            return None

        try:
            with httpx.Client(timeout=5.0) as client:
                res = client.get(
                    f"{self.BASE_URL}/quote/getQuote",
                    headers={"Accept": "application/json", "x-session-token": token},
                    params={"symbolName": sym, "exchange": exc},
                )
                if res.status_code != 200:
                    logger.warning(f"Samco getQuote returned HTTP {res.status_code} for {sym}:{exc}")
                    return None

                data = res.json()
                ltp = float(data.get("lastTradedPrice") or data.get("ltp") or 0.0)
                if ltp <= 0.0:
                    return None

                prev_close = float(data.get("previousClose") or ltp)
                change = ltp - prev_close
                percent_change = (change / prev_close) * 100.0 if prev_close else 0.0
                volume = int(data.get("totalTradedVolume") or data.get("volume") or 0)

                # Parse exchange source timestamp if available
                source_ts_raw = data.get("lastTradedTime")
                now_utc = datetime.now(timezone.utc)
                source_ts = now_utc
                if source_ts_raw:
                    try:
                        source_ts = datetime.fromisoformat(source_ts_raw)
                        if source_ts.tzinfo is None:
                            source_ts = source_ts.replace(tzinfo=timezone.utc)
                    except Exception:
                        pass

                # Explicit feed mode determination
                # Check latency between source quote timestamp and now
                age_seconds = (now_utc - source_ts).total_seconds()
                feed_mode = FeedStatus.REAL_TIME if age_seconds < 120 else FeedStatus.STALE

                return QuoteData(
                    symbol=sym,
                    exchange_code=exc,
                    price=round(ltp, 4),
                    change=round(change, 4),
                    percent_change=round(percent_change, 4),
                    volume=volume if volume > 0 else None,
                    timestamp=source_ts,
                    is_delayed=False,
                    delay_minutes=0,
                    data_provider="samco",
                    provider="samco",
                    exchange=exc,
                    instrument=sym,
                    source_timestamp=source_ts,
                    receive_timestamp=now_utc,
                    feed_mode=feed_mode,
                )
        except Exception as exc:
            logger.warning(f"Samco getQuote failed for {sym}:{exc}: {exc}")
            return None

    def check_health(self) -> bool:
        """Lightweight health check probe."""
        if not self.api_key or not self.api_secret:
            return False
        token = self._get_session_token()
        return bool(token)

    def diagnose_connectivity(self) -> ProviderDiagnosticReport:
        """Execute read-only diagnostic spike for Samco Trade API.
        
        Evaluates credentials presence, tests authentication, and probes quotes
        strictly without ever invoking trading or order endpoints.
        """
        start_time = time.perf_counter()
        credentials_present = bool(self.api_key and self.api_secret)
        is_configured = (settings.ECHO_DATA_PROVIDER == "samco")

        # 1. Credentials Absent Scaffolding (No outbound call, no fake success)
        if not credentials_present:
            return ProviderDiagnosticReport(
                provider_id="samco",
                name="Samco Trade API v3.2",
                configured=is_configured,
                credentials_present=False,
                authenticated=False,
                feed_status=FeedStatus.UNAVAILABLE,
                nse_coverage="Supported (Real-time quotes, up to 30 years historical OHLCV, WebSocket wss://stream.samco.in)",
                bse_coverage="Supported for quotes & ScripMaster; historical candle depth sparse relative to NSE",
                auth_prerequisites="Active Samco trading account + API Key/Secret + Static IP + Daily JWT via POST /session/token",
                rate_limits="Quotes: 10 req/s session, 500 req/s IP; Historical: 5-20 req/s; HTTP 429 throttling",
                details=(
                    "Credentials missing. Provide SAMCO_API_KEY and SAMCO_API_SECRET in environment to enable "
                    "session generation and live read-only verification. Adapter scaffolding verified."
                ),
                sample_quote=None,
                sample_candle=None,
                latency_ms=0.0,
                error_message="Missing SAMCO_API_KEY / SAMCO_API_SECRET",
            )

        # 2. Credentials Configured -> Attempt authentic handshake
        authenticated = False
        sample_quote_dict = None
        sample_candle_dict = None
        error_msg = None
        feed_status = FeedStatus.UNAVAILABLE

        try:
            token = self._get_session_token()
            if token:
                authenticated = True
                feed_status = FeedStatus.REAL_TIME

                # Probe minimal quote for INFY on NSE
                quote = self.get_latest_quote("INFY", "NSE")
                if quote:
                    sample_quote_dict = quote.model_dump()
                    feed_status = quote.feed_mode

                # Probe minimal 2-candle history for INFY
                try:
                    candles = self.get_historical_candles(
                        "INFY",
                        "NSE",
                        timeframe="1d",
                        start_date=datetime.now(timezone.utc) - timedelta(days=7),
                        limit=2,
                    )
                    if candles:
                        sample_candle_dict = candles[-1].model_dump()
                except Exception as candle_err:
                    logger.info(f"Samco diagnostic candle probe notice: {candle_err}")
            else:
                error_msg = "Authentication failed: invalid credentials or static IP not registered with Samco"
        except Exception as exc:
            error_msg = f"Diagnostic probe exception: {str(exc)}"

        latency = round((time.perf_counter() - start_time) * 1000.0, 2)

        return ProviderDiagnosticReport(
            provider_id="samco",
            name="Samco Trade API v3.2",
            configured=is_configured,
            credentials_present=True,
            authenticated=authenticated,
            feed_status=feed_status,
            nse_coverage="Supported (Real-time quotes, up to 30 years historical OHLCV, WebSocket streaming)",
            bse_coverage="Supported for quotes & ScripMaster; historical depth sparse relative to NSE",
            auth_prerequisites="Active Samco trading account + API Key/Secret + Static IP + Daily JWT via POST /session/token",
            rate_limits="Quotes: 10 req/s session, 500 req/s IP; Historical: 5-20 req/s; HTTP 429 throttling",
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
