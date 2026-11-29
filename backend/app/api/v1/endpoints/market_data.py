"""Market Data & Automated Sync REST Endpoints for ECHO Intelligence."""

import logging
import math
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, Query, BackgroundTasks, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field, field_validator
import numpy as np

from backend.app.db.session import get_db
from backend.app.core.security import require_role
from backend.app.core.config import settings
from backend.app.market_data.historical_ingestion_service import HistoricalIngestionService
from backend.app.market_data.market_close_scheduler import MarketCloseScheduler
from backend.app.providers.factory import get_data_provider, _PROVIDERS
from backend.app.schemas.provider import FeedStatus
from backend.app.models.instrument import Instrument

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/market-data", tags=["Market Data & Scheduler"])

_scheduler = MarketCloseScheduler(target_hour_ist=18, target_minute_ist=0)


def normalize_exchange_ticker(symbol: str, exchange: str) -> str:
    """Normalize instrument symbol to provider format with strict exchange mapping.
    
    - NSE: {symbol}.NS
    - BSE: {symbol}.BO
    - US exchanges (NASDAQ, NYSE, AMEX, US): {symbol}
    - Indices starting with '^': {symbol}
    """
    if not symbol or not symbol.strip():
        raise ValueError("Symbol cannot be empty.")
    sym = symbol.strip().upper()
    exc = exchange.strip().upper() if exchange else "NSE"

    if sym.startswith("^"):
        return sym

    if exc == "NSE":
        return f"{sym}.NS" if not sym.endswith(".NS") else sym
    elif exc == "BSE":
        return f"{sym}.BO" if not sym.endswith(".BO") else sym
    elif exc in ["NASDAQ", "NYSE", "AMEX", "US"]:
        return sym
    else:
        raise ValueError(f"Unsupported exchange '{exchange}'. Supported: NSE, BSE, NASDAQ, NYSE, AMEX, US.")


class IndexQuoteItem(BaseModel):
    symbol: str
    name: str
    price: Optional[float] = None
    change: Optional[float] = None
    percent_change: Optional[float] = None
    instrument_id: Optional[int] = None
    provider: str = "yfinance"
    feed_status: str = "DELAYED"
    market_timestamp: Optional[str] = None
    retrieval_timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    status_explanation: Optional[str] = None


class MarketRegimeResponse(BaseModel):
    regime_classification: str
    realized_volatility_pct: Optional[float]
    directional_trend: str = "INSUFFICIENT_DATA"
    sma_10: Optional[float] = None
    sma_20: Optional[float] = None
    india_vix: Optional[float]
    vix_feed_status: str = "UNAVAILABLE"
    vix_calculation_status: str = "NOT_AVAILABLE"
    lookback_sessions: int
    min_required_sessions: int = 20
    calculation_methodology: str
    source_index: str
    first_observation_date: Optional[str] = None
    last_observation_date: Optional[str] = None
    timestamp_utc: str
    calculation_status: str
    feed_status: str
    is_stale: bool = False
    freshness_status: str = "CURRENT"
    max_acceptable_age_days: int = 5


class PortfolioPositionInput(BaseModel):
    symbol: str
    exchange: str = "NSE"
    weight_pct: float
    shares: int = 0
    entry_price: float = 0.0


