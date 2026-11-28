"""Mode B — Deep Stock Intelligence REST Endpoints for ECHO Intelligence."""

import logging
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.core.security import require_role
from backend.app.models.instrument import Instrument
from backend.app.intelligence.schemas import (
    ModeBDeepIntelligenceReport,
    NewsIntelligenceItem,
    FundamentalIntelligence,
    PriceTargetProbability,
)
from backend.app.intelligence.mode_b_deep import ModeBDeepIntelligenceEngine
from backend.app.intelligence.news_engine import DeepNewsIntelligenceEngine
from backend.app.intelligence.fundamental_engine import FundamentalIntelligenceEngine
from backend.app.intelligence.probabilistic_engine import compute_target_probabilities

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/deep-intelligence", tags=["Deep Stock Intelligence (Mode B)"])

_deep_engine = ModeBDeepIntelligenceEngine()
_news_engine = DeepNewsIntelligenceEngine()
_fund_engine = FundamentalIntelligenceEngine()


@router.get("/{instrument_id}", response_model=ModeBDeepIntelligenceReport)
def get_deep_stock_intelligence(
    instrument_id: int = Path(..., description="Internal Instrument ID"),
    provider: Optional[str] = Query(None, description="Optional provider override"),
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("viewer")),
):
    """Execute a comprehensive, multi-layered investigation of a user-selected stock."""
    inst = db.query(Instrument).filter(Instrument.id == instrument_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail=f"Instrument ID {instrument_id} not found.")

    try:
        return _deep_engine.conduct_deep_investigation(
            db=db,
            instrument=inst,
            provider_code=provider,
        )
    except Exception as exc:
        logger.error(f"Deep intelligence error on {inst.symbol}: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/{instrument_id}/probabilities", response_model=List[PriceTargetProbability])
def calculate_custom_target_probabilities(
    instrument_id: int = Path(..., description="Internal Instrument ID"),
    horizon_days: int = Query(30, ge=1, le=365, description="Forward forecast horizon in calendar/trading days"),
    targets: Optional[str] = Query(None, description="Comma-separated target prices, e.g. '1200,1300,1400'"),
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("viewer")),
):
    """Answers: What is the probability that this stock touches or closes beyond specific price targets?"""
    inst = db.query(Instrument).filter(Instrument.id == instrument_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail=f"Instrument ID {instrument_id} not found.")

    # Fetch latest price
    from backend.app.services.candle_service import get_instrument_candles
    candles_resp = get_instrument_candles(db=db, instrument_id=instrument_id, timeframe="1d", limit=50)
    if not candles_resp.candles:
        raise HTTPException(status_code=400, detail="Insufficient candle data to establish reference price.")

    ref_price = float(candles_resp.candles[-1].close)
    parsed_targets = None
    if targets:
        try:
            parsed_targets = [float(t.strip()) for t in targets.split(",") if t.strip()]
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid target price format. Expected comma-separated numbers.")

    return compute_target_probabilities(
        reference_price=ref_price,
        horizon_days=horizon_days,
        custom_targets=parsed_targets,
    )


@router.get("/{instrument_id}/news", response_model=List[NewsIntelligenceItem])
def get_instrument_news_feed(
    instrument_id: int = Path(..., description="Internal Instrument ID"),
    lookback_days: int = Query(90, ge=7, le=365, description="Lookback window in days"),
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("viewer")),
):
    """Retrieve point-in-time verified corporate filings, announcements, and news."""
    inst = db.query(Instrument).filter(Instrument.id == instrument_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail=f"Instrument ID {instrument_id} not found.")

    return _news_engine.get_news_for_instrument(
        symbol=inst.symbol,
        lookback_days=lookback_days,
    )


@router.get("/{instrument_id}/fundamentals", response_model=Optional[FundamentalIntelligence])
def get_instrument_fundamentals(
    instrument_id: int = Path(..., description="Internal Instrument ID"),
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("viewer")),
):
    """Retrieve detailed fundamental health scorecard, financial ratios, and red flags."""
    inst = db.query(Instrument).filter(Instrument.id == instrument_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail=f"Instrument ID {instrument_id} not found.")

    fund = _fund_engine.get_fundamentals(symbol=inst.symbol)
    if not fund:
        raise HTTPException(status_code=404, detail=f"Fundamental profile not indexed for {inst.symbol}.")
    return fund
