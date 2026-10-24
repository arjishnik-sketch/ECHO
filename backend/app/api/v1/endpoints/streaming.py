"""Streaming and live indicator API endpoints."""

import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.core.security import require_role
from backend.app.models.streaming import RealtimeQuote
from backend.app.schemas.streaming import (
    StreamingStatusResponse,
    SubscriptionRequest,
    SubscriptionResponse,
    SubscriptionItemRead,
    RealtimeQuoteRead,
    LiveIndicatorRead,
)
from backend.app.streaming.manager import MarketDataStreamingManager
from backend.app.indicators.engine import LiveIndicatorEngine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/streaming", tags=["Real-Time Streaming & Live Indicators"])


@router.get("/status", response_model=StreamingStatusResponse)
def get_streaming_status(
    _auth=Depends(require_role("viewer")),
) -> StreamingStatusResponse:
    """Inspect streaming service health, operational state, and active subscriptions count."""
    mgr = MarketDataStreamingManager.get_instance()
    return mgr.get_status()


@router.get("/subscriptions", response_model=List[SubscriptionItemRead])
def get_active_subscriptions(
    db: Session = Depends(get_db),
    _auth=Depends(require_role("analyst")),
) -> List[SubscriptionItemRead]:
    """List currently active streaming subscriptions."""
    mgr = MarketDataStreamingManager.get_instance()
    return mgr.get_active_subscriptions(db)


@router.post("/subscribe", response_model=SubscriptionResponse)
def subscribe_instruments(
    payload: SubscriptionRequest,
    db: Session = Depends(get_db),
    _auth=Depends(require_role("analyst")),
) -> SubscriptionResponse:
    """Subscribe to a bounded batch of instruments for real-time streaming."""
    mgr = MarketDataStreamingManager.get_instance()
    return mgr.subscribe(db, payload.instrument_ids)


@router.post("/unsubscribe")
def unsubscribe_instruments(
    payload: SubscriptionRequest,
    db: Session = Depends(get_db),
    _auth=Depends(require_role("analyst")),
):
    """Unsubscribe from specified instruments."""
    mgr = MarketDataStreamingManager.get_instance()
    removed = mgr.unsubscribe(db, payload.instrument_ids)
    return {"unsubscribed_count": removed, "total_active": len(mgr._instrument_to_token)}


@router.get("/quotes/{instrument_id}", response_model=RealtimeQuoteRead)
def get_latest_quote_for_instrument(
    instrument_id: int,
    db: Session = Depends(get_db),
    _auth=Depends(require_role("viewer")),
) -> RealtimeQuoteRead:
    """Retrieve the latest verified quote snapshot and freshness provenance for an instrument."""
    mgr = MarketDataStreamingManager.get_instance()
    quote = mgr.get_latest_quote(db, instrument_id)
    if not quote:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No quote record found for instrument ID {instrument_id}",
        )
    return quote


@router.get("/quotes", response_model=List[RealtimeQuoteRead])
def list_latest_quotes(
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    _auth=Depends(require_role("viewer")),
) -> List[RealtimeQuoteRead]:
    """Retrieve latest price quotes across all subscribed instruments."""
    quotes = (
        db.query(RealtimeQuote)
        .order_by(RealtimeQuote.updated_at.desc())
        .limit(limit)
        .all()
    )
    results = []
    mgr = MarketDataStreamingManager.get_instance()
    for q in quotes:
        converted = mgr.get_latest_quote(db, q.instrument_id)
        if converted:
            results.append(converted)
    return results


@router.get("/indicators/{instrument_id}", response_model=LiveIndicatorRead)
def get_live_indicators(
    instrument_id: int,
    timeframe: str = Query("1d", description="Timeframe: 1d, 1h, 15m, 5m, 1m"),
    provider: Optional[str] = Query(None, description="Explicit provider override ('samco', 'yfinance')"),
    db: Session = Depends(get_db),
    _auth=Depends(require_role("viewer")),
) -> LiveIndicatorRead:
    """Calculate supported technical indicators from verified OHLCV and live ticks."""
    return LiveIndicatorEngine.compute_indicators(db, instrument_id, timeframe=timeframe, provider_override=provider)


@router.get("/events")
async def stream_quote_events(
    _auth=Depends(require_role("viewer")),
):
    """Server-Sent Events (SSE) streaming live quotes and updates to frontend clients."""
    mgr = MarketDataStreamingManager.get_instance()
    return StreamingResponse(
        mgr.event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