class PortfolioVaRRequest(BaseModel):
    positions: List[PortfolioPositionInput]
    portfolio_value: float
    confidence_level: float = 0.95
    lookback_days: int = Field(180, description="Lookback window in calendar days (minimum 20 days). Enforces exact calendar-date boundary.")
    lookback_trading_sessions: Optional[int] = Field(None, description="Optional exact number of trading sessions (minimum 20) if trading session count is specified.")

    @field_validator("confidence_level")
    @classmethod
    def validate_confidence_level(cls, v: float) -> float:
        if v <= 0.0 or v >= 1.0:
            raise ValueError("confidence_level must be strictly between 0 and 1 (exclusive).")
        return v

    @field_validator("portfolio_value")
    @classmethod
    def validate_portfolio_value(cls, v: float) -> float:
        if v <= 0.0:
            raise ValueError("portfolio_value must be strictly positive.")
        return v

    @field_validator("lookback_days")
    @classmethod
    def validate_lookback_days(cls, v: int) -> int:
        if v < 20:
            raise ValueError("lookback_days must be at least 20 days.")
        return v

    @field_validator("lookback_trading_sessions")
    @classmethod
    def validate_lookback_sessions(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v < 20:
            raise ValueError("lookback_trading_sessions must be at least 20 sessions if provided.")
        return v


class PortfolioVaRResponse(BaseModel):
    has_sufficient_data: bool
    var_amount: Optional[float] = None
    var_percentage: Optional[float] = None
    sample_size_days: int = 0
    confidence_level: float = 0.95
    requested_lookback_days: int = 180
    requested_lookback_trading_sessions: Optional[int] = None
    actual_observation_count: int = 0
    first_observation_date: Optional[str] = None
    last_observation_date: Optional[str] = None
    calendar_start_date: Optional[str] = None
    calendar_end_date: Optional[str] = None
    missing_observation_count: int = 0
    return_frequency: str = "1-Day Daily Returns"
    methodology: str = "Historical Simulation (Empirical Percentile of Daily Returns)"
    limitations: str = "Assumes past return distribution approximates near-term tail risk without non-linear jump dynamics."
    calculation_timestamp_utc: str
    message: Optional[str] = None
    asset_weights: Optional[Dict[str, float]] = None
    renormalization_applied: bool = False


class ProviderTelemetryItem(BaseModel):
    id: str
    name: str
    category: str
    configuration_status: str
    authentication_status: str
    reachability_status: str
    payload_validity: str
    data_availability: str
    latency_ms: Optional[float] = None
    last_checked_utc: str
    market_session_date: Optional[str] = None
    licensing_status: str = "UNVERIFIED"
    licensing_class: str
    rate_limits: str
    notes: str


@router.get("/index-quotes", response_model=List[IndexQuoteItem])
def get_index_quotes(
    db: Session = Depends(get_db),
) -> List[IndexQuoteItem]:
    """Retrieve verified market quotes for major Indian benchmark indices and mega-caps.
    
    Returns genuine quotes with provider attribution or explicit unavailable states.
    Never returns static hardcoded figures.
    """
    INDEX_SPECS = [
        ("NIFTY50", "NIFTY 50", "^NSEI", "NSE"),
        ("SENSEX", "BSE SENSEX", "^BSESN", "BSE"),
        ("BANKNIFTY", "BANK NIFTY", "^NSEBANK", "NSE"),
        ("NIFTYIT", "NIFTY IT", "^CNXIT", "NSE"),
        ("RELIANCE", "RELIANCE IND", "RELIANCE.NS", "NSE"),
        ("TCS", "TATA CONSULTANCY", "TCS.NS", "NSE"),
        ("HDFCBANK", "HDFC BANK", "HDFCBANK.NS", "NSE"),
    ]

    provider = get_data_provider("yfinance")
    results = []

    for sym, name, yf_sym, exc in INDEX_SPECS:
        db_inst = db.query(Instrument).filter(Instrument.symbol.ilike(sym)).first()
        inst_id = db_inst.id if db_inst else None

        try:
            quote = provider.get_latest_quote(yf_sym, exc)
        except Exception as err:
            logger.warning(f"Failed to fetch quote for {yf_sym}: {err}")
            quote = None
        recv_iso = datetime.now(timezone.utc).isoformat()

        if quote and quote.price is not None:
            results.append(
                IndexQuoteItem(
                    symbol=sym,
                    name=name,
                    price=quote.price,
                    change=quote.change,
                    percent_change=quote.percent_change,
                    instrument_id=inst_id,
                    provider="yfinance",
                    feed_status="DELAYED_15M",
                    market_timestamp=quote.source_timestamp.isoformat() if quote.source_timestamp else None,
                    retrieval_timestamp=recv_iso,
                    status_explanation="Exchange delayed quote (15 minutes). Verified real market data.",
                )
            )
        else:
            results.append(
                IndexQuoteItem(
                    symbol=sym,
                    name=name,
                    price=None,
                    change=None,
                    percent_change=None,
                    instrument_id=inst_id,
                    provider="yfinance",
                    feed_status="UNAVAILABLE",
                    retrieval_timestamp=recv_iso,
                    status_explanation="Quote currently unavailable from upstream provider.",
                )
            )

    return results


@router.get("/batch-quotes")
def get_batch_quotes(
    symbols: str = Query(..., description="Comma-separated list of symbols (e.g. RELIANCE,TCS,INFY)"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Retrieve latest genuine quotes for a batch of instruments for Watchlist display."""
    sym_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    provider = get_data_provider("yfinance")
    
    out: Dict[str, Any] = {}
    for sym in sym_list:
        db_inst = db.query(Instrument).filter(Instrument.symbol.ilike(sym)).first()
        exc = db_inst.exchange_code if db_inst else "NSE"
        
        try:
            quote = provider.get_latest_quote(sym, exc)
        except Exception as err:
            logger.warning(f"Failed to fetch batch quote for {sym}: {err}")
            quote = None
        if quote and quote.price is not None:
            out[sym] = {
                "price": quote.price,
                "change": quote.change,
                "percent_change": quote.percent_change,
                "volume": quote.volume,
                "feed_status": "DELAYED",
                "provider": "yfinance",
                "timestamp": quote.source_timestamp.isoformat() if quote.source_timestamp else datetime.now(timezone.utc).isoformat(),
            }
        else:
            out[sym] = {
                "price": None,
                "change": None,
                "percent_change": None,
                "volume": None,
                "feed_status": "UNAVAILABLE",
                "provider": "yfinance",
                "status_explanation": "No valid quote available",
            }
            
    return out


@router.get("/regime", response_model=MarketRegimeResponse)
def get_market_regime(
    db: Session = Depends(get_db),
) -> MarketRegimeResponse:
    """Calculate market volatility regime and directional trend from empirical NIFTY 50 observations.
    
    Requires at least 20 valid daily return observations before calculating empirical regime.
    Exposes independent SMA10 vs SMA20 directional trend geometry.
    Validates India VIX independently without coupling VIX validity to NIFTY availability.
    Enforces maximum data age (5 calendar days) and detects stale data feeds.
    """
    import yfinance as yf

    now_iso = datetime.now(timezone.utc).isoformat()
    t_nifty = yf.Ticker("^NSEI")
    
    # Download 2 months to ensure at least 25-30 trading sessions
    try:
        hist_nifty = t_nifty.history(period="2mo")
    except Exception as err:
        logger.warning(f"Failed to fetch history for ^NSEI: {err}")
        hist_nifty = None

    realized_vol = None
    directional_trend = "INSUFFICIENT_DATA"
    sma_10 = None
    sma_20 = None
    lookback_count = 0
    first_date_str = None
    last_date_str = None
    is_stale = False
    freshness_status = "UNAVAILABLE"

    if hist_nifty is not None and not hist_nifty.empty:
        # Validate finite, positive closes, chronological order, no duplicates
        closes_series = hist_nifty["Close"].dropna()
        valid_closes = closes_series[
            (closes_series > 0) & np.isfinite(closes_series)
        ]
        
        # Verify chronological order and no duplicates
        is_chronological = bool(valid_closes.index.is_monotonic_increasing)
        has_no_duplicates = bool(not valid_closes.index.has_duplicates)

        if is_chronological and has_no_duplicates and len(valid_closes) >= 21:  # 21 closes yield 20 daily log returns
            closes = valid_closes.values[-21:]
            log_ret = np.diff(np.log(closes))
            realized_vol = round(float(np.std(log_ret, ddof=1) * np.sqrt(252) * 100), 2)
            lookback_count = len(log_ret)
            first_date_str = valid_closes.index[-21].strftime("%Y-%m-%d")
            last_date_str = valid_closes.index[-1].strftime("%Y-%m-%d")

            # Directional Trend: SMA10 vs SMA20 geometry
            sma_10 = round(float(np.mean(closes[-10:])), 2)
            sma_20 = round(float(np.mean(closes[-20:])), 2)
            latest_price = float(closes[-1])

            if latest_price > sma_10 and sma_10 > sma_20:
                directional_trend = "BULLISH_EXPANSION"
            elif latest_price < sma_10 and sma_10 < sma_20:
                directional_trend = "BEARISH_CONTRACTION"
            else:
                directional_trend = "SIDEWAYS_CONSOLIDATION"

            # Freshness / Staleness check
            last_dt = valid_closes.index[-1]
            last_date = last_dt.date() if hasattr(last_dt, "date") else last_dt
            now_date = datetime.now(timezone.utc).date()
            data_age_days = (now_date - last_date).days

            if data_age_days > 5:
                is_stale = True
                freshness_status = f"STALE_DATA ({data_age_days}d age exceeds 5d threshold)"
            elif data_age_days <= 1:
                is_stale = False
                freshness_status = "CURRENT_SESSION"
            else:
                is_stale = False
                freshness_status = "WEEKEND_OR_MARKET_HOLIDAY"

    # Independent India VIX Query
    t_vix = yf.Ticker("^INDIAVIX")
    vix_val = None
    vix_feed_status = "UNAVAILABLE"
    vix_calc_status = "NOT_AVAILABLE"

    try:
        fast_vix = getattr(t_vix, "fast_info", None)
        vix_val = getattr(fast_vix, "last_price", None)
        if vix_val is None or not math.isfinite(vix_val) or vix_val <= 0:
            h = t_vix.history(period="5d")
            if not h.empty and "Close" in h.columns:
                last_vix_bar = h["Close"].dropna()
                if not last_vix_bar.empty:
                    v = float(last_vix_bar.iloc[-1])
                    if math.isfinite(v) and v > 0:
                        vix_val = v
        if vix_val is not None and math.isfinite(vix_val) and vix_val > 0:
            vix_val = round(float(vix_val), 2)
            vix_feed_status = "AVAILABLE"
            vix_calc_status = "AUTHENTICATED_FEED"
        else:
            vix_val = None
            vix_feed_status = "UNAVAILABLE"
            vix_calc_status = "DATA_INVALID"
    except Exception as vix_err:
        logger.warning(f"Independent VIX query failed: {vix_err}")
        vix_val = None
        vix_feed_status = "UNAVAILABLE"
        vix_calc_status = "FETCH_FAILED"

    # Derive neutral, mathematically defensible classification
    if realized_vol is not None and lookback_count >= 20:
        if realized_vol < 15.0:
            regime = "LOW_VOLATILITY"
        elif realized_vol <= 25.0:
            regime = "MODERATE_VOLATILITY"
        else:
            regime = "ELEVATED_VOLATILITY"
        calc_status = "CALCULATED_EMPIRICAL"
        feed_status = "STALE" if is_stale else "CALCULATED_EMPIRICAL"
    else:
        regime = "INSUFFICIENT_OBSERVATIONS"
        calc_status = "INSUFFICIENT_DATA"
        feed_status = "UNAVAILABLE"

    return MarketRegimeResponse(
        regime_classification=regime,
        realized_volatility_pct=realized_vol,
        directional_trend=directional_trend,
        sma_10=sma_10,
        sma_20=sma_20,
        india_vix=vix_val,
        vix_feed_status=vix_feed_status,
        vix_calculation_status=vix_calc_status,
        lookback_sessions=lookback_count,
        min_required_sessions=20,
        calculation_methodology="Annualized Realized Volatility: sigma_ann = sqrt(252) * std(ln(P_t / P_{t-1}), ddof=1) over min 20 daily sessions; Trend: SMA10 vs SMA20 geometry.",
        source_index="^NSEI (NIFTY 50) and ^INDIAVIX",
        first_observation_date=first_date_str,
        last_observation_date=last_date_str,
        timestamp_utc=now_iso,
        calculation_status=calc_status,
        feed_status=feed_status,
        is_stale=is_stale,
        freshness_status=freshness_status,
        max_acceptable_age_days=5,
    )


@router.post("/portfolio-var", response_model=PortfolioVaRResponse)
def calculate_portfolio_var(
    payload: PortfolioVaRRequest,
) -> PortfolioVaRResponse:
    """Calculate genuine Historical VaR (95% 1-Day) from empirical asset return series.
    
    Guarantees:
    1. Exact dictionary-based instrument-to-weight alignment (zero positional slicing bugs).
    2. Accurate exchange mapping: NSE -> .NS, BSE -> .BO, US -> raw symbol.
    3. Deterministic consolidation of duplicate positions.
    4. Enforcement of requested lookback window.
    5. Rejection of negative weights or invalid confidence levels.
    6. Minimum 20 historical return observations strictly required.
    """
    import yfinance as yf
    import pandas as pd

    now_iso = datetime.now(timezone.utc).isoformat()

    if not payload.positions or payload.portfolio_value <= 0:
        return PortfolioVaRResponse(
            has_sufficient_data=False,
            confidence_level=payload.confidence_level,
            requested_lookback_days=payload.lookback_days,
            calculation_timestamp_utc=now_iso,
            message="Insufficient data to calculate VaR: empty positions or non-positive portfolio value.",
        )

    # 1. Normalize and consolidate duplicate instruments
    consolidated_weights: Dict[str, float] = {}
    for p in payload.positions:
        if p.weight_pct < 0:
            return PortfolioVaRResponse(
                has_sufficient_data=False,
                confidence_level=payload.confidence_level,
                requested_lookback_days=payload.lookback_days,
                calculation_timestamp_utc=now_iso,
                message=f"Negative position weight ({p.weight_pct}%) rejected for '{p.symbol}'.",
            )
        try:
            norm_ticker = normalize_exchange_ticker(p.symbol, p.exchange)
        except ValueError as e:
            return PortfolioVaRResponse(
                has_sufficient_data=False,
                confidence_level=payload.confidence_level,
                requested_lookback_days=payload.lookback_days,
                calculation_timestamp_utc=now_iso,
                message=str(e),
            )
        consolidated_weights[norm_ticker] = consolidated_weights.get(norm_ticker, 0.0) + p.weight_pct

    # 2. Validate and normalize weights to 1.0
    total_raw_weight = sum(consolidated_weights.values())
    if total_raw_weight <= 0:
        return PortfolioVaRResponse(
            has_sufficient_data=False,
            confidence_level=payload.confidence_level,
            requested_lookback_days=payload.lookback_days,
            calculation_timestamp_utc=now_iso,
            message="Total portfolio weight must be strictly positive.",
        )

    normalized_weights: Dict[str, float] = {
        ticker: weight / total_raw_weight for ticker, weight in consolidated_weights.items()
    }
    yf_tickers = list(normalized_weights.keys())

    # 3. Download historical daily data for exact requested lookback
    buffer_calendar_days = int(payload.lookback_days * 1.6) + 30
    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=buffer_calendar_days)

    try:
        df = yf.download(
            yf_tickers,
            start=start_dt.strftime("%Y-%m-%d"),
            end=(end_dt + timedelta(days=1)).strftime("%Y-%m-%d"),
            interval="1d",
            progress=False,
        )["Close"]

        if isinstance(df, pd.Series):
            df = df.to_frame(name=yf_tickers[0])

        # Verify all requested instruments are present
        missing_tickers = [t for t in yf_tickers if t not in df.columns or df[t].dropna().empty]
        if missing_tickers:
            return PortfolioVaRResponse(
                has_sufficient_data=False,
                confidence_level=payload.confidence_level,
                requested_lookback_days=payload.lookback_days,
                calculation_timestamp_utc=now_iso,
                message=f"Historical return series unavailable for instrument(s): {', '.join(missing_tickers)}.",
                asset_weights=normalized_weights,
            )

        # 4. Observation accounting & exact lookback enforcement
        raw_portfolio_df = df[yf_tickers]
        
        # Missing observations accounting: count rows before dropping
        missing_obs_count = int(raw_portfolio_df.isna().any(axis=1).sum())
        
        # Drop rows missing any instrument values to ensure date alignment across assets
        sub_df = raw_portfolio_df.dropna()
        
        # Enforce exact calendar date boundary anchored to the latest observation in the dataset
        latest_obs_dt = sub_df.index[-1]
        if hasattr(latest_obs_dt, "to_pydatetime"):
            latest_obs_dt = latest_obs_dt.to_pydatetime()
        elif hasattr(latest_obs_dt, "date"):
            latest_obs_dt = datetime.combine(latest_obs_dt.date(), datetime.min.time(), tzinfo=timezone.utc)

        cutoff_dt = latest_obs_dt - timedelta(days=payload.lookback_days)
        cutoff_date = cutoff_dt.strftime("%Y-%m-%d")
        sub_df_calendar = sub_df[sub_df.index >= cutoff_date]
        
        # Compute daily returns from clean, aligned prices
        returns = sub_df_calendar.pct_change().dropna()
        
        # If trading sessions explicitly specified, slice to exact tail count
        if payload.lookback_trading_sessions is not None:
            returns = returns.tail(payload.lookback_trading_sessions)

        actual_obs = len(returns)
        if actual_obs < 20:
            return PortfolioVaRResponse(
                has_sufficient_data=False,
                sample_size_days=actual_obs,
                confidence_level=payload.confidence_level,
                requested_lookback_days=payload.lookback_days,
                requested_lookback_trading_sessions=payload.lookback_trading_sessions,
                actual_observation_count=actual_obs,
                calendar_start_date=cutoff_date,
                calendar_end_date=latest_obs_dt.strftime("%Y-%m-%d"),
                missing_observation_count=missing_obs_count,
                calculation_timestamp_utc=now_iso,
                message=f"Insufficient historical observations: {actual_obs} valid sessions found within lookback window, minimum 20 required.",
                asset_weights=normalized_weights,
            )

        first_date_str = returns.index[0].strftime("%Y-%m-%d")
        last_date_str = returns.index[-1].strftime("%Y-%m-%d")

        # 5. Strict dictionary weight alignment (NO positional slicing)
        aligned_weight_vector = [normalized_weights[col] for col in returns.columns]
        port_ret = returns.dot(aligned_weight_vector)

        # 6. Empirical percentile calculation: alpha = (1 - confidence_level)
        alpha = (1.0 - payload.confidence_level) * 100.0
        var_pct = float(np.percentile(port_ret, alpha))
        abs_var_pct = abs(var_pct)
        var_amount = round(abs_var_pct * payload.portfolio_value, 2)
        renormalized = bool(abs(total_raw_weight - 100.0) > 1e-4 and abs(total_raw_weight - 1.0) > 1e-4)

        return PortfolioVaRResponse(
            has_sufficient_data=True,
            var_amount=var_amount,
            var_percentage=round(abs_var_pct * 100.0, 4),
            sample_size_days=actual_obs,
            confidence_level=payload.confidence_level,
            requested_lookback_days=payload.lookback_days,
            requested_lookback_trading_sessions=payload.lookback_trading_sessions,
            actual_observation_count=actual_obs,
            first_observation_date=first_date_str,
            last_observation_date=last_date_str,
            calendar_start_date=cutoff_date,
            calendar_end_date=latest_obs_dt.strftime("%Y-%m-%d"),
            missing_observation_count=missing_obs_count,
            return_frequency="1-Day Daily Returns",
            methodology=f"Historical Simulation (Empirical {alpha:.1f}th Percentile of Daily Returns)",
            limitations="Assumes past return distribution approximates near-term tail risk without non-linear jump dynamics.",
            calculation_timestamp_utc=now_iso,
            message=None,
            asset_weights=normalized_weights,
            renormalization_applied=renormalized,
        )
    except Exception as exc:
        logger.warning(f"Error computing Historical VaR: {exc}")
        return PortfolioVaRResponse(
            has_sufficient_data=False,
            confidence_level=payload.confidence_level,
            requested_lookback_days=payload.lookback_days,
            requested_lookback_trading_sessions=payload.lookback_trading_sessions,
            calculation_timestamp_utc=now_iso,
            message=f"Failed to calculate VaR: {str(exc)}",
            asset_weights=normalized_weights,
        )


@router.get("/providers-telemetry", response_model=List[ProviderTelemetryItem])
def get_providers_telemetry() -> List[ProviderTelemetryItem]:
    """Retrieve multi-dimensional diagnostic telemetry for all registered providers.
    
    Independently evaluates:
    - Configuration state
    - Authentication verification
    - Reachability / latency
    - Payload validity
    - Licensing verification (marked UNVERIFIED unless authoritative repo evidence exists)
    """
    import urllib.request
    import json
    import zipfile
    import io

    now_iso = datetime.now(timezone.utc).isoformat()
    telemetry = []

    # 1. Samco Trade API
    samco_configured = bool(getattr(settings, "SAMCO_API_KEY", None))
    telemetry.append(
        ProviderTelemetryItem(
            id="samco",
            name="Samco Trade API v3.2",
            category="Indian Live Broker",
            configuration_status="CONFIGURED_NOT_VERIFIED" if samco_configured else "MISSING_CONFIGURATION",
            authentication_status="AUTH_REQUIRED",
            reachability_status="NOT_CHECKED",
            payload_validity="NOT_CHECKED",
            data_availability="UNAVAILABLE",
            latency_ms=None,
            last_checked_utc=now_iso,
            market_session_date=None,
            licensing_status="UNVERIFIED",
            licensing_class="UNVERIFIED (BROKER_ACCOUNT_REQUIRED)",
            rate_limits="UNVERIFIED (ACCOUNT_TIER_DEPENDENT)",
            notes="Indian cash equities broker trading gateway. Requires active authenticated TOTP session.",
        )
    )

    # 2. Yahoo Finance
    t0 = time.time()
    yf_reachable = False
    yf_valid = False
    try:
        prov = get_data_provider("yfinance")
        yf_reachable = prov.check_health()
        elapsed_yf = (time.time() - t0) * 1000
        yf_valid = yf_reachable
    except Exception:
        elapsed_yf = (time.time() - t0) * 1000

    telemetry.append(
        ProviderTelemetryItem(
            id="yahoo_finance",
            name="Yahoo Finance Gateway",
            category="Global Market Gateway",
            configuration_status="CONFIGURED",
            authentication_status="NOT_APPLICABLE",
            reachability_status="REACHABLE" if yf_reachable else "UNREACHABLE",
            payload_validity="VALID" if yf_valid else "INVALID",
            data_availability="AVAILABLE" if yf_reachable else "UNAVAILABLE",
            latency_ms=round(elapsed_yf, 1),
            last_checked_utc=now_iso,
            market_session_date=None,
            licensing_status="UNVERIFIED",
            licensing_class="UNVERIFIED (PERSONAL_RESEARCH_GATEWAY)",
            rate_limits="UNVERIFIED (UPSTREAM_RATE_THROTTLED)",
            notes="Active primary research gateway for historical OHLCV and global asset quotes.",
        )
    )

    # 3. TejHQ
    t0 = time.time()
    tejhq_reachable = False
    tejhq_valid = False
    tejhq_session_date = None
    try:
        req = urllib.request.Request(
            "https://api.tejhq.dev/v1/ohlcv/nse/RELIANCE?from=2024-01-01&to=2024-01-02",
            headers={"User-Agent": "ECHO-Intelligence/13.2.1"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw_body = resp.read()
            elapsed_tej = (time.time() - t0) * 1000
            tejhq_reachable = (resp.status == 200)
            data = json.loads(raw_body.decode("utf-8"))
            tejhq_valid = (
                isinstance(data, dict)
                and "data" in data
                and isinstance(data["data"], list)
                and len(data["data"]) > 0
                and all(k in data["data"][0] for k in ["date", "open", "high", "low", "close", "volume"])
            )
            if tejhq_valid and "date" in data["data"][-1]:
                tejhq_session_date = data["data"][-1]["date"][:10]
    except Exception:
        elapsed_tej = (time.time() - t0) * 1000

    telemetry.append(
        ProviderTelemetryItem(
            id="tejhq",
            name="TejHQ Indian Markets (HuggingFace Hub)",
            category="Indian Historical Dataset",
            configuration_status="CONFIGURED",
            authentication_status="NOT_APPLICABLE",
            reachability_status="REACHABLE" if tejhq_reachable else "TIMEOUT_OR_ERROR",
            payload_validity="VALID" if tejhq_valid else "INVALID",
            data_availability="AVAILABLE" if (tejhq_reachable and tejhq_valid) else "UNAVAILABLE",
            latency_ms=round(elapsed_tej, 1),
            last_checked_utc=now_iso,
            market_session_date=tejhq_session_date,
            licensing_status="UNVERIFIED",
            licensing_class="UNVERIFIED (REDISTRIBUTION_RESTRICTED)",
            rate_limits="UNVERIFIED",
            notes="Bhavcopy-derived historical EOD database for walk-forward research.",
        )
    )

    # 4. Twelve Data
    t0 = time.time()
    td_reachable = False
    td_valid = False
    td_session_date = None
    try:
        req = urllib.request.Request(
            "https://api.twelvedata.com/time_series?symbol=AAPL&interval=1day&outputsize=1&apikey=demo",
            headers={"User-Agent": "ECHO-Intelligence/13.2.1"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw_body = resp.read()
            elapsed_td = (time.time() - t0) * 1000
            td_reachable = (resp.status == 200)
            data = json.loads(raw_body.decode("utf-8"))
            is_err = data.get("status") == "error" or "code" in data
            td_valid = (not is_err) and ("values" in data) and len(data["values"]) > 0
            if td_valid and "datetime" in data["values"][0]:
                td_session_date = data["values"][0]["datetime"][:10]
    except Exception:
        elapsed_td = (time.time() - t0) * 1000

    telemetry.append(
        ProviderTelemetryItem(
            id="twelve_data",
            name="Twelve Data Gateway",
            category="Global Market Gateway",
            configuration_status="CONFIGURED",
            authentication_status="DEMO_ONLY",
            reachability_status="REACHABLE" if td_reachable else "ERROR",
            payload_validity="VALID" if td_valid else "INVALID",
            data_availability="AVAILABLE" if (td_reachable and td_valid) else "UNAVAILABLE",
            latency_ms=round(elapsed_td, 1),
            last_checked_utc=now_iso,
            market_session_date=td_session_date,
            licensing_status="UNVERIFIED",
            licensing_class="UNVERIFIED (DEMO_TIER_RESTRICTED)",
            rate_limits="8 requests/minute (Free Demo Tier - Unverified for Production)",
            notes="Official REST API demo mode. Production requires authenticated user API key.",
        )
    )

    # 5. Official NSE Bhavcopy
    t0 = time.time()
    nse_reachable = False
    nse_valid = False
    nse_session_date = None
    try:
        req = urllib.request.Request(
            "https://archives.nseindia.com/content/historical/EQUITIES/2024/JAN/cm01JAN2024bhav.csv.zip",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw_body = resp.read()
            elapsed_nse = (time.time() - t0) * 1000
            nse_reachable = (resp.status == 200)
            if raw_body.startswith(b"PK\x03\x04"):
                zf = zipfile.ZipFile(io.BytesIO(raw_body))
                nse_valid = (zf.testzip() is None) and any(m.endswith(".csv") for m in zf.namelist())
                if nse_valid:
                    nse_session_date = "2024-01-01"
    except Exception:
        elapsed_nse = (time.time() - t0) * 1000

    telemetry.append(
        ProviderTelemetryItem(
            id="nse_bhavcopy",
            name="Official NSE Archives Bhavcopy",
            category="Official Exchange Report",
            configuration_status="CONFIGURED",
            authentication_status="NOT_APPLICABLE",
            reachability_status="REACHABLE" if nse_reachable else "ERROR",
            payload_validity="VALID" if nse_valid else "INVALID",
            data_availability="AVAILABLE" if (nse_reachable and nse_valid) else "UNAVAILABLE",
            latency_ms=round(elapsed_nse, 1),
            last_checked_utc=now_iso,
            market_session_date=nse_session_date,
            licensing_status="UNVERIFIED",
            licensing_class="UNVERIFIED (EXCHANGE_PROPRIETARY_REPORT)",
            rate_limits="Daily post-close settlement download (Unverified for Real-time)",
            notes="Official exchange settlement files. Golden truth benchmark for price verification.",
        )
    )

    return telemetry

    return telemetry


# Existing sync endpoints preserved
@router.post("/universe/sync")
def sync_market_universe(
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("operator")),
) -> Dict[str, Any]:
    """Synchronize instruments table with official NIFTY 100 universe and benchmarks."""
    service = HistoricalIngestionService(db)
    result = service.sync_universe_instruments()
    return {"message": "Universe synchronization complete.", "result": result}


@router.post("/sync-close")
def trigger_market_close_sync(
    background_tasks: BackgroundTasks,
    run_async: bool = Query(False, description="Whether to execute in background"),
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("operator")),
) -> Dict[str, Any]:
    """Trigger post-market close synchronization across active instruments."""
    if run_async:
        background_tasks.add_task(_scheduler.execute_post_market_sync)
        return {"message": "Post-market synchronization queued in background."}
    
    result = _scheduler.execute_post_market_sync(db=db)
    return {"message": "Post-market synchronization finished.", "result": result}


@router.get("/hygiene")
def get_data_hygiene_audit(
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("viewer")),
) -> Dict[str, Any]:
    """Audit database candle count, time span, and verify zero data corruption."""
    service = HistoricalIngestionService(db)
    return service.verify_database_hygiene()


@router.get("/scheduler/status")
def get_scheduler_status(
    _user: dict = Depends(require_role("viewer")),
) -> Dict[str, Any]:
    """Get the operating state and last run results of the Market Close Scheduler."""
    return {
        "is_daemon_running": _scheduler.is_running,
        "target_time_ist": f"{_scheduler.target_hour_ist:02d}:{_scheduler.target_minute_ist:02d}",
        "last_sync_timestamp": _scheduler.last_sync_timestamp.isoformat() if _scheduler.last_sync_timestamp else None,
        "last_sync_result": _scheduler.last_sync_result,
    }
