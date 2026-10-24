"""Market sessions and exchanges API endpoints."""

from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.schemas.market import MarketListResponse, MarketSessionRead
from backend.app.services.market_service import get_all_markets

router = APIRouter()


@router.get(
    "/markets",
    response_model=MarketListResponse,
    summary="List Supported Markets",
    description="Retrieve list of configured equity markets, timezones, operational trading hours, and currencies.",
)
def list_markets(db: Session = Depends(get_db)) -> MarketListResponse:
    markets = get_all_markets(db)
    return MarketListResponse(
        total=len(markets),
        items=[MarketSessionRead.model_validate(m) for m in markets],
    )
