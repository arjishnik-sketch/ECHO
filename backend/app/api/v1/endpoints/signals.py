"""Market Signals API Endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, Path
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.signals.schemas import SignalPayload, SignalListResponse, SignalDirection
from backend.app.signals.service import get_instrument_signal, get_universe_signals

router = APIRouter()


@router.get(
    "/signals",
    response_model=SignalListResponse,
    summary="List Cross-Market Signals",
    description="Query explainable deterministic signals across active equities, filterable by exchange and direction.",
)
def list_signals(
    market: Optional[str] = Query(None, description="Filter by exchange code (e.g. NSE, NASDAQ, NYSE)"),
    direction: Optional[SignalDirection] = Query(None, description="Filter by direction ('bullish', 'bearish', 'neutral', 'insufficient_evidence')"),
    timeframe: str = Query("1d", description="Analysis timeframe ('1d', '1wk')"),
    db: Session = Depends(get_db),
) -> SignalListResponse:
    return get_universe_signals(
        db=db,
        market=market,
        direction=direction,
        timeframe=timeframe,
    )


@router.get(
    "/instruments/{instrument_id}/signal",
    response_model=SignalPayload,
    summary="Get Instrument Signal",
    description="Generate explainable multi-factor signal with trend, momentum, relative volume, volatility regime, and analogue support.",
)
def get_signal(
    instrument_id: int = Path(..., description="Unique instrument identifier"),
    timeframe: str = Query("1d", description="Analysis timeframe ('1d', '1wk')"),
    db: Session = Depends(get_db),
) -> SignalPayload:
    return get_instrument_signal(
        db=db,
        instrument_id=instrument_id,
        timeframe=timeframe,
    )
