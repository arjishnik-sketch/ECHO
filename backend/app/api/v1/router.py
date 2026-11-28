"""API v1 Router aggregation."""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import (
    health,
    markets,
    instruments,
    analogue,
    signals,
    backtesting,
    providers,
    universe,
    streaming,
    scanner,
    predictions,
    discovery,
    deep_intelligence,
    market_data,
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(discovery.router, tags=["Autonomous Market Discovery (Mode A)"])
api_router.include_router(deep_intelligence.router, tags=["Deep Stock Intelligence (Mode B)"])
api_router.include_router(market_data.router, tags=["Market Data & Scheduler"])
api_router.include_router(markets.router, tags=["Markets"])
api_router.include_router(instruments.router, tags=["Instruments"])
api_router.include_router(universe.router, tags=["Universe Indexing & Backfill"])
api_router.include_router(providers.router, tags=["Market Data Providers"])
api_router.include_router(streaming.router, tags=["Real-Time Streaming & Live Indicators"])
api_router.include_router(scanner.router, tags=["Market Scanner & Cross-Market Analogues"])
api_router.include_router(predictions.router, tags=["Continuous Prediction Validation"])
api_router.include_router(analogue.router, tags=["Historical Analogue Engine"])
api_router.include_router(signals.router, tags=["Market Signals"])
api_router.include_router(backtesting.router, tags=["Historical Backtesting"])
