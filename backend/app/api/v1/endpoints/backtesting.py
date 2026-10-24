"""Historical Backtesting API Endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, Path
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.backtesting.schemas import (
    BacktestRequest,
    BacktestResponse,
    BacktestListResponse,
)
from backend.app.backtesting.service import (
    execute_backtest,
    list_backtest_runs,
    get_backtest_run,
)
from backend.app.core.security import require_role, UserRole

router = APIRouter()


@router.post(
    "/backtesting/run",
    response_model=BacktestResponse,
    summary="Execute Historical Backtest",
    description="Run chronological walk-forward historical simulation with explicit slippage, fees, and equity tracking.",
)
def run_backtest(
    request: BacktestRequest,
    db: Session = Depends(get_db),
    _auth=Depends(require_role(UserRole.ANALYST)),
) -> BacktestResponse:
    return execute_backtest(db=db, request=request)


@router.get(
    "/backtesting/runs",
    response_model=BacktestListResponse,
    summary="List Backtest Runs",
    description="Retrieve list of past historical backtest simulation executions.",
)
def get_backtest_runs(
    instrument_id: Optional[int] = Query(None, description="Filter by instrument ID"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> BacktestListResponse:
    return list_backtest_runs(
        db=db,
        instrument_id=instrument_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/backtesting/runs/{run_id}",
    response_model=BacktestResponse,
    summary="Get Backtest Run Details",
    description="Retrieve detailed performance metrics, trade log, and equity curve for a specific backtest execution.",
)
def get_backtest_details(
    run_id: str = Path(..., description="Unique backtest run identifier"),
    db: Session = Depends(get_db),
) -> BacktestResponse:
    return get_backtest_run(db=db, run_id=run_id)
