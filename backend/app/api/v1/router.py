"""API v1 Router aggregation."""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import health, markets, instruments, analogue

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(markets.router, tags=["Markets"])
api_router.include_router(instruments.router, tags=["Instruments"])
api_router.include_router(analogue.router, tags=["Historical Analogue Engine"])
