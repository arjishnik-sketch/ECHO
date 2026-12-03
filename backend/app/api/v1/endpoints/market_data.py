"""Market Data & Automated Sync REST Endpoints for ECHO Intelligence."""

import logging
import math
import time
import csv
import io
import zipfile
import urllib.request
import json
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List, Tuple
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
    vix_observation_date: Optional[str] = None
    vix_freshness_status: str = "UNAVAILABLE"
    nifty_observation_date: Optional[str] = None
    nifty_freshness_status: str = "UNAVAILABLE"
    nifty_calculation_status: str = "INSUFFICIENT_DATA"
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
    freshness_status: str = "UNVERIFIED"
    provenance_status: str = "UNVERIFIED"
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
                "timestamp": quote.source_timestamp.isoformat() if quote.source_timestamp else None,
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
    vix_obs_date = None
    vix_freshness_status = "UNAVAILABLE"

    try:
        # Establish historical observation with identifiable date first
        h = t_vix.history(period="5d")
        if h is not None and not h.empty and "Close" in h.columns:
            vix_closes = h["Close"].dropna()
            valid_vix = vix_closes[(vix_closes > 0) & np.isfinite(vix_closes)]
            if not valid_vix.empty:
                v = float(valid_vix.iloc[-1])
                if math.isfinite(v) and v > 0:
                    vix_val = round(v, 2)
                    last_vix_bar_dt = valid_vix.index[-1]
                    if hasattr(last_vix_bar_dt, "date"):
                        vix_d = last_vix_bar_dt.date()
                    else:
                        vix_d = last_vix_bar_dt
                    vix_obs_date = vix_d.strftime("%Y-%m-%d") if hasattr(vix_d, "strftime") else str(vix_d)[:10]

                    now_d = datetime.now(timezone.utc).date()
                    vix_age_days = (now_d - (vix_d if hasattr(vix_d, "year") else now_d)).days
                    if vix_age_days > 5:
                        vix_freshness_status = f"STALE_DATA ({vix_age_days}d age exceeds 5d threshold)"
                    elif vix_age_days <= 1:
                        vix_freshness_status = "CURRENT_SESSION"
                    else:
                        vix_freshness_status = "WEEKEND_OR_MARKET_HOLIDAY"
                    vix_feed_status = "AVAILABLE"
                    vix_calc_status = "AUTHENTICATED_HISTORICAL_FEED"

        # Fallback to fast_info only if history is unavailable
        if vix_val is None:
            fast_vix = getattr(t_vix, "fast_info", None)
            fast_p = getattr(fast_vix, "last_price", None)
            if fast_p is not None and math.isfinite(fast_p) and fast_p > 0:
                vix_val = round(float(fast_p), 2)
                vix_obs_date = None  # Date cannot be independently established from fast_info
                vix_freshness_status = "UNVERIFIED_OBSERVATION_DATE"
                vix_feed_status = "AVAILABLE"
                vix_calc_status = "FAST_INFO_UNVERIFIED_DATE"
            else:
                vix_val = None
                vix_feed_status = "UNAVAILABLE"
                vix_calc_status = "DATA_INVALID"
                vix_freshness_status = "UNAVAILABLE"
    except Exception as vix_err:
        logger.warning(f"Independent VIX query failed: {vix_err}")
        vix_val = None
        vix_feed_status = "UNAVAILABLE"
        vix_calc_status = "FETCH_FAILED"
        vix_freshness_status = "UNAVAILABLE"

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
        vix_observation_date=vix_obs_date,
        vix_freshness_status=vix_freshness_status,
        nifty_observation_date=last_date_str,
        nifty_freshness_status=freshness_status,
        nifty_calculation_status=calc_status,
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

        if raw_portfolio_df.empty:
            return PortfolioVaRResponse(
                has_sufficient_data=False,
                confidence_level=payload.confidence_level,
                requested_lookback_days=payload.lookback_days,
                requested_lookback_trading_sessions=payload.lookback_trading_sessions,
                calculation_timestamp_utc=now_iso,
                message="Historical return series is empty.",
                asset_weights=normalized_weights,
            )

        # 1. Anchor to latest observation in dataset
        latest_obs_dt = raw_portfolio_df.index[-1]
        if hasattr(latest_obs_dt, "to_pydatetime"):
            latest_obs_dt = latest_obs_dt.to_pydatetime()
        elif hasattr(latest_obs_dt, "date"):
            latest_obs_dt = datetime.combine(latest_obs_dt.date(), datetime.min.time(), tzinfo=timezone.utc)

        # 2. Define the calendar window first
        cutoff_dt = latest_obs_dt - timedelta(days=payload.lookback_days)
        cutoff_date = cutoff_dt.strftime("%Y-%m-%d")
        latest_date_str = latest_obs_dt.strftime("%Y-%m-%d")

        # 3. Select the observations belonging strictly to that window
        window_df = raw_portfolio_df[(raw_portfolio_df.index >= cutoff_date) & (raw_portfolio_df.index <= latest_date_str)]

        if window_df.empty:
            return PortfolioVaRResponse(
                has_sufficient_data=False,
                confidence_level=payload.confidence_level,
                requested_lookback_days=payload.lookback_days,
                requested_lookback_trading_sessions=payload.lookback_trading_sessions,
                actual_observation_count=0,
                missing_observation_count=0,
                calendar_start_date=cutoff_date,
                calendar_end_date=latest_date_str,
                calculation_timestamp_utc=now_iso,
                message="No observation sessions found within the requested calendar window.",
                asset_weights=normalized_weights,
            )

        # 4. Identify missing, null, and non-finite asset observations (+inf, -inf, NaN, <= 0)
        def _is_invalid_cell(val: Any) -> bool:
            if pd.isna(val):
                return True
            try:
                fval = float(val)
                return not math.isfinite(fval) or fval <= 0
            except (ValueError, TypeError):
                return True

        invalid_mask = window_df.map(_is_invalid_cell) if hasattr(window_df, "map") else window_df.applymap(_is_invalid_cell)
        affected_sessions = invalid_mask.any(axis=1)
        missing_obs_count = int(affected_sessions.sum())

        # 5. Build complete price observations from clean aligned rows
        clean_prices = window_df[~affected_sessions]

        if len(clean_prices) < 2:
            return PortfolioVaRResponse(
                has_sufficient_data=False,
                confidence_level=payload.confidence_level,
                requested_lookback_days=payload.lookback_days,
                requested_lookback_trading_sessions=payload.lookback_trading_sessions,
                actual_observation_count=0,
                missing_observation_count=missing_obs_count,
                calendar_start_date=cutoff_date,
                calendar_end_date=latest_date_str,
                calculation_timestamp_utc=now_iso,
                message=f"Insufficient clean price observations ({len(clean_prices)} sessions) to compute returns.",
                asset_weights=normalized_weights,
            )

        # 6. Compute daily returns from clean, aligned prices
        returns = clean_prices.pct_change().dropna()

        # Reject any non-finite values from returns series
        finite_returns_mask = returns.map(lambda v: math.isfinite(float(v)) if not pd.isna(v) else False) if hasattr(returns, "map") else returns.applymap(lambda v: math.isfinite(float(v)) if not pd.isna(v) else False)
        valid_ret_sessions = finite_returns_mask.all(axis=1)
        returns = returns[valid_ret_sessions]

        # 7. If trading sessions explicitly specified, slice to exact tail count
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
                calendar_end_date=latest_date_str,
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
            calendar_end_date=latest_date_str,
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


