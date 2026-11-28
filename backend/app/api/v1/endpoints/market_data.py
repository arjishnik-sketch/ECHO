"""Market Data & Automated Sync REST Endpoints for ECHO Intelligence."""

import logging
from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, Query, BackgroundTasks
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.core.security import require_role
from backend.app.market_data.historical_ingestion_service import HistoricalIngestionService
from backend.app.market_data.market_close_scheduler import MarketCloseScheduler

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/market-data", tags=["Market Data & Scheduler"])

_scheduler = MarketCloseScheduler(target_hour_ist=18, target_minute_ist=0)


@router.post("/universe/sync")
def sync_market_universe(
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("operator")),
) -> Dict[str, Any]:
    """Synchronize instruments table with official NIFTY 100 universe and benchmarks."""
    service = HistoricalIngestionService(db)
    result = service.sync_universe_instruments()
    return {"message": "Universe synchronization complete.", "result": result}


@router.post("/sync-close")
def trigger_market_close_sync(
    background_tasks: BackgroundTasks,
    run_async: bool = Query(False, description="Whether to execute in background"),
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("operator")),
) -> Dict[str, Any]:
    """Trigger post-market close synchronization across active instruments."""
    if run_async:
        background_tasks.add_task(_scheduler.execute_post_market_sync)
        return {"message": "Post-market synchronization queued in background."}
    
    result = _scheduler.execute_post_market_sync(db=db)
    return {"message": "Post-market synchronization finished.", "result": result}


@router.get("/hygiene")
def get_data_hygiene_audit(
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("viewer")),
) -> Dict[str, Any]:
    """Audit database candle count, time span, and verify zero data corruption."""
    service = HistoricalIngestionService(db)
    return service.verify_database_hygiene()


@router.get("/scheduler/status")
def get_scheduler_status(
    _user: dict = Depends(require_role("viewer")),
) -> Dict[str, Any]:
    """Get the operating state and last run results of the Market Close Scheduler."""
    return {
        "is_daemon_running": _scheduler.is_running,
        "target_time_ist": f"{_scheduler.target_hour_ist:02d}:{_scheduler.target_minute_ist:02d}",
        "last_sync_timestamp": _scheduler.last_sync_timestamp.isoformat() if _scheduler.last_sync_timestamp else None,
        "last_sync_result": _scheduler.last_sync_result,
    }
