"""Instrument schemas."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class InstrumentBase(BaseModel):
    """Base fields for financial instrument."""

    symbol: str = Field(..., description="Local trading symbol (e.g., RELIANCE, TCS, AAPL)")
    exchange_code: str = Field(..., description="Exchange identifier (e.g., NSE, BSE, NASDAQ)")
    provider_ticker: str = Field(..., description="Provider specific ticker symbol (e.g., RELIANCE.NS)")
    name: str = Field(..., description="Company or asset display name")
    asset_type: str = Field(default="equity", description="Type: equity, index, etf")
    currency: str = Field(default="INR", description="Trading currency")
    is_active: bool = True
    is_synthetic: bool = False


class InstrumentCreate(InstrumentBase):
    """Payload to create or index a new instrument."""

    data_source_id: Optional[int] = None


class InstrumentRead(InstrumentBase):
    """Instrument entity response."""

    id: int
    data_source_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InstrumentSearchResult(BaseModel):
    """Direct provider search result."""

    symbol: str
    exchange_code: str
    provider_ticker: str
    name: str
    asset_type: str
    currency: str
    country: Optional[str] = None


class InstrumentListResponse(BaseModel):
    """Paginated instruments response."""

    total: int
    limit: int
    offset: int
    items: List[InstrumentRead]
