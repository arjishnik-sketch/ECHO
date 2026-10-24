"""Common Pydantic models for API responses."""

from datetime import datetime, timezone
from typing import Any, Dict, Generic, List, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class HealthResponse(BaseModel):
    """System health check response."""

    status: str = Field(..., description="Overall service status (e.g., 'healthy', 'degraded')")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Server UTC timestamp")
    environment: str = Field(..., description="Active environment name")
    database_connected: bool = Field(..., description="PostgreSQL database connectivity check")
    active_provider: str = Field(..., description="Configured market data provider code")
    provider_available: bool = Field(..., description="Market data provider operational status")
    version: str = Field(default="0.1.0", description="Backend build version")


class ErrorDetail(BaseModel):
    """Structured error payload."""

    code: str
    message: str
    details: Optional[Dict[str, Any]] = None


class ErrorResponse(BaseModel):
    """Standardized error envelope."""

    error: ErrorDetail