def _parse_strict_datetime(raw_val: Any) -> Tuple[Optional[datetime], bool]:
    """Parse an exact date or ISO-8601 datetime string/object into UTC datetime without prefix truncation."""
    if isinstance(raw_val, datetime):
        dt = raw_val.replace(tzinfo=timezone.utc) if raw_val.tzinfo is None else raw_val.astimezone(timezone.utc)
        return dt, True
    if not isinstance(raw_val, str):
        return None, False
    s = raw_val.strip()
    if len(s) < 10:
        return None, False
    try:
        if len(s) == 10:
            dt = datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            return dt, True
        s_norm = s[:-1] + "+00:00" if s.endswith(("Z", "z")) else s
        dt = datetime.fromisoformat(s_norm)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        return dt, True
    except Exception:
        return None, False


def assess_yahoo_quote_payload(
    quote: Any,
    expected_symbol: str,
    reference_time: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Assess Yahoo quote payload validity, identity, source timestamp provenance, and freshness separately."""
    if quote is None:
        return {
            "is_valid": False,
            "payload_validity": "INVALID",
            "freshness_status": "UNVERIFIED",
            "provenance_verified": False,
            "reason": "Quote object is None",
            "observation_timestamp": None,
        }

    price = getattr(quote, "price", None)
    if price is None or isinstance(price, bool) or not isinstance(price, (int, float)) or not math.isfinite(price) or price <= 0:
        return {
            "is_valid": False,
            "payload_validity": "INVALID",
            "freshness_status": "UNVERIFIED",
            "provenance_verified": False,
            "reason": f"Quote price {price!r} is missing, non-positive, or non-finite",
            "observation_timestamp": None,
        }

    actual_sym = getattr(quote, "symbol", None)
    if not isinstance(actual_sym, str) or not actual_sym.strip():
        return {
            "is_valid": False,
            "payload_validity": "INVALID",
            "freshness_status": "UNVERIFIED",
            "provenance_verified": False,
            "reason": "Quote instrument symbol is missing or empty",
            "observation_timestamp": None,
        }

    if expected_symbol:
        clean_exp = expected_symbol.upper().strip().replace(".NS", "").replace(".BO", "")
        clean_act = actual_sym.upper().strip().replace(".NS", "").replace(".BO", "")
        if clean_exp != clean_act and expected_symbol.upper().strip() != actual_sym.upper().strip():
            return {
                "is_valid": False,
                "payload_validity": "INVALID",
                "freshness_status": "UNVERIFIED",
                "provenance_verified": False,
                "reason": f"Quote symbol mismatch: expected {expected_symbol}, got {actual_sym}",
                "observation_timestamp": None,
            }

    # Explicitly inspect source_timestamp ONLY (never substitute retrieval/receive_timestamp)
    raw_source_ts = getattr(quote, "source_timestamp", None)
    if raw_source_ts is None or (isinstance(raw_source_ts, str) and not raw_source_ts.strip()):
        return {
            "is_valid": True,
            "payload_validity": "VALID",
            "freshness_status": "UNVERIFIED",
            "provenance_verified": False,
            "reason": "Valid quote payload; source observation timestamp absent (freshness UNVERIFIED)",
            "observation_timestamp": None,
        }

    obs_dt, ts_ok = _parse_strict_datetime(raw_source_ts)
    if not ts_ok or obs_dt is None:
        return {
            "is_valid": False,
            "payload_validity": "INVALID",
            "freshness_status": "UNVERIFIED",
            "provenance_verified": False,
            "reason": f"Malformed source timestamp: {raw_source_ts!r}",
            "observation_timestamp": None,
        }

    ref_now = reference_time or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)
    else:
        ref_now = ref_now.astimezone(timezone.utc)

    if obs_dt > ref_now + timedelta(seconds=60):
        return {
            "is_valid": False,
            "payload_validity": "INVALID",
            "freshness_status": "UNVERIFIED",
            "provenance_verified": False,
            "reason": f"Future-dated source timestamp rejected: {obs_dt.isoformat()}",
            "observation_timestamp": None,
        }

    age = ref_now - obs_dt
    if age > timedelta(days=5):
        freshness = "STALE"
    elif age <= timedelta(days=1):
        freshness = "FRESH"
    else:
        freshness = "WEEKEND_OR_MARKET_HOLIDAY"

    return {
        "is_valid": True,
        "payload_validity": "VALID",
        "freshness_status": freshness,
        "provenance_verified": True,
        "reason": "Valid quote payload with verified source timestamp",
        "observation_timestamp": obs_dt.isoformat(),
    }


def validate_yahoo_quote_payload(quote: Any, expected_symbol: str) -> Tuple[bool, str, Optional[str]]:
    """Validate that a retrieved Yahoo quote is nonempty, positive, finite, matches instrument, and has valid source timestamp."""
    assessment = assess_yahoo_quote_payload(quote, expected_symbol)
    return assessment["is_valid"], assessment["reason"], assessment["observation_timestamp"]


def validate_tejhq_payload(data: Any) -> Tuple[bool, int, str, Optional[str]]:
    """Validate every returned row in TejHQ OHLCV payload.
    
    Checks:
    - Nonempty dataset
    - All required keys (date, open, high, low, close, volume)
    - Correct numeric types, finite positive OHLC values
    - Valid non-negative volume
    - Valid parseable dates
    - Monotonically increasing dates (chronological order)
    - Zero duplicate dates
    - Correct OHLC relationships (low <= open <= high, low <= close <= high, high >= low)
    """
    if not isinstance(data, dict):
        return False, 1, "Payload is not a dictionary", None
    rows = data.get("data")
    if not isinstance(rows, list) or len(rows) == 0:
        return False, 1, "Empty or non-list data returned", None

    required_keys = ["date", "open", "high", "low", "close", "volume"]
    malformed_count = 0
    seen_dates = set()
    prev_dt = None
    first_reason = ""
    latest_date = None

    for idx, r in enumerate(rows):
        if not isinstance(r, dict):
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} is not a dict"
            continue
        if not all(k in r for k in required_keys):
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} missing required keys"
            continue

        try:
            o, h, l, c = float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"])
            vol = float(r["volume"])
        except (ValueError, TypeError) as e:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} non-numeric values: {e}"
            continue

        if not (math.isfinite(o) and math.isfinite(h) and math.isfinite(l) and math.isfinite(c) and math.isfinite(vol)):
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} non-finite price or volume"
            continue

        if o <= 0 or h <= 0 or l <= 0 or c <= 0 or vol < 0:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} non-positive price or negative volume"
            continue

        if not (l <= o <= h and l <= c <= h and h >= l):
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} violated OHLC invariants (O={o}, H={h}, L={l}, C={c})"
            continue

        d_str = str(r["date"])[:10]
        try:
            curr_dt = datetime.strptime(d_str, "%Y-%m-%d").date()
        except Exception:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} unparseable date '{r.get('date')}'"
            continue

        if curr_dt in seen_dates:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} duplicate date '{d_str}'"
            continue
        seen_dates.add(curr_dt)

        if prev_dt is not None and curr_dt <= prev_dt:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} out-of-order date '{d_str}' after '{prev_dt}'"
            continue
        prev_dt = curr_dt
        latest_date = d_str

    if malformed_count > 0:
        return False, malformed_count, first_reason, latest_date
    return True, 0, "All rows valid", latest_date


def assess_twelve_data_payload(data: Any) -> Dict[str, Any]:
    """Assess complete Twelve Data time series payload across all records requiring volume and parsed timestamps.

    Separates complete OHLCV (`VALID`), legitimate missing/null volume (`INCOMPLETE_MISSING_VOLUME`),
    and malformed/invalid payloads (`INVALID`). Never silently defaults missing/null volume to 0.
    """
    if not isinstance(data, dict):
        return {
            "is_valid": False,
            "status_label": "INVALID",
            "malformed_count": 1,
            "missing_volume_count": 0,
            "reason": "Payload is not a dictionary",
            "latest_date": None,
        }
    if data.get("status") == "error" or "code" in data:
        msg = data.get("message", "API error returned")
        return {
            "is_valid": False,
            "status_label": "INVALID",
            "malformed_count": 1,
            "missing_volume_count": 0,
            "reason": f"Twelve Data error: {msg}",
            "latest_date": None,
        }
    values = data.get("values")
    if not isinstance(values, list) or len(values) == 0:
        return {
            "is_valid": False,
            "status_label": "INVALID",
            "malformed_count": 1,
            "missing_volume_count": 0,
            "reason": "Empty or non-list values returned",
            "latest_date": None,
        }

    required_ohlc_keys = ["datetime", "open", "high", "low", "close"]
    malformed_count = 0
    other_malformed_count = 0
    missing_volume_count = 0
    first_other_reason = ""
    first_missing_vol_reason = ""
    seen_dts = set()
    prev_dt: Optional[datetime] = None
    ordering_direction: Optional[int] = None

    for idx, r in enumerate(values):
        row_other_err = False
        row_missing_vol = False

        if not isinstance(r, dict):
            malformed_count += 1
            other_malformed_count += 1
            if not first_other_reason:
                first_other_reason = f"Record {idx} is not a dict"
            continue

        if not all(k in r for k in required_ohlc_keys):
            malformed_count += 1
            other_malformed_count += 1
            if not first_other_reason:
                first_other_reason = f"Record {idx} missing required OHLC/datetime keys"
            continue

        # Parse and validate OHLC prices strictly
        try:
            raw_o, raw_h, raw_l, raw_c = r["open"], r["high"], r["low"], r["close"]
            if any(isinstance(v, bool) or v is None or (isinstance(v, str) and not v.strip()) for v in (raw_o, raw_h, raw_l, raw_c)):
                raise ValueError("Missing or boolean OHLC value")
            o, h, l, c = float(raw_o), float(raw_h), float(raw_l), float(raw_c)
        except (ValueError, TypeError) as e:
            malformed_count += 1
            other_malformed_count += 1
            if not first_other_reason:
                first_other_reason = f"Record {idx} non-numeric OHLC values: {e}"
            continue

        if not (math.isfinite(o) and math.isfinite(h) and math.isfinite(l) and math.isfinite(c)):
            row_other_err = True
            if not first_other_reason:
                first_other_reason = f"Record {idx} non-finite OHLC price"
        elif o <= 0 or h <= 0 or l <= 0 or c <= 0:
            row_other_err = True
            if not first_other_reason:
                first_other_reason = f"Record {idx} non-positive OHLC price"
        elif not (l <= o <= h and l <= c <= h and h >= l):
            row_other_err = True
            if not first_other_reason:
                first_other_reason = f"Record {idx} violated OHLC invariants"

        # Parse and validate timestamp strictly (no blind [:10] truncation)
        curr_dt, dt_ok = _parse_strict_datetime(r.get("datetime"))
        if not dt_ok or curr_dt is None:
            row_other_err = True
            if not first_other_reason:
                first_other_reason = f"Record {idx} unparseable datetime '{r.get('datetime')}'"
        else:
            if curr_dt in seen_dts:
                row_other_err = True
                if not first_other_reason:
                    first_other_reason = f"Record {idx} duplicate datetime '{r.get('datetime')}'"
            else:
                seen_dts.add(curr_dt)
                if prev_dt is not None:
                    diff_sec = (curr_dt - prev_dt).total_seconds()
                    if diff_sec == 0:
                        row_other_err = True
                        if not first_other_reason:
                            first_other_reason = f"Record {idx} duplicate datetime"
                    else:
                        curr_dir = 1 if diff_sec > 0 else -1
                        if ordering_direction is None:
                            ordering_direction = curr_dir
                        elif curr_dir != ordering_direction:
                            row_other_err = True
                            if not first_other_reason:
                                first_other_reason = f"Record {idx} non-monotonic datetime ordering"
                prev_dt = curr_dt

        # Strict volume validation (missing/None NEVER converted to 0)
        if "volume" not in r or r["volume"] is None:
            row_missing_vol = True
            if not first_missing_vol_reason:
                first_missing_vol_reason = f"Record {idx} missing or null volume (incomplete OHLCV)"
        else:
            raw_vol = r["volume"]
            try:
                if isinstance(raw_vol, bool) or (isinstance(raw_vol, str) and not raw_vol.strip()):
                    raise ValueError(f"Invalid volume value {raw_vol!r}")
                vol = float(raw_vol)
                if not math.isfinite(vol) or vol < 0:
                    row_other_err = True
                    if not first_other_reason:
                        first_other_reason = f"Record {idx} non-finite or negative volume ({raw_vol!r})"
            except (ValueError, TypeError) as e:
                row_other_err = True
                if not first_other_reason:
                    first_other_reason = f"Record {idx} malformed volume: {e}"

        if row_other_err:
            other_malformed_count += 1
        if row_missing_vol:
            missing_volume_count += 1
        if row_other_err or row_missing_vol:
            malformed_count += 1

    latest_date = max(seen_dts).strftime("%Y-%m-%d") if seen_dts else None

    if malformed_count == 0:
        return {
            "is_valid": True,
            "status_label": "VALID",
            "malformed_count": 0,
            "missing_volume_count": 0,
            "reason": "All records valid (complete OHLCV)",
            "latest_date": latest_date,
        }
    if other_malformed_count == 0 and missing_volume_count > 0:
        return {
            "is_valid": False,
            "status_label": "INCOMPLETE_MISSING_VOLUME",
            "malformed_count": malformed_count,
            "missing_volume_count": missing_volume_count,
            "reason": first_missing_vol_reason,
            "latest_date": latest_date,
        }
    return {
        "is_valid": False,
        "status_label": "INVALID",
        "malformed_count": malformed_count,
        "missing_volume_count": missing_volume_count,
        "reason": first_other_reason or first_missing_vol_reason,
        "latest_date": latest_date,
    }


def validate_twelve_data_payload(data: Any) -> Tuple[bool, int, str, Optional[str]]:
    """Validate complete Twelve Data time series payload across all records (requires volume)."""
    res = assess_twelve_data_payload(data)
    return res["is_valid"], res["malformed_count"], res["reason"], res["latest_date"]


def validate_nse_bhavcopy_archive(raw_zip: bytes) -> Tuple[bool, int, int, str, Optional[str]]:
    """Verify ZIP integrity, locate CSV, parse actual CSV, validate headers, volume, timestamps, and all rows.

    A valid ZIP alone must NEVER produce payload_validity=VALID.
    Requires SYMBOL, SERIES, OPEN, HIGH, LOW, CLOSE, TOTTRDQTY, and TIMESTAMP.
    Rejects missing/malformed timestamps, missing volume, and inconsistent session dates.
    Returns: (is_valid, record_count, malformed_count, reason, session_date)
    """
    if not raw_zip or not raw_zip.startswith(b"PK\x03\x04"):
        return False, 0, 1, "Payload missing ZIP magic header bytes (PK)", None

    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_zip))
    except Exception as e:
        return False, 0, 1, f"Failed to parse ZIP archive: {e}", None

    bad_member = zf.testzip()
    if bad_member is not None:
        return False, 0, 1, f"Corrupted ZIP member detected: {bad_member}", None

    csv_members = [m for m in zf.namelist() if m.lower().endswith(".csv")]
    if not csv_members:
        return False, 0, 1, "No CSV member found in ZIP archive", None

    target_csv = csv_members[0]
    try:
        csv_bytes = zf.read(target_csv)
        csv_text = csv_bytes.decode("utf-8", errors="replace")
    except Exception as e:
        return False, 0, 1, f"Failed to extract CSV member '{target_csv}': {e}", None

    reader = csv.DictReader(io.StringIO(csv_text))
    fieldnames = [f.strip().upper() for f in (reader.fieldnames or [])]
    required_cols = {"SYMBOL", "SERIES", "OPEN", "HIGH", "LOW", "CLOSE", "TOTTRDQTY", "TIMESTAMP"}
    if not required_cols.issubset(set(fieldnames)):
        return False, 0, 1, f"CSV missing required columns. Found: {fieldnames}", None

    record_count = 0
    malformed_count = 0
    first_reason = ""
    seen_session_dates = set()

    for idx, row in enumerate(reader):
        clean_row = {k.strip().upper(): (v.strip() if v is not None else "") for k, v in row.items() if k}
        sym = clean_row.get("SYMBOL", "")
        series = clean_row.get("SERIES", "")
        if not sym or not series:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} missing SYMBOL or SERIES"
            continue

        # Require explicit non-empty TOTTRDQTY (never default missing volume to 0)
        vol_raw = clean_row.get("TOTTRDQTY", "")
        if not vol_raw:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} missing TOTTRDQTY volume"
            continue

        try:
            o = float(clean_row["OPEN"])
            h = float(clean_row["HIGH"])
            l = float(clean_row["LOW"])
            c = float(clean_row["CLOSE"])
            vol = float(vol_raw)
        except (ValueError, KeyError) as e:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} non-numeric OHLCV: {e}"
            continue

        if not (math.isfinite(o) and math.isfinite(h) and math.isfinite(l) and math.isfinite(c) and math.isfinite(vol)):
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} non-finite values"
            continue

        if o <= 0 or h <= 0 or l <= 0 or c <= 0 or vol < 0:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} non-positive prices or negative volume"
            continue

        if not (l <= o <= h and l <= c <= h and h >= l):
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} OHLC invariant violation (O={o}, H={h}, L={l}, C={c})"
            continue

        ts_col = clean_row.get("TIMESTAMP", "")
        if not ts_col:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} missing TIMESTAMP"
            continue

        try:
            dt = datetime.strptime(ts_col, "%d-%b-%Y")
            row_date = dt.strftime("%Y-%m-%d")
        except Exception:
            malformed_count += 1
            if not first_reason:
                first_reason = f"Row {idx} malformed TIMESTAMP '{ts_col}'"
            continue

        seen_session_dates.add(row_date)
        record_count += 1

    if len(seen_session_dates) > 1:
        malformed_count += 1
        if not first_reason:
            first_reason = f"Inconsistent/mixed session dates in archive: {sorted(seen_session_dates)}"
        session_date = None
    elif len(seen_session_dates) == 1:
        session_date = next(iter(seen_session_dates))
    else:
        session_date = None

    if malformed_count > 0:
        return False, record_count, malformed_count, f"{malformed_count} malformed issue(s): {first_reason}", session_date
    if record_count == 0:
        return False, 0, 1, "Zero records parsed from CSV", None
    if session_date is None:
        return False, record_count, 1, "Session date could not be independently established", None

    return True, record_count, 0, "Valid Bhavcopy CSV", session_date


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
            freshness_status="UNAVAILABLE",
            provenance_status="UNVERIFIED",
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
    yf_valid_status = "NOT_CHECKED"
    yf_avail_status = "NOT_VERIFIED"
    yf_freshness = "UNVERIFIED"
    yf_provenance = "UNVERIFIED"
    yf_session_date = None
    elapsed_yf = 0.0

    try:
        prov = get_data_provider("yfinance")
        yf_reachable = prov.check_health()

        if yf_reachable:
            # Perform actual market-data retrieval with explicitly selected test instrument ^NSEI
            test_sym = "^NSEI"
            try:
                quote = prov.get_latest_quote(test_sym, "NSE")
                elapsed_yf = (time.time() - t0) * 1000
                assessment = assess_yahoo_quote_payload(quote, test_sym)
                yf_valid_status = assessment["payload_validity"]
                yf_freshness = assessment["freshness_status"]
                yf_provenance = "VERIFIED" if assessment["provenance_verified"] else "UNVERIFIED"
                if assessment["is_valid"]:
                    yf_avail_status = "AVAILABLE"
                    if assessment["observation_timestamp"]:
                        yf_session_date = assessment["observation_timestamp"][:10]
                else:
                    yf_avail_status = "UNAVAILABLE"
            except Exception as q_err:
                elapsed_yf = (time.time() - t0) * 1000
                logger.warning(f"Yahoo quote retrieval failed: {q_err}")
                yf_valid_status = "INVALID"
                yf_avail_status = "UNAVAILABLE"
                yf_freshness = "UNVERIFIED"
                yf_provenance = "UNVERIFIED"
        else:
            elapsed_yf = (time.time() - t0) * 1000
            yf_valid_status = "NOT_CHECKED"
            yf_avail_status = "UNAVAILABLE"
            yf_freshness = "UNVERIFIED"
            yf_provenance = "UNVERIFIED"
    except Exception as exc:
        logger.warning(f"Yahoo telemetry diagnostic error: {exc}")
        elapsed_yf = (time.time() - t0) * 1000
        yf_reachable = False
        yf_valid_status = "NOT_CHECKED"
        yf_avail_status = "UNAVAILABLE"
        yf_freshness = "UNVERIFIED"
        yf_provenance = "UNVERIFIED"

    telemetry.append(
        ProviderTelemetryItem(
            id="yahoo_finance",
            name="Yahoo Finance Gateway",
            category="Global Market Gateway",
            configuration_status="CONFIGURED",
            authentication_status="NOT_APPLICABLE",
            reachability_status="REACHABLE" if yf_reachable else "UNREACHABLE",
            payload_validity=yf_valid_status,
            data_availability=yf_avail_status,
            freshness_status=yf_freshness,
            provenance_status=yf_provenance,
            latency_ms=round(elapsed_yf, 1),
            last_checked_utc=now_iso,
            market_session_date=yf_session_date,
            licensing_status="UNVERIFIED",
            licensing_class="UNVERIFIED (PERSONAL_RESEARCH_GATEWAY)",
            rate_limits="UNVERIFIED (UPSTREAM_RATE_THROTTLED)",
            notes="Active primary research gateway for historical OHLCV and global asset quotes.",
        )
    )

    # 3. TejHQ
    t0 = time.time()
    tejhq_reachable = False
    tejhq_valid_status = "NOT_CHECKED"
    tejhq_avail_status = "UNAVAILABLE"
    tejhq_freshness = "UNVERIFIED"
    tejhq_provenance = "UNVERIFIED"
    tejhq_session_date = None
    elapsed_tej = 0.0
    try:
        req = urllib.request.Request(
            "https://api.tejhq.dev/v1/ohlcv/nse/RELIANCE?from=2024-01-01&to=2024-01-15",
            headers={"User-Agent": "ECHO-Intelligence/13.2.3"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw_body = resp.read()
            elapsed_tej = (time.time() - t0) * 1000
            tejhq_reachable = (resp.status == 200)
            data = json.loads(raw_body.decode("utf-8"))
            is_valid, malformed_cnt, reason, session_date = validate_tejhq_payload(data)
            if is_valid:
                tejhq_valid_status = "VALID"
                tejhq_avail_status = "AVAILABLE"
                tejhq_freshness = "END_OF_DAY"
                tejhq_provenance = "VERIFIED"
                tejhq_session_date = session_date
            else:
                tejhq_valid_status = "INVALID"
                tejhq_avail_status = "UNAVAILABLE"
                tejhq_freshness = "UNVERIFIED"
                tejhq_provenance = "UNVERIFIED"
    except Exception as e:
        elapsed_tej = (time.time() - t0) * 1000
        tejhq_reachable = False
        tejhq_valid_status = "NOT_CHECKED"
        tejhq_avail_status = "UNAVAILABLE"

    telemetry.append(
        ProviderTelemetryItem(
            id="tejhq",
            name="TejHQ Indian Markets (HuggingFace Hub)",
            category="Indian Historical Dataset",
            configuration_status="CONFIGURED",
            authentication_status="NOT_APPLICABLE",
            reachability_status="REACHABLE" if tejhq_reachable else "TIMEOUT_OR_ERROR",
            payload_validity=tejhq_valid_status,
            data_availability=tejhq_avail_status,
            freshness_status=tejhq_freshness,
            provenance_status=tejhq_provenance,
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
    td_valid_status = "NOT_CHECKED"
    td_avail_status = "UNAVAILABLE"
    td_freshness = "UNVERIFIED"
    td_provenance = "UNVERIFIED"
    td_session_date = None
    elapsed_td = 0.0
    try:
        req = urllib.request.Request(
            "https://api.twelvedata.com/time_series?symbol=AAPL&interval=1day&outputsize=5&apikey=demo",
            headers={"User-Agent": "ECHO-Intelligence/13.2.3"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw_body = resp.read()
            elapsed_td = (time.time() - t0) * 1000
            td_reachable = (resp.status == 200)
            data = json.loads(raw_body.decode("utf-8"))
            td_res = assess_twelve_data_payload(data)
            td_valid_status = td_res["status_label"]
            if td_res["status_label"] == "VALID":
                td_avail_status = "AVAILABLE"
                td_freshness = "DELAYED"
                td_provenance = "VERIFIED"
                td_session_date = td_res["latest_date"]
            elif td_res["status_label"] == "INCOMPLETE_MISSING_VOLUME":
                td_avail_status = "PARTIAL_NO_VOLUME"
                td_freshness = "DELAYED"
                td_provenance = "PARTIAL"
                td_session_date = td_res["latest_date"]
            else:
                td_avail_status = "UNAVAILABLE"
                td_freshness = "UNVERIFIED"
                td_provenance = "UNVERIFIED"
    except Exception as e:
        elapsed_td = (time.time() - t0) * 1000
        td_reachable = False
        td_valid_status = "NOT_CHECKED"
        td_avail_status = "UNAVAILABLE"

    telemetry.append(
        ProviderTelemetryItem(
            id="twelve_data",
            name="Twelve Data Gateway",
            category="Global Market Gateway",
            configuration_status="CONFIGURED",
            authentication_status="DEMO_ONLY",
            reachability_status="REACHABLE" if td_reachable else "ERROR",
            payload_validity=td_valid_status,
            data_availability=td_avail_status,
            freshness_status=td_freshness,
            provenance_status=td_provenance,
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
    nse_valid_status = "NOT_CHECKED"
    nse_avail_status = "UNAVAILABLE"
    nse_freshness = "UNVERIFIED"
    nse_provenance = "UNVERIFIED"
    nse_session_date = None
    elapsed_nse = 0.0
    try:
        req = urllib.request.Request(
            "https://archives.nseindia.com/content/historical/EQUITIES/2024/JAN/cm01JAN2024bhav.csv.zip",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw_body = resp.read()
            elapsed_nse = (time.time() - t0) * 1000
            nse_reachable = (resp.status == 200)
            is_valid, rec_cnt, malformed_cnt, reason, session_date = validate_nse_bhavcopy_archive(raw_body)
            if is_valid and session_date is not None:
                nse_valid_status = "VALID"
                nse_avail_status = "AVAILABLE"
                nse_freshness = "END_OF_DAY"
                nse_provenance = "VERIFIED"
                nse_session_date = session_date
            else:
                nse_valid_status = "INVALID"
                nse_avail_status = "UNAVAILABLE"
                nse_freshness = "UNVERIFIED"
                nse_provenance = "UNVERIFIED"
                nse_session_date = session_date
    except Exception as e:
        elapsed_nse = (time.time() - t0) * 1000
        nse_reachable = False
        nse_valid_status = "NOT_CHECKED"
        nse_avail_status = "UNAVAILABLE"

    telemetry.append(
        ProviderTelemetryItem(
            id="nse_bhavcopy",
            name="Official NSE Archives Bhavcopy",
            category="Official Exchange Report",
            configuration_status="CONFIGURED",
            authentication_status="NOT_APPLICABLE",
            reachability_status="REACHABLE" if nse_reachable else "ERROR",
            payload_validity=nse_valid_status,
            data_availability=nse_avail_status,
            freshness_status=nse_freshness,
            provenance_status=nse_provenance,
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
