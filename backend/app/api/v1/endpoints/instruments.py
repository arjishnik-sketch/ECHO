"""Instruments and historical market data API endpoints."""

import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query, Path
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

from backend.app.db.session import get_db
from backend.app.schemas.instrument import InstrumentListResponse, InstrumentRead
from backend.app.schemas.candle import CandlesResponse, QuoteData
from backend.app.schemas.provider import FeedStatus
from backend.app.services.instrument_service import (
    get_instruments,
    get_instrument_by_id,
)
from backend.app.services.candle_service import get_instrument_candles
from backend.app.providers.factory import get_data_provider
from backend.app.core.errors import ResourceNotFoundException

router = APIRouter()


@router.get(
    "/instruments",
    response_model=InstrumentListResponse,
    summary="List Instruments",
    description="Query registered equity, index, and ETF instruments with optional filtering by market exchange or query.",
)
def list_instruments(
    market: Optional[str] = Query(None, description="Filter by exchange code (e.g. NSE, BSE, NASDAQ, NYSE)"),
    query: Optional[str] = Query(None, description="Search query against symbol or instrument name"),
    is_active: Optional[bool] = Query(True, description="Filter active instruments"),
    include_synthetic: bool = Query(False, description="Include synthetic test fixtures"),
    limit: int = Query(50, ge=1, le=200, description="Page limit"),
    offset: int = Query(0, ge=0, description="Offset index"),
    db: Session = Depends(get_db),
) -> InstrumentListResponse:
    total, items = get_instruments(
        db=db,
        market=market,
        query=query,
        is_active=is_active,
        include_synthetic=include_synthetic,
        limit=limit,
        offset=offset,
    )
    return InstrumentListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[InstrumentRead.model_validate(item) for item in items],
    )


@router.get(
    "/instruments/{instrument_id}",
    response_model=InstrumentRead,
    summary="Get Instrument by ID",
    description="Retrieve detailed instrument metadata by its internal ID.",
)
def get_instrument(
    instrument_id: int = Path(..., description="Unique instrument identifier"),
    db: Session = Depends(get_db),
) -> InstrumentRead:
    item = get_instrument_by_id(db, instrument_id)
    return InstrumentRead.model_validate(item)


@router.get(
    "/instruments/{instrument_id}/candles",
    response_model=CandlesResponse,
    summary="Get OHLCV Candlesticks",
    description=(
        "Retrieve historical candlestick records with UTC normalized timestamps. "
        "Returns explicit data freshness metadata indicating whether feed is delayed or historical."
    ),
)
def get_candles(
    instrument_id: int = Path(..., description="Unique instrument identifier"),
    timeframe: str = Query("1d", description="Candle timeframe interval ('1d', '1h', '15m', etc.)"),
    start_date: Optional[datetime] = Query(None, description="Start date filter in UTC (ISO 8601)"),
    end_date: Optional[datetime] = Query(None, description="End date filter in UTC (ISO 8601)"),
    limit: int = Query(500, ge=1, le=2000, description="Max candle count"),
    provider: Optional[str] = Query(None, description="Explicit provider override ('samco', 'yfinance')"),
    db: Session = Depends(get_db),
) -> CandlesResponse:
    return get_instrument_candles(
        db=db,
        instrument_id=instrument_id,
        timeframe=timeframe,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        provider_code=provider,
    )


@router.get(
    "/instruments/{instrument_id}/quote",
    response_model=QuoteData,
    summary="Get Latest Price Snapshot",
    description="Retrieve latest price quote snapshot with provider provenance and timeliness disclosure.",
)
def get_quote(
    instrument_id: int = Path(..., description="Unique instrument identifier"),
    provider: Optional[str] = Query(None, description="Explicit provider override ('samco', 'yfinance')"),
    db: Session = Depends(get_db),
) -> QuoteData:
    inst = get_instrument_by_id(db, instrument_id)
    target_code = (provider or settings.ECHO_DATA_PROVIDER).lower()

    # Handle global instruments requested with Samco
    if target_code == "samco" and inst.exchange_code.upper() not in ["NSE", "BSE"]:
        logger.info(f"Global exchange '{inst.exchange_code}' requested with Samco; routing to Yahoo Finance fallback.")
        y_provider = get_data_provider("yfinance")
        quote = y_provider.get_latest_quote(inst.symbol, inst.exchange_code)
        if not quote:
            raise ResourceNotFoundException("Quote", inst.symbol)
        quote.data_provider = f"yfinance (Global Fallback for {inst.exchange_code})"
        quote.provider = quote.data_provider
        return quote

    prov_instance = get_data_provider(target_code)
    quote = prov_instance.get_latest_quote(inst.symbol, inst.exchange_code)

    if not quote:
        # If Samco selected but unconfigured or offline, fall back cleanly to Yahoo Finance with honest label
        if target_code == "samco":
            y_prov = get_data_provider("yfinance")
            quote = y_prov.get_latest_quote(inst.symbol, inst.exchange_code)
            if quote:
                quote.data_provider = "yfinance (Samco Unavailable Fallback)"
                quote.provider = quote.data_provider
                quote.feed_mode = FeedStatus.DELAYED
                return quote
        raise ResourceNotFoundException("Quote", inst.symbol)

    return quote
