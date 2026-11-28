"""Mode A — Autonomous Market Discovery REST Endpoints for ECHO Intelligence."""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.core.security import require_role
from backend.app.intelligence.schemas import ModeADiscoveryResponse
from backend.app.intelligence.mode_a_discovery import ModeADiscoveryEngine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/discovery", tags=["Autonomous Market Discovery (Mode A)"])

_discovery_engine = ModeADiscoveryEngine()


@router.get("", response_model=ModeADiscoveryResponse)
def get_market_discovery(
    exchange: str = Query("NSE", description="Exchange to scan ('NSE', 'BSE', or 'ALL')"),
    min_candles: int = Query(50, ge=20, le=250, description="Minimum candles required"),
    provider: Optional[str] = Query(None, description="Optional provider override"),
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("viewer")),
):
    """Independently scans the market universe and returns ranked opportunities across categories."""
    return _discovery_engine.discover_opportunities(
        db=db,
        exchange=exchange,
        min_candles=min_candles,
        provider_code=provider,
    )
