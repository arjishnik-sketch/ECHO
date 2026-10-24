"""Market session schemas."""

from typing import List
from pydantic import BaseModel, Field, ConfigDict


class MarketSessionRead(BaseModel):
    """Market exchange configuration and trading session data."""

    id: int
    code: str = Field(..., description="Exchange identifier code (e.g., NSE, BSE, NASDAQ, NYSE)")
    name: str = Field(..., description="Full market name")
    country: str = Field(..., description="Country of exchange")
    timezone: str = Field(..., description="IANA timezone (e.g., Asia/Kolkata)")
    currency: str = Field(..., description="Primary trading currency")
    open_time: str = Field(..., description="Market open time in local hours (HH:MM)")
    close_time: str = Field(..., description="Market close time in local hours (HH:MM)")
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class MarketListResponse(BaseModel):
    """List of supported market sessions."""

    total: int
    items: List[MarketSessionRead]
